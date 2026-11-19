"""Publisher annotations first; bounded single-archive prefix, no model selection."""

import hashlib
import io
import lzma
import re
import tarfile
import xml.etree.ElementTree as ET

import cv2
import numpy as np
from qualification5 import LOCAL, OUT, checkpoint, read, save, sha

from neuroproctor_face.benchmark_data import Transfer


def metadata():
    record = read(LOCAL / "zenodo-record.txt")
    entry = next(r for r in record["files"] if r["key"] == "groundtruth.tar.xz")
    transfer = Transfer(2 * 1024**2, 180, cache_directory=LOCAL / "source-ranges")
    path = LOCAL / "groundtruth.tar.xz"
    if not path.exists():
        path.write_bytes(
            transfer.fetch(
                entry["links"]["self"], maximum=600000, byte_range=(0, entry["size"] - 1)
            )
        )
    assert hashlib.md5(path.read_bytes()).hexdigest() == entry["checksum"].split(":")[1]
    files = []
    with tarfile.open(path, "r:xz") as archive:
        for member in archive.getmembers():
            if member.name.endswith(".xml") and member.size < 16 * 1024**2:
                blob = archive.extractfile(member).read()
                name = member.name.rsplit("/", 1)[-1]
                (LOCAL / name).write_bytes(blob)
                tree = ET.fromstring(blob)
                files.append(
                    {
                        "name": name,
                        "root": tree.tag,
                        "root_attributes": tree.attrib,
                        "frames": len(tree.findall("frame")),
                        "sha256": sha(LOCAL / name),
                    }
                )
    save(
        "chokepoint-label-admission.json",
        {
            "publisher": "https://arma.sourceforge.net/chokepoint/",
            "author_deposit": "https://zenodo.org/records/815657",
            "license": (
                "Noncommercial NICTA research terms retained in publisher-card.txt, "
                "plus Zenodo CC BY-NC4 declaration; no redistribution here"
            ),
            "groundtruth_MD5_verified": True,
            "files": files,
            "transfer_bytes": transfer.charged,
            "labels": (
                "Manually labeled eye locations and person IDs, not measured3D "
                "rotation or face boxes"
            ),
            "native_resolution": [800, 600],
            "FPS": 30,
            "guaranteed_background": (
                "Publisher first100 frames with no foreground; other unannotated "
                "frames remain UNKNOWN"
            ),
            "head_pose_qualification_admitted": False,
        },
    )
    print({"annotation_files": len(files), "first": files[:1]}, flush=True)
    print((LOCAL / "P1E_S1_C1.xml").read_text()[:1800], flush=True)


def members(blob, depth=0):
    if depth > 1:
        raise ValueError("Unexpected nested archive depth")
    decoder = lzma.LZMADecompressor(memlimit=256 * 1024**2)
    decoded = decoder.decompress(blob, max_length=512 * 1024**2)
    if len(decoded) >= 512 * 1024**2:
        raise ValueError("Decompressed prefix exceeds declared memory cap")
    result = []
    try:
        with tarfile.open(fileobj=io.BytesIO(decoded), mode="r:") as archive:
            while True:
                try:
                    member = archive.next()
                except (tarfile.ReadError, EOFError):
                    break
                if member is None:
                    break
                if (
                    member.isfile()
                    and member.name.endswith(".tar.xz")
                    and member.offset_data < len(decoded)
                ):
                    end = min(member.offset_data + member.size, len(decoded))
                    result.extend(members(decoded[member.offset_data : end], depth + 1))
                if member.isfile() and member.offset_data + member.size <= len(decoded):
                    result.append(
                        (
                            member.name,
                            decoded[member.offset_data : member.offset_data + member.size],
                        )
                    )
    except tarfile.ReadError:
        pass
    return result


