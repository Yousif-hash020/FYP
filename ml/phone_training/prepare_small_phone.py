"""Plan small-phone development data from existing metadata, without downloading images."""

import csv
import hashlib
import json
from collections import defaultdict
from itertools import chain
from pathlib import Path

from phone_training.acquire import rows
from phone_training.data import CC_BY, canonical_hash, digest, phone_label


def phone_rows(path, mid):
    # Official numeric annotation CSVs have one record per physical line.
    marker = f",{mid},".encode()
    with path.open("rb") as stream:
        header = next(stream).decode("utf-8")
        yield from csv.DictReader(
            chain([header], (line.decode("utf-8") for line in stream if marker in line))
        )


def select(pool, previous, *, train_target=52, validation_target=12):
    if len({r["id"] for r in pool}) != len(pool):
        raise ValueError("Duplicate candidate IDs")
    blocked_ids = {r["id"] for r in previous}
    blocked_authors = {r["author_id"] for r in previous}
    ordered = sorted(
        pool, key=lambda r: hashlib.sha256(f"small-phone-v1/{r['id']}".encode()).hexdigest()
    )
    selected, authors, reasons = [], set(), defaultdict(int)
    counts = {"train": 0, "validation": 0}
    # Reserve validation before train; never move an existing image between splits.
    for split, target in (("validation", validation_target), ("train", train_target)):
        for row in ordered:
            if counts[split] == target:
                break
            if row["id"] in blocked_ids or row["author_id"] in blocked_authors:
                reasons["previous_image_or_author"] += 1
                continue
            if row["author_id"] in authors:
                continue
            if split == "train" and row["publisher_split"] != "train":
                continue  # Official validation never becomes local training data.
            if row["license_url"] != CC_BY or not row["author_id"] or not row["source_url"]:
                reasons["rights_or_attribution_missing"] += 1
                continue
            selected.append({**row, "split": split, "review_status": "PENDING"})
            authors.add(row["author_id"])
            counts[split] += 1
    return {"selected": selected, "counts": counts, "filter_reasons": dict(reasons)}


def main():
    root = Path("D:/NeuroProctorML/datasets/phone-openimages-v1")
    metadata = root / "metadata"
    output = root / "small-phone-plan-v1.json"
    if output.exists():
        raise ValueError("Preserve the frozen plan; use a new revision")
    previous = json.loads((root / "expansion-plan-v1.json").read_text(encoding="utf-8"))["selected"]
    previous += json.loads((root / "pilot-dataset.json").read_text(encoding="utf-8"))["samples"]
    with (metadata / "classes.csv").open(encoding="utf-8", newline="") as stream:
        classes = {name: mid for mid, name in csv.reader(stream)}
    mid = classes["Mobile phone"]
    pool, stats = [], {}
    for split in ("train", "validation"):
        boxes, labels = defaultdict(list), defaultdict(list)
        for row in phone_rows(metadata / f"{split}_boxes.csv", mid):
            boxes[row["ImageID"]].append(row)
        for row in phone_rows(metadata / f"{split}_labels.csv", mid):
            labels[row["ImageID"]].append(row)
        eligible = {}
        for key, annotations in boxes.items():
            try:
                label = phone_label(annotations, labels.get(key, []), mid)
            except ValueError:
                continue
            areas = [(b[2] - b[0]) * (b[3] - b[1]) for b in label["boxes"]]
            if any(0.001 <= area < 0.01 for area in areas):
                eligible[key] = {
                    "id": key,
                    **label,
                    "publisher_split": split,
                    "small_phone_box_count": sum(0.001 <= a < 0.01 for a in areas),
                    "minimum_normalized_phone_area": min(areas),
                }
        attributed = 0
        for attr in rows(metadata / f"{split}_images.csv"):
            if attr["ImageID"] not in eligible or attr.get("Rotation") not in ("0", "0.0"):
                continue
            license_url = attr.get("License", "").replace("http://", "https://")
            pool.append(
                {
                    **eligible[attr["ImageID"]],
                    "author_id": attr.get("AuthorProfileURL"),
                    "source_url": attr.get("OriginalLandingURL"),
                    "license_url": license_url,
                    "rights_evidence_sha256": canonical_hash(attr),
                    "attribution": attr,
                }
            )
            attributed += 1
        stats[split] = {
            "phone_box_images": len(boxes),
            "area_eligible": len(eligible),
            "zero_rotation_attributed": attributed,
        }
        print(json.dumps({"indexed": split, **stats[split]}), flush=True)
    plan = {
        "schema_version": "1",
        "purpose": "SMALL_PHONE_DEVELOPMENT_ONLY",
        **select(pool, previous),
        "source_counts": stats,
        "criterion": "At least one publisher phone box with normalized area >=0.001 and <0.01",
        "all_boxes_preserved": True,
        "new_author_cap": 1,
        "previous_attempted_images_and_authors_excluded": True,
        "baseline_dataset_sha256": digest(root / "expansion-v1/reviewed-dataset-v1.json"),
        "ready_for_training": False,
        "independent_evaluation": False,
        "metadata_receipts": {p.name: digest(p) for p in sorted(metadata.glob("*.receipt.json"))},
        "metadata_bytes_read_only": True,
        "new_image_downloads": 0,
        "test_media_accessed": False,
    }
    output.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    summary = {k: v for k, v in plan.items() if k not in ("selected", "metadata_receipts")}
    summary.update(plan_sha256=digest(output), selected_count=len(plan["selected"]))
    Path("ml/reports/small-phone-plan-20261024.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
