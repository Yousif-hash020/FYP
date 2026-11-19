"""Small real-image engineering pilot within the remaining approved transfer budget.

Train uses official train. The official validation source is author-group split
into local validation and sealed test; neither is a webcam-domain acceptance set.
"""

import csv
import hashlib
import json
from pathlib import Path

import httpx

from phone_training.acquire import SOURCES, candidates, download, rows
from phone_training.data import CC_BY, canonical_hash, inspect_image, prepare


def main():
    root = Path("D:/NeuroProctorML/datasets/phone-openimages-v1")
    metadata = root / "metadata"
    records = []
    failures = []
    counts = {split: {True: 0, False: 0} for split in ("train", "validation", "test")}
    image_budget = 8 * 1024**2
    used = sum(
        p.stat().st_size
        for p in (root / "pilot-images").rglob("*")
        if p.is_file() and p.suffix in (".jpg", ".part")
    )
    with httpx.Client(
        timeout=httpx.Timeout(60, connect=20), headers={"Accept-Encoding": "identity"}
    ) as client:
        for key in ("train_images", "validation_boxes", "validation_labels", "validation_images"):
            download(
                client,
                SOURCES[key],
                metadata / f"{key}.csv",
                cap=640_000_000,
                disk_floor=20 * 1024**3,
            )
        with (metadata / "classes.csv").open(encoding="utf-8", newline="") as stream:
            classes = {name: mid for mid, name in csv.reader(stream)}
        hard = {
            mid for name, mid in classes.items() if name in ("Book", "Coffee cup", "Mug", "Box")
        }
        for official in ("train", "validation"):
            pool, stats = candidates(
                metadata, official, classes["Mobile phone"], hard, "phone-pilot-20261024", 512
            )
            print(json.dumps({"candidate_source": official, **stats}), flush=True)
            wanted = {r["id"]: r for r in pool}
            attrs = {
                r["ImageID"]: r
                for r in rows(metadata / f"{official}_images.csv")
                if r["ImageID"] in wanted
            }
            for image_id, label in wanted.items():
                attr = attrs.get(image_id, {})
                author = attr.get("AuthorProfileURL")
                if not author or not attr.get("OriginalLandingURL"):
                    continue
                if attr.get("License", "").replace("http://", "https://") != CC_BY:
                    continue
                if attr.get("Rotation") not in ("0", "0.0"):
                    continue
                split = (
                    "train"
                    if official == "train"
                    else (
                        "validation" if hashlib.sha256(author.encode()).digest()[0] % 2 else "test"
                    )
                )
                limit = 8 if split == "train" else 4
                if counts[split][label["presence"]] >= limit:
                    continue
                relative = f"pilot-images/{official}/{image_id}.jpg"
                path = root / relative
                url = f"https://open-images-dataset.s3.amazonaws.com/{official}/{image_id}.jpg"
                before = path.stat().st_size if path.exists() else 0
                if not before and used >= image_budget:
                    break
                try:
                    receipt = download(
                        client,
                        url,
                        path,
                        cap=min(2 * 1024**2, image_budget - used),
                        disk_floor=20 * 1024**3,
                    )
                    used += receipt["bytes"] - before
                    inspect_image(path)
                except (ValueError, httpx.HTTPError, OSError) as exc:
                    failures.append({"id": image_id, "reason": type(exc).__name__})
                    used = sum(
                        p.stat().st_size
                        for p in (root / "pilot-images").rglob("*")
                        if p.is_file() and p.suffix in (".jpg", ".part")
                    )
                    continue
                counts[split][label["presence"]] += 1
                records.append(
                    {
                        **label,
                        "official_split": official,
                        "split": split,
                        "relative_path": relative,
                        "author_id": author,
                        "source_url": attr["OriginalLandingURL"],
                        "attribution": attr,
                        "license_url": CC_BY,
                        "rights_evidence_sha256": canonical_hash(attr),
                        "license_check": "OFFICIAL_PER_IMAGE_RECORD_ORIGIN_NOT_RECHECKED",
                        "acquisition": receipt,
                    }
                )
    (root / "pilot-acquisition.json").write_text(
        json.dumps(
            {
                "counts_before_audit": counts,
                "image_bytes_on_disk": used,
                "failures": failures,
                "split_rule": (
                    "official_train; publisher_validation_partitioned_by_author_sha256_parity"
                ),
                "scope": "ENGINEERING_PILOT_NOT_ACCEPTANCE_DATA",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    raw = root / "pilot-raw.json"
    raw.write_text(json.dumps(records, indent=2), encoding="utf-8")
    print(json.dumps(prepare(root, raw, root / "pilot-dataset.json"), indent=2), flush=True)


if __name__ == "__main__":
    main()
