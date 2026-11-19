"""Finalize reviewed development data while preserving every sealed test sample."""

import json
from pathlib import Path

from phone_training.data import audit_records, canonical_hash, digest
from phone_training.pilot import validate_config, validate_dataset
from phone_training.selection import require_reviewed


def main():
    root = Path("D:/NeuroProctorML/datasets/phone-openimages-v1")
    base = root / "expansion-v1"
    output = base / "reviewed-dataset-v1.json"
    if output.exists():
        raise ValueError("Dataset revision already exists")
    raw = json.loads((base / "raw-records.json").read_text(encoding="utf-8"))
    reviews = []
    for path in sorted(base.glob("review-batch-*/reviews.json")):
        reviews.extend(json.loads(path.read_text(encoding="utf-8")))
    decisions = {r["id"]: r for r in reviews}
    if len(decisions) != len(reviews) or set(decisions) != {r["id"] for r in raw}:
        raise ValueError("Each acquired image requires exactly one explicit review")
    approved = [r for r in raw if decisions[r["id"]]["decision"] == "APPROVE"]
    quarantined = [
        {"id": r["id"], "decision": decisions[r["id"]]}
        for r in raw
        if decisions[r["id"]]["decision"] != "APPROVE"
    ]
    require_reviewed(approved, [decisions[r["id"]] for r in approved])
    previous = json.loads((root / "pilot-dataset.json").read_text(encoding="utf-8"))
    sealed_test = [r for r in previous["samples"] if r["split"] == "test"]
    _, first_audit = audit_records(approved + sealed_test)
    rejected_ids = set(first_audit["rejected"])
    # A duplicate of a sealed test image is excluded from development, never from test.
    approved = [r for r in approved if r["id"] not in rejected_ids]
    samples, audit = audit_records(approved + sealed_test)
    if len(samples) != len(approved) + len(sealed_test):
        raise ValueError("Dataset still contains integrity/group/duplicate conflicts")
    reviews = [decisions[r["id"]] for r in approved]
    result = {
        "schema_version": "1",
        "task": "person_objects",
        "labels": ["mobile_phone"],
        "samples": samples,
        "audit": audit,
        "audit_sha256": canonical_hash(audit),
        "annotation_reviews": reviews,
        "operator_quarantine": quarantined,
        "automated_quarantine": first_audit["rejected"],
        "sealed_test_binding": canonical_hash(sealed_test),
        "source_records_sha256": digest(base / "raw-records.json"),
        "model_acceptance": "NOT_EVALUATED",
    }
    config = json.loads(Path("ml/configs/phone-expansion-v1.json").read_text(encoding="utf-8"))
    validate_config(config)
    (base / "final-audit-v1.json").write_text(
        json.dumps(
            {
                "audit": audit,
                "operator_quarantine": quarantined,
                "automated_quarantine": first_audit["rejected"],
                "sealed_test_unchanged": True,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    validate_dataset(config, result)
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "counts": audit["counts"],
                "operator_quarantined": len(quarantined),
                "automated_rejections": len(rejected_ids),
                "dataset_sha256": digest(output),
                "sealed_test_unchanged": True,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
