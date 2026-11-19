"""Official face annotation/source-license metadata only; no model inference."""

import csv
import hashlib
import io
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import httpx
from qualification4 import LOCAL, save, sha

from neuroproctor_face.benchmark_data import Transfer


def main():
    transfer = Transfer(64 * 1024**2, 240, cache_directory=LOCAL / "metadata-ranges")
    urls = {
        "validation-boxes.csv": "https://storage.googleapis.com/openimages/v5/validation-annotations-bbox.csv",
        "validation-images.csv": (
            "https://storage.googleapis.com/openimages/2018_04/validation/validation-images-with-rotation.csv"
        ),
        "classes.csv": "https://storage.googleapis.com/openimages/v5/class-descriptions-boxable.csv",
    }
    manifest = []
    for name, url in urls.items():
        path = LOCAL / name
        if not path.exists():
            if "--range-resume" in sys.argv:
                response = httpx.head(url, timeout=20)
                response.raise_for_status()
                size = int(response.headers["Content-Length"])
                if size > 32 * 1024**2:
                    raise ValueError("Official metadata exceeds declared bound")
                spans = [(i, min(i + 65535, size - 1)) for i in range(0, size, 65536)]

                def fetch(span, url=url):
                    return transfer.fetch(url, maximum=65536, byte_range=span)

                with ThreadPoolExecutor(12) as pool:
                    blob = b"".join(pool.map(fetch, spans))
                expected = response.headers.get("etag", "").strip('"')
                if len(blob) != size or hashlib.md5(blob).hexdigest() != expected:
                    raise ValueError("Official GCS metadata size/MD5 mismatch")
                path.write_bytes(blob)
            else:
                path.write_bytes(transfer.fetch(url, maximum=32 * 1024**2))
        manifest.append(
            {"path": name, "url": url, "bytes": path.stat().st_size, "sha256": sha(path)}
        )
    classes = list(csv.reader(io.StringIO((LOCAL / "classes.csv").read_text(encoding="utf-8"))))
    face = next(k for k, v in classes if v == "Human face")
    boxes = [
        r
        for r in csv.DictReader(
            io.StringIO((LOCAL / "validation-boxes.csv").read_text(encoding="utf-8"))
        )
        if r["LabelName"] == face
    ]
    metadata = list(
        csv.DictReader(io.StringIO((LOCAL / "validation-images.csv").read_text(encoding="utf-8")))
    )
    ids = {r["ImageID"] for r in boxes}
    meta = [r for r in metadata if r["ImageID"] in ids]
    save(
        "openimages-admission-metadata.json",
        {
            "files": manifest,
            "transfer_bytes_this_invocation": transfer.charged,
            "face_class": face,
            "face_annotations": len(boxes),
            "face_images": len(ids),
            "metadata_fields": list(metadata[0]),
            "licenses": dict(Counter(r.get("License", "") for r in meta)),
            "authors": len({r.get("Author", "") for r in meta}),
            "group_of_boxes": sum(int(r["IsGroupOf"]) for r in boxes),
            "admission_not_yet_approved": True,
        },
    )
    print(
        {
            "face_class": face,
            "face_images": len(ids),
            "face_boxes": len(boxes),
            "metadata_fields": list(metadata[0]),
            "transfer_bytes": transfer.charged,
        },
        flush=True,
    )


if __name__ == "__main__":
    main()