def acquire():
    read(OUT / "chokepoint-label-admission.json")
    record = read(LOCAL / "zenodo-record.txt")
    entry = next(r for r in record["files"] if r["key"] == "P1E_S1.tar.xz")
    save(
        "chokepoint-frozen-protocol.json",
        {
            "source_archive": entry,
            "camera": (
                "First complete-image camera in publisher archive order, fixed before inference"
            ),
            "frames": (
                "First600 native consecutive frames; fewer frames or missing prefix "
                "means unavailable, never concatenate gaps"
            ),
            "models": "Unchanged SCRFD960/.35/max512, no fusion/replacement",
            "conditions": [
                "Native800x600",
                "Derived400x300 downsample",
                "Synthetic50percentexposure at native resolution; same labels, stress only",
            ],
            "positive_match": (
                "A predicted box contains both independently annotated eyes; not faceboxIoU"
            ),
            "event_truth": (
                "Contiguous same-person annotated-eye visibility intervals; "
                "publisher first100frames only are verified empty-background "
                "negatives"
            ),
            "unannotated_other_frames": "UNKNOWN, never treated as negatives",
            "metrics": (
                "Annotated-visibility recall; per-episode any/80percent coverage; "
                "consecutive sampled misses and durations; empty-background false "
                "detections; native TemporalState reset/continuity separate from "
                "accuracy"
            ),
            "limits": {
                "compressed_prefix_MiB": 64,
                "decompressed_MiB": 512,
                "frames": 600,
                "download_MiB": 72,
            },
            "provenance": (
                "PartialXZ has no verified wholearchiveMD5; exactHTTP ranges and "
                "complete decoded JPEG hashes only. Research diagnosis, not "
                "deployment or headqualification"
            ),
            "application_enabled": False,
        },
    )
    transfer = Transfer(72 * 1024**2, 900, cache_directory=LOCAL / "source-ranges")
    path = LOCAL / "P1E_S1-prefix.xz"
    blob = b""
    camera = None
    found = {}
    for endpoint in [4, 16, 32, 64]:
        end = endpoint * 1024**2
        blob += transfer.fetch(
            entry["links"]["self"], maximum=end - len(blob), byte_range=(len(blob), end - 1)
        )
        path.write_bytes(blob)
        entries = members(blob)
        for name, data in entries:
            match = re.search(r"(P\d[EL]_S\d+_C\d)/.*?(\d+)\.jpe?g$", name, re.I)
            if match is None:
                continue
            if camera is None:
                camera = match[1]
            if match[1] == camera:
                found[int(match[2])] = (name, data)
        print(
            {
                "prefix_MiB": endpoint,
                "camera": camera,
                "complete_frames": len(found),
                "paths": [x[0] for x in entries[:3]],
            },
            flush=True,
        )
        if all(i in found for i in range(1, 601)):
            break
    if not all(i in found for i in range(1, 601)):
        save(
            "chokepoint-acquisition-blocker.json",
            {
                "camera": camera,
                "complete_frames": len(found),
                "required_consecutive_frames": 600,
                "prefix_bytes": len(blob),
                "reason": (
                    "Fixed consecutive prefix incomplete within declared byte "
                    "budget; no accuracy claimed"
                ),
            },
        )
        return
    folder = LOCAL / "chokepoint"
    folder.mkdir(exist_ok=True)
    manifest = []
    for i in range(1, 601):
        name, data = found[i]
        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if image is None or image.shape != (600, 800, 3):
            raise ValueError("Original image dimensions invalid")
        target = folder / f"{i:06d}.jpg"
        target.write_bytes(data)
        manifest.append(
            {
                "frame": i,
                "source_path": name,
                "path": target.relative_to(LOCAL).as_posix(),
                "sha256": sha(target),
            }
        )
    save(
        "chokepoint-files.json",
        {
            "camera": camera,
            "frames": manifest,
            "transfer_bytes": transfer.charged,
            "prefix_sha256": sha(path),
            "fullarchiveMD5verified": False,
        },
    )
    checkpoint(
        {
            "id": "F05_VIDEO_ADMITTED",
            "status": "NATIVE_CONSECUTIVE_FRAMES_ACQUIRED",
            "camera": camera,
            "frames": 600,
        },
        (
            "Evaluate frozen face detector against publisher eye-visible intervals "
            "and first100empty frames; do not claim3Dpose truth or webcam-domain "
            "qualification."
        ),
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["metadata", "acquire"])
    {"metadata": metadata, "acquire": acquire}[parser.parse_args().action]()
