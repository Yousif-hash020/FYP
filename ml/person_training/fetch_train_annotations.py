"""Fetch one pinned annotation CSV only after the separate byte budget is approved."""

import argparse
import json
import shutil
from pathlib import Path

from phone_training.data import canonical_hash, digest

URL = (
    "https://storage.googleapis.com/openimages/open_images_extended_miap/"
    "open_images_extended_miap_boxes_train.csv"
)
ROOT = Path("D:/NeuroProctorML/source-metadata/person-miap-20261024")
INPUT_HASHES = {
    "license": "e06afa7a3dd652e293046a664c8c79a30e23b49fe7c989a13adf8ae3c48d5ad0",
    "train": "4ca214d2180608a520a938936b105ea3668d252bd7faa8764bb2214500a0ebc2",
    "validation": "c69830e7b1c5d8e8a1efe4e07ffb4b494c0c7802fafc32165fe098488931b652",
}


def authorize(plan):
    if (
        plan.get("approval_status") != "APPROVED"
        or not isinstance(plan.get("approval_evidence"), str)
        or not plan["approval_evidence"].strip()
    ):
        raise ValueError("MIAP train metadata requires separate explicit budget approval")
    exact = {
        "schema_version": "1",
        "purpose": "ONE_MIAP_TRAIN_ANNOTATION_FETCH",
        "source_url": URL,
        "expected_bytes": 37065903,
        "expected_etag": '"0d2396bf8b9407a9c3f8a7186886e188"',
        "maximum_download_bytes": 40 * 1024**2,
        "maximum_additional_disk_bytes": 64 * 1024**2,
        "minimum_free_disk_bytes": 20 * 1024**3,
        "output_path": (ROOT / "miap-train.csv").as_posix(),
        "transfer_ledger_path": (ROOT / "train-transfer-budget.json").as_posix(),
        "license_evidence_path": (ROOT / "miap-data-card.pdf").as_posix(),
        "license_evidence_sha256": INPUT_HASHES["license"],
        "training_candidate_plan_sha256": INPUT_HASHES["train"],
        "validation_candidate_plan_sha256": INPUT_HASHES["validation"],
        "annotation_license": "CC-BY-4.0",
        "image_downloads": False,
        "weight_downloads": False,
        "test_annotation_downloads": False,
        "GPU_use": False,
        "training_runs": 0,
        "no_automatic_image_download_or_training": True,
    }
    if any(type(plan.get(k)) is not type(v) or plan[k] != v for k, v in exact.items()):
        raise ValueError("Metadata authorization differs from the prepared bounded fetch")


def fetch(plan):
    # Refuse before any filesystem mutation, network client or transfer ledger creation.
    authorize(plan)
    if digest(Path(plan["license_evidence_path"])) != plan["license_evidence_sha256"]:
        raise ValueError("Annotation license evidence changed")
    dataset_root = Path("D:/NeuroProctorML/datasets/person-openimages-v1")
    for key, filename in (
        ("training_candidate_plan_sha256", "train-candidate-plan-v1.json"),
        ("validation_candidate_plan_sha256", "validation-candidate-plan-v2.json"),
    ):
        if digest(dataset_root / filename) != plan[key]:
            raise ValueError("Prepared candidate plan changed")
    if shutil.disk_usage(ROOT).free < plan["minimum_free_disk_bytes"]:
        raise ValueError("Insufficient free disk")
    import httpx

    from phone_training.acquire import download
    from phone_training.transfer_budget import TransferBudget

    budget = TransferBudget(
        Path(plan["transfer_ledger_path"]),
        maximum_bytes=plan["maximum_download_bytes"],
        plan_sha256=canonical_hash(plan),
    )
    # Conditional requests prevent a changed remote generation from being accepted.
    with httpx.Client(
        timeout=httpx.Timeout(30, connect=10),
        follow_redirects=False,
        headers={"If-Match": plan["expected_etag"]},
    ) as client:
        receipt = download(
            client,
            URL,
            Path(plan["output_path"]),
            cap=plan["maximum_download_bytes"],
            disk_floor=plan["minimum_free_disk_bytes"],
            budget=budget,
        )
    if (
        receipt["etag"] != plan["expected_etag"]
        or receipt["bytes"] != plan["expected_bytes"]
        or not receipt["publisher_md5_matched"]
    ):
        raise ValueError("MIAP annotation version/transport evidence changed; do not admit")
    if (
        sum(p.stat().st_size for p in ROOT.iterdir() if p.is_file())
        > plan["maximum_additional_disk_bytes"]
    ):
        raise ValueError("Metadata output exceeded the disk bound")
    report = {
        "status": "METADATA_FETCH_COMPLETE_ANNOTATION_RECONCILIATION_REQUIRED",
        "receipt": receipt,
        "approval": plan,
        "received_bytes": budget.received,
        "new_image_or_weight_bytes": 0,
        "test_access": False,
        "GPU_used": False,
        "training_runs": 0,
        "ready_for_training": False,
    }
    Path("ml/reports/person-miap-train-source-20261024.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget", type=Path, required=True)
    args = parser.parse_args()
    result = fetch(json.loads(args.budget.read_text(encoding="utf-8")))
    print(json.dumps({"status": result["status"], "received_bytes": result["received_bytes"]}))


if __name__ == "__main__":
    main()
