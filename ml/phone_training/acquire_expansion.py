"""Acquire the fixed offline expansion plan within its separately approved image budget.

This command does not train or approve labels. Run only after the operator budget
has been approved in the collaboration session. It never downloads frameworks.
"""

import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from phone_training.acquire import download
from phone_training.data import digest, inspect_image
from phone_training.transfer_budget import TransferBudget


def main():
    root = Path("D:/NeuroProctorML/datasets/phone-openimages-v1")
    plan_path = root / "expansion-plan-v1.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    output = root / "expansion-v1"
    output.mkdir(exist_ok=True)
    if not 1 <= len(plan["selected"]) <= 384:
        raise ValueError("Unexpected acquisition plan size")
    budget = TransferBudget(
        output / "transfer-ledger.json", maximum_bytes=128 * 1024**2, plan_sha256=digest(plan_path)
    )
    records = []
    failures = []
    with httpx.Client(
        timeout=httpx.Timeout(15, connect=8), headers={"Accept-Encoding": "identity"}
    ) as client:

        def fetch(row):
            print(
                json.dumps({"attempt": row["id"], "remaining_bytes": budget.remaining}), flush=True
            )
            if not re.fullmatch(r"[0-9a-f]{16}", row["id"]) or row["split"] not in (
                "train",
                "validation",
            ):
                raise ValueError("Noncanonical image ID/split")
            relative = f"expansion-v1/images/{row['split']}/{row['id']}.jpg"
            url = f"https://open-images-dataset.s3.amazonaws.com/{row['split']}/{row['id']}.jpg"
            try:
                receipt = download(
                    client,
                    url,
                    root / relative,
                    cap=8 * 1024**2,
                    disk_floor=20 * 1024**3,
                    budget=budget,
                )
                decoded = inspect_image(root / relative)
            except (ValueError, OSError, httpx.HTTPError) as exc:
                print(
                    json.dumps({"failed": row["id"], "error_type": type(exc).__name__}), flush=True
                )
                return None, {
                    "id": row["id"],
                    "reason": str(exc)[:200],
                    "error_type": type(exc).__name__,
                }
            return {
                **row,
                **decoded,
                "relative_path": relative,
                "acquisition": receipt,
                "review_status": "PENDING",
            }, None

        # Four bounded workers reserve declared transfer bytes before opening bodies.
        # The shared persistent ledger keeps failed/interrupted transfers charged.
        with ThreadPoolExecutor(max_workers=4) as executor:
            for record, failure in executor.map(fetch, plan["selected"]):
                if failure is not None:
                    failures.append(failure)
                    continue
                records.append(record)
                (output / "raw-records.json").write_text(
                    json.dumps(records, indent=2), encoding="utf-8"
                )

    report = {
        "samples_acquired": len(records),
        "received_bytes": budget.received,
        "remaining_bytes": budget.remaining,
        "failures": failures,
        "ready_for_training": False,
        "annotation_review": "PENDING",
        "plan_sha256": digest(plan_path),
    }
    (output / "acquisition-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
