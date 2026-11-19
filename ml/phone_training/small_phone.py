"""Approval-gated acquisition and reviewed merge for the fixed small-phone plan."""

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from phone_training.acquire import download
from phone_training.data import audit_records, canonical_hash, digest, inspect_image
from phone_training.pilot import validate_config, validate_dataset
from phone_training.review_set import compile_decisions
from phone_training.selection import require_reviewed
from phone_training.transfer_budget import TransferBudget


def authorize(budget, plan_hash):
    if budget.get("approval_status") != "APPROVED" or not budget.get("approval_evidence"):
        raise ValueError("Small-phone acquisition requires its explicit approved budget")
    if budget["plan_sha256"] != plan_hash:
        raise ValueError("Budget does not match the frozen candidate plan")
    if not 0 < budget["additional_download_bytes"] <= 32 * 1024**2:
        raise ValueError("Unapproved transfer envelope")


def acquire(root, plan_path, budget):
    authorize(budget, digest(plan_path))
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if not 1 <= len(plan["selected"]) <= 64:
        raise ValueError("Unexpected candidate count")
    baseline = root / "expansion-v1/reviewed-dataset-v1.json"
    if digest(baseline) != plan["baseline_dataset_sha256"]:
        raise ValueError("Baseline dataset changed")
    base = root / "small-phone-v1"
    base.mkdir(exist_ok=True)
    ledger = TransferBudget(
        base / "transfer-ledger.json",
        maximum_bytes=budget["additional_download_bytes"],
        plan_sha256=digest(plan_path),
    )
    records, failures = [], []
    with httpx.Client(
        timeout=httpx.Timeout(15, connect=8), headers={"Accept-Encoding": "identity"}
    ) as client:

        def fetch(row):
            if (
                not re.fullmatch(r"[0-9a-f]{16}", row["id"])
                or row["split"] not in ("train", "validation")
                or row["publisher_split"] not in ("train", "validation")
            ):
                raise ValueError("Noncanonical image ID or split")
            if row["split"] == "train" and row["publisher_split"] != "train":
                raise ValueError("Official validation cannot enter training")
            relative = f"small-phone-v1/images/{row['split']}/{row['id']}.jpg"
            url = f"https://open-images-dataset.s3.amazonaws.com/{row['publisher_split']}/{row['id']}.jpg"
            try:
                receipt = download(
                    client,
                    url,
                    root / relative,
                    cap=4 * 1024**2,
                    disk_floor=20 * 1024**3,
                    budget=ledger,
                )
                decoded = inspect_image(root / relative)
                print(json.dumps({"acquired": row["id"]}), flush=True)
                return {**row, **decoded, "relative_path": relative, "acquisition": receipt}, None
            except (ValueError, OSError, httpx.HTTPError) as exc:
                return None, {
                    "id": row["id"],
                    "error_type": type(exc).__name__,
                    "reason": str(exc)[:200],
                }

        with ThreadPoolExecutor(max_workers=2) as pool:
            for row, failure in pool.map(fetch, plan["selected"]):
                if failure:
                    failures.append(failure)
                else:
                    records.append(row)
                    (base / "raw-records.json").write_text(
                        json.dumps(records, indent=2), encoding="utf-8"
                    )
    report = {
        "samples_acquired": len(records),
        "failures": failures,
        "charged_bytes": ledger.received,
        "remaining_bytes": ledger.remaining,
        "plan_sha256": digest(plan_path),
        "ready_for_training": False,
    }
    (base / "acquisition-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def finalize(root, plan_path, budget):
    authorize(budget, digest(plan_path))
    base = root / "small-phone-v1"
    output = base / "reviewed-dataset-v1.json"
    if output.exists() or not (base / "acquisition-report.json").exists():
        raise ValueError("Need completed acquisition and a new output revision")
    baseline_path = root / "expansion-v1/reviewed-dataset-v1.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if digest(baseline_path) != plan["baseline_dataset_sha256"]:
        raise ValueError("Baseline dataset changed")
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    raw = json.loads((base / "raw-records.json").read_text(encoding="utf-8"))
    planned = {r["id"]: r for r in plan["selected"]}
    if len({r["id"] for r in raw}) != len(raw):
        raise ValueError("Repeated acquired image")
    for row in raw:
        if row["id"] not in planned or any(
            row[k] != planned[row["id"]][k]
            for k in (
                "boxes",
                "presence",
                "split",
                "publisher_split",
                "author_id",
                "license_url",
                "rights_evidence_sha256",
            )
        ):
            raise ValueError("Acquired labels/groups differ from the frozen plan")
    reviews = []
    for batch in sorted(base.glob("review-batch-*")):
        reviews.extend(compile_decisions(batch / "pages", batch / "decisions.json"))
    decisions = {r["id"]: r for r in reviews}
    if len(decisions) != len(reviews) or set(decisions) != {r["id"] for r in raw}:
        raise ValueError("Every acquired image requires exactly one explicit review")
    approved = [r for r in raw if decisions[r["id"]]["decision"] == "APPROVE"]
    require_reviewed(approved, [decisions[r["id"]] for r in approved])
    _, first_audit = audit_records(baseline["samples"] + approved)
    added = [r for r in approved if r["id"] not in first_audit["rejected"]]
    samples, audit = audit_records(baseline["samples"] + added)
    if len(samples) != len(baseline["samples"]) + len(added):
        raise ValueError("Merged dataset still has integrity/group conflicts")
    counts = {s: sum(r["split"] == s for r in added) for s in ("train", "validation")}
    evidence = {
        "added_counts": counts,
        "automated_rejections": first_audit["rejected"],
        "operator_reviews": reviews,
        "baseline_dataset_sha256": digest(baseline_path),
    }
    (base / "final-audit-v1.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    if counts["train"] < 24 or counts["validation"] < 8:
        raise ValueError("Below approved minimum of 24 new training / 8 validation images")
    result = {
        "schema_version": "1",
        "task": "person_objects",
        "labels": ["mobile_phone"],
        "samples": samples,
        "audit": audit,
        "audit_sha256": canonical_hash(audit),
        "annotation_reviews": baseline["annotation_reviews"] + [decisions[r["id"]] for r in added],
        "added_small_phone_counts": counts,
        "baseline_dataset_sha256": digest(baseline_path),
        "model_acceptance": "NOT_EVALUATED",
    }
    config = json.loads(Path("ml/configs/phone-small-data-v1.json").read_text(encoding="utf-8"))
    validate_config(config)
    validate_dataset(config, result)
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return {
        "counts": audit["counts"],
        "added": counts,
        "dataset_sha256": digest(output),
        "baseline_rows_including_test_preserved": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("acquire", "finalize"))
    args = parser.parse_args()
    root = Path("D:/NeuroProctorML/datasets/phone-openimages-v1")
    plan_path = root / "small-phone-plan-v1.json"
    budget = json.loads(
        Path("ml/configs/phone-small-data-budget-proposal.json").read_text(encoding="utf-8")
    )
    result = (acquire if args.action == "acquire" else finalize)(root, plan_path, budget)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
