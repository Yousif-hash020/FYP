"""Resolve nested, unordered camera packaging before any model evaluation."""

import concurrent.futures
import hashlib
import io
import lzma
import tarfile
import threading
import time
import xml.etree.ElementTree as ET

import cv2
import httpx
import numpy as np
from qualification5 import LOCAL, OUT, checkpoint, read, save, sha


def preserve_plan(name, value):
    path = OUT / name
    if path.exists():
        previous = read(path)
        for key in ["camera", "nested_archive_size", "selected_frame_ids", "source_alias"]:
            if previous[key] != value[key]:
                raise ValueError("Frozen source selection changed")
    else:
        save(name, value)


def main():
    old = (LOCAL / "P1E_S1-prefix.xz").read_bytes()
    decoder = lzma.LZMADecompressor(memlimit=256 * 1024**2)
    decoded = decoder.decompress(old, max_length=512 * 1024**2)
    header = tarfile.TarInfo.frombuf(decoded[:512], encoding="utf-8", errors="strict")
    assert header.name == "P1E_S1_C1.tar.xz"
    camera = "P1E_S1_C1"
    tree = ET.parse(LOCAL / (camera + ".xml")).getroot()
    bg = [int(f.attrib["number"]) for f in tree.findall("frame")[:100]]
    positives = [int(f.attrib["number"]) for f in tree.findall("frame") if f.findall("person")][
        :500
    ]
    selected = sorted(set(bg + positives))
    entry = read(LOCAL / "zenodo-record.txt")["files"]
    entry = next(r for r in entry if r["key"] == "P1E_S1.tar.xz")
    size = 144 * 1024**2
    url = "https://zenodo.org/records/815657/files/P1E_S1.tar.xz?download=1"
    preserve_plan(
        "chokepoint-packaging-amendment.json",
        {
            "reason": (
                "Canonical archive nests a complete compressed camera archive and "
                "stores JPEGs in unordered tar order. The4MiB probe decoded74frames;"
                " it cannot be interpreted as consecutive video. Stop old worker, "
                "preserve cache, fetch samefirstcamera prefix with larger "
                "exactranges."
            ),
            "camera": camera,
            "nested_archive_size": header.size,
            "selected_frame_ids": selected,
            "selection": (
                "Publisher first100 guaranteedempty frames plus first500 "
                "annotated-eye-positive frames, fixed before modeloutputs; original "
                "timestamps/gaps retained. Consecutive-miss analysis only within "
                "contiguous known intervals; never turn missinglabels into "
                "negatives."
            ),
            "earlier_first600_consecutive_requirement": (
                "Not admitted; replaced before any inference by explicitly scoped "
                "native-timestamp partialvideo diagnostic. This is not whole-session"
                " qualification."
            ),
            "compressed_prefix_cap_MiB": 144,
            "additional_transfer_cap_MiB": 160,
            "wall_seconds": 900,
            "source_alias": url,
            "source_alias_check": "First64KiB must exactly match cached canonicalAPI bytes",
            "one_publisher_file_at_a_time": True,
            "concurrent_ranges_samefile": 4,
            "whole_parent_MD5_verified": False,
            "application_enabled": False,
        },
    )
    client = httpx.Client(timeout=30, follow_redirects=True)
    lock = threading.Lock()
    abort = threading.Event()
    cache = LOCAL / "choke-large-ranges"
    cache.mkdir(exist_ok=True)
    charged = 0
    deadline = time.monotonic() + 900

    def fetch(span):
        nonlocal charged
        start, end = span
        cached = cache / (hashlib.sha256((url + str(span)).encode()).hexdigest() + ".bin")
        if cached.exists() and cached.stat().st_size == end - start + 1:
            return cached.read_bytes()
        if abort.is_set() or time.monotonic() > deadline:
            raise RuntimeError("Source transfer stopped; cached progress retained")
        for attempt in range(2):
            data = bytearray()
            try:
                actual = url + f"&np_range={start}-{end}"
                with client.stream(
                    "GET",
                    actual,
                    headers={"Accept-Encoding": "identity", "Range": f"bytes={start}-{end}"},
                ) as response:
                    response.raise_for_status()
                    if (
                        response.status_code != 206
                        or response.headers.get("content-range", "").split("/")[0]
                        != f"bytes {start}-{end}"
                    ):
                        raise ValueError("Publisher did not honor exact source range")
                    for block in response.iter_bytes(65536):
                        with lock:
                            charged += len(block)
                            if charged > 160 * 1024**2 or time.monotonic() > deadline:
                                raise RuntimeError("Bounded source transfer exhausted")
                        data.extend(block)
                        if len(data) > end - start + 1:
                            raise ValueError("Source range oversized")
                if len(data) != end - start + 1:
                    raise ValueError("Source range incomplete")
                result = bytes(data)
                cached.write_bytes(result)
                return result
            except httpx.TransportError:
                if attempt:
                    abort.set()
                    raise
            except Exception:
                abort.set()
                raise
        raise RuntimeError("Source range unavailable")

    assert fetch((0, 65535)) == old[:65536]
    chunks = [old]
    spans = [(i, min(i + 1024**2 - 1, size - 1)) for i in range(len(old), size, 1024**2)]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for i, value in enumerate(pool.map(fetch, spans)):
            chunks.append(value)
            if i % 16 == 0:
                print({"received_MiB": sum(map(len, chunks)) / 1024**2}, flush=True)
    blob = b"".join(chunks)
    path = LOCAL / "P1E_S1-prefix-repaired.xz"
    path.write_bytes(blob)
    outer = lzma.LZMADecompressor(memlimit=256 * 1024**2).decompress(blob, max_length=512 * 1024**2)
    assert len(outer) >= 512 + header.size
    inner = outer[512 : 512 + header.size]
    # Complete inner XZ stream/footer validation, although parent archive is partial.
    decoder = lzma.LZMADecompressor(memlimit=256 * 1024**2)
    raw = decoder.decompress(inner, max_length=512 * 1024**2)
    if not decoder.eof:
        raise ValueError("Inner camera stream exceeds declared output bound or is incomplete")
    wanted = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
        for member in archive.getmembers():
            name = member.name.rsplit("/", 1)[-1]
            if name.endswith(".jpg") and name[:-4].isdigit() and int(name[:-4]) in selected:
                wanted[int(name[:-4])] = archive.extractfile(member).read()
    assert set(wanted) == set(selected), "Fixed annotated frames missing; no substitutions"
    folder = LOCAL / "chokepoint"
    folder.mkdir(exist_ok=True)
    manifest = []
    for index in selected:
        data = wanted[index]
        rgb = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        assert rgb is not None and rgb.shape == (600, 800, 3)
        target = folder / f"{index:06d}.jpg"
        target.write_bytes(data)
        manifest.append(
            {"frame": index, "path": target.relative_to(LOCAL).as_posix(), "sha256": sha(target)}
        )
    save(
        "chokepoint-files.json",
        {
            "camera": camera,
            "frames": manifest,
            "transfer_bytes": charged,
            "prefix_sha256": sha(path),
            "inner_XZ_integrity_verified": True,
            "inner_archive_sha256": hashlib.sha256(inner).hexdigest(),
            "wholeparentMD5verified": False,
            "scope": (
                "Sparse native-timestamp annotated intervals, not full-session continuousvideo"
            ),
        },
    )
    checkpoint(
        {
            "id": "F05_VIDEO_INTERVALS",
            "status": "ADMITTED_SCOPED_NOT_QUALIFIED",
            "images": len(manifest),
        },
        (
            "Evaluate frozen detector on publisher-positive intervals/verified "
            "background; preserve timestamp gaps and unqualified status."
        ),
    )
    print({"frames": len(manifest), "transfer_bytes": charged, "innerXZverified": True}, flush=True)


if __name__ == "__main__":
    main()
