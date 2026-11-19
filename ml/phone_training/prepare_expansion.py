"""Prepare a fresh acquisition plan from existing metadata; no image downloads or training."""

import csv
import json
from pathlib import Path

from phone_training.acquire import HARD_NEGATIVES, candidates, rows
from phone_training.data import CC_BY, canonical_hash, digest
from phone_training.selection import select_candidates


def main():
    root = Path("D:/NeuroProctorML/datasets/phone-openimages-v1")
    metadata = root / "metadata"
    previous = json.loads((root / "pilot-dataset.json").read_text(encoding="utf-8"))["samples"]
    with (metadata / "classes.csv").open(encoding="utf-8", newline="") as stream:
        classes = {name: mid for mid, name in csv.reader(stream)}
    hard = {
        mid
        for name, mid in classes.items()
        if name
        in HARD_NEGATIVES
        | {"Calculator", "Tablet computer", "Computer mouse", "Remote control", "Laptop"}
    }
    pool = []
    stats = {}
    for split in ("train", "validation"):
        selected, stats[split] = candidates(
            metadata, split, classes["Mobile phone"], hard, "phone-expansion-20261024-v1", 2048
        )
        wanted = {r["id"]: r for r in selected}
        for attr in rows(metadata / f"{split}_images.csv"):
            image_id = attr["ImageID"]
            if image_id not in wanted or attr.get("Rotation") not in ("0", "0.0"):
                continue
            license_url = attr.get("License", "").replace("http://", "https://")
            pool.append(
                {
                    **wanted[image_id],
                    "split": split,
                    "author_id": attr.get("AuthorProfileURL"),
                    "source_url": attr.get("OriginalLandingURL"),
                    "license_url": license_url,
                    "rights_evidence_sha256": canonical_hash(attr),
                    "publisher_license_matches": license_url == CC_BY,
                    "attribution": attr,
                }
            )
        print(json.dumps({"indexed_split": split, "candidates": stats[split]}), flush=True)
    targets = {
        "train": {"positive": 128, "negative": 128},
        "validation": {"positive": 32, "negative": 32},
    }
    plan = select_candidates(pool, previous, targets=targets, seed="phone-expansion-20261024-v1")
    plan["source_counts"] = stats
    plan["previous_manifest_sha256"] = digest(root / "pilot-dataset.json")
    plan["additional_image_download_cap_bytes"] = 128 * 1024**2
    plan["model_acceptance"] = "NOT_EVALUATED"
    out = root / "expansion-plan-v1.json"
    if out.exists():
        raise ValueError("Plan revision already exists")
    out.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    summary = {key: value for key, value in plan.items() if key not in ("selected", "rejected")}
    summary["selected_count"] = len(plan["selected"])
    summary["rejection_count"] = len(plan["rejected"])
    summary["full_plan_sha256"] = digest(out)
    Path("ml/reports/expansion-plan-20261024.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
