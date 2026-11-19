"""Render the next fixed batch of acquired development images for operator review."""

import argparse
import json
from pathlib import Path

from phone_training.review_set import render


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-final-partial", action="store_true")
    parser.add_argument("--batch-size", type=int, choices=(12, 24), default=24)
    parser.add_argument(
        "--revision", choices=("expansion-v1", "small-phone-v1"), default="expansion-v1"
    )
    args = parser.parse_args()
    root = Path("D:/NeuroProctorML/datasets/phone-openimages-v1")
    base = root / args.revision
    acquired = json.loads((base / "raw-records.json").read_text(encoding="utf-8"))
    assigned = set()
    batches = sorted(base.glob("review-batch-*"))
    for batch in batches:
        assigned.update(
            r["id"] for r in json.loads((batch / "records.json").read_text(encoding="utf-8"))
        )
    remaining = [r for r in acquired if r["id"] not in assigned]
    if len(remaining) < args.batch_size and not args.allow_final_partial:
        print(json.dumps({"status": "WAITING_FOR_FULL_BATCH", "available": len(remaining)}))
        return
    if not remaining:
        print(json.dumps({"status": "ALL_ACQUIRED_IMAGES_ASSIGNED"}))
        return
    if args.allow_final_partial and not (base / "acquisition-report.json").exists():
        raise ValueError("Partial final batch requires completed acquisition")
    batch = base / f"review-batch-{len(batches):02}"
    batch.mkdir()
    records = batch / "records.json"
    records.write_text(json.dumps(remaining[: args.batch_size], indent=2), encoding="utf-8")
    print(json.dumps({"batch": batch.name, **render(root, records, batch / "pages")}, indent=2))


if __name__ == "__main__":
    main()
