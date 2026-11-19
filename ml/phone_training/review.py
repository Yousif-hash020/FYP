"""Apply recorded training-label quarantine without deleting source data or editing test labels."""

import argparse
import json
from pathlib import Path

from phone_training.data import audit_records, canonical_hash, digest


def apply_review(manifest: Path, review_path: Path, output: Path):
    if output.exists():
        raise ValueError("Review output already exists; preserve dataset revisions")
    original = json.loads(manifest.read_text(encoding="utf-8"))
    review = json.loads(review_path.read_text(encoding="utf-8"))
    samples = {r["id"]: r for r in original["samples"]}
    quarantined = []
    for decision in review["decisions"]:
        if decision["id"] not in samples or decision["action"] != "quarantine":
            raise ValueError("Unknown or duplicate review decision")
        row = samples.pop(decision["id"])
        if row["split"] != "train":
            raise ValueError("This review workflow cannot modify held-out data")
        quarantined.append({"sample": row, "decision": decision})
    accepted, audit = audit_records(list(samples.values()))
    if len(accepted) != len(samples):
        raise ValueError("Remaining data failed audit")
    for split in ("train", "validation", "test"):
        if any(not audit["counts"][split].get(label) for label in ("positive", "negative")):
            raise ValueError("Review removed a required class from a split")
    audit["operator_training_label_review"] = {
        "review_sha256": digest(review_path),
        "quarantined_count": len(quarantined),
        "independent": False,
    }
    result = {
        **original,
        "samples": accepted,
        "audit": audit,
        "audit_sha256": canonical_hash(audit),
        "parent_manifest_sha256": digest(manifest),
        "quarantine": quarantined,
    }
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return audit


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(apply_review(args.manifest, args.review, args.output), indent=2))
