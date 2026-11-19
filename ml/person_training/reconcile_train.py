"""Build a box-only MIAP train review plan; preserve original candidate outcomes."""

import hashlib
import heapq
import json
import re
import time
from collections import Counter
from pathlib import Path

from person_training.annotations import miap_evidence
from person_training.fetch_train_annotations import ROOT, authorize
from person_training.metadata_audit import rows
from person_training.prepare_train import TRAIN_HASHES
from person_training.prepare_validation import (
    PERSON_ROOT,
    PHONE_ROOT,
    attribution_candidate,
    select,
)
from phone_training.data import canonical_hash, digest

MIAP_BASIS = "MIAP_PUBLISHER_EXHAUSTIVE_PERSON_BOXES_PENDING_VISUAL_REVIEW"


def index_miap(source_rows):
    """Keep boxes/quality flags only; quarantine a whole ambiguous image."""
    index = {}
    total = 0
    for total, row in enumerate(source_rows, 1):
        ident = row["ImageID"]
        if total > 1_000_000 or not re.fullmatch(r"[0-9a-f]{16}", ident):
            raise ValueError("Invalid or excessive MIAP annotation rows")
        item = index.setdefault(
            ident,
            {
                "rows": 0,
                "error": None,
                "boxes": [],
                "seen": set(),
                "occluded_boxes": 0,
                "truncated_boxes": 0,
            },
        )
        if len(index) > 100_000:
            raise ValueError("Excessive MIAP image count")
        item["rows"] += 1
        if item["error"] is not None:
            continue
        try:
            evidence = miap_evidence([row])
            box = evidence["boxes"][0]
            if tuple(box) in item["seen"]:
                raise ValueError("Duplicate MIAP person boxes")
            item["seen"].add(tuple(box))
            item["boxes"].append(box)
            item["occluded_boxes"] += evidence["occluded_boxes"]
            item["truncated_boxes"] += evidence["truncated_boxes"]
        except ValueError as exc:
            item["error"] = str(exc)
            item["boxes"].clear()
            item["seen"].clear()
    for item in index.values():
        del item["seen"]
        item["candidate_category"] = (
            "one_person_box" if len(item["boxes"]) == 1 else "multiple_person_boxes"
        )
    return index, {
        "annotation_rows": total,
        "source_images": len(index),
        "quarantined_images_by_reason": dict(
            Counter(r["error"] for r in index.values() if r["error"] is not None)
        ),
    }


def reconcile_previous(previous, index):
    result = []
    for row in previous:
        source = index.get(row["id"])
        item = {
            "id": row["id"],
            "previous_box_count": len(row["boxes"]),
            "previous_category": row["candidate_category"],
        }
        if row["candidate_category"] == "person_absent":
            item["status"] = (
                "HIERARCHY_ABSENCE_CONSISTENT" if source is None else "CONFLICTING_ABSENCE"
            )
        elif source is None:
            item["status"] = "OUTSIDE_MIAP_TRAIN"
        elif source["error"] is not None:
            item.update(
                status="MIAP_REVIEW_REQUIRED",
                reason=source["error"],
                MIAP_source_row_count=source["rows"],
            )
        else:
            item.update(
                status="MIAP_RECONCILED_VISUAL_REVIEW_PENDING",
                revised_box_count=len(source["boxes"]),
                category=source["candidate_category"],
            )
        result.append(item)
    return result


def run():
    started = time.monotonic()
    output = PERSON_ROOT / "train-candidate-plan-v2.json"
    tracked = Path("ml/reports/person-train-reconciliation-20261024.json")
    if output.exists() or tracked.exists():
        raise ValueError("Preserve previous reconciliation revisions")
    approval_path = Path("ml/configs/person-miap-train-budget-proposal.json")
    approval = json.loads(approval_path.read_text())
    authorize(approval)
    receipt_report = json.loads(
        Path("ml/reports/person-miap-train-source-20261024.json").read_text()
    )
    transfer = json.loads(Path(approval["transfer_ledger_path"]).read_text())
    if (
        transfer["plan_sha256"] != canonical_hash(approval)
        or transfer["received_bytes"] != receipt_report["received_bytes"]
        or transfer["received_bytes"] > approval["maximum_download_bytes"]
        or transfer["reserved_bytes"] != 0
    ):
        raise ValueError("Approved annotation transfer accounting changed")
    receipt = receipt_report["receipt"]
    source = ROOT / "miap-train.csv"
    if (
        receipt_report["approval"] != approval
        or digest(source) != receipt["sha256"]
        or receipt["bytes"] != approval["expected_bytes"]
        or receipt["etag"] != approval["expected_etag"]
        or not receipt["publisher_md5_matched"]
    ):
        raise ValueError("MIAP training source/authorization binding changed")
    old_path = PERSON_ROOT / "train-candidate-plan-v1.json"
    val_path = PERSON_ROOT / "validation-candidate-plan-v2.json"
    if (
        digest(old_path) != approval["training_candidate_plan_sha256"]
        or digest(val_path) != approval["validation_candidate_plan_sha256"]
    ):
        raise ValueError("Prepared candidate plans changed")
    previous = json.loads(old_path.read_text())["selected"]
    validation = json.loads(val_path.read_text())["selected"]
    phone_path = PHONE_ROOT / "small-phone-v1/reviewed-dataset-v1.json"
    if digest(phone_path) != "2d105780f9be0771cbae2003b4d1c93b7fc8945dc8a311c2c9003b468406741d":
        raise ValueError("Reserved phone manifest changed")
    phone = json.loads(phone_path.read_text())["samples"]
    index, stats = index_miap(rows(source))
    if stats["source_images"] != 70_000:
        raise ValueError("Unexpected MIAP training image population")
    ledger = reconcile_previous(previous, index)
    if any(row["status"] == "CONFLICTING_ABSENCE" for row in ledger):
        raise ValueError(
            "Training absence conflicts with MIAP; requires a new reviewed candidate revision"
        )
    negatives = [row for row in previous if row["candidate_category"] == "person_absent"]
    if len(negatives) != 64:
        raise ValueError("Frozen train absence cohort changed")
    reserved_ids = {r["id"] for r in phone + validation + negatives}
    reserved_authors = {r["author_id"] for r in phone + validation + negatives}
    preferred = {r["id"] for r in previous}
    metadata = PHONE_ROOT / "metadata/train_images.csv"
    if digest(metadata) != TRAIN_HASHES["train_images"]:
        raise ValueError("Cached training attribution metadata changed")
    heaps = {"one_person_box": [], "multiple_person_boxes": []}
    reasons = Counter()
    scanned = 0
    for scanned, attr in enumerate(rows(metadata), 1):
        if scanned % 10000 == 0 and time.monotonic() - started >= 120:
            raise RuntimeError("MIAP metadata reconciliation time budget exhausted")
        ident = attr["ImageID"]
        evidence = index.get(ident)
        if evidence is None or evidence["error"] is not None:
            continue
        if (
            ident in reserved_ids
            or attr.get("AuthorProfileURL") in reserved_authors
            or attr.get("Subset") != "train"
        ):
            reasons["reserved_image_author_or_wrong_split"] += 1
            continue
        try:
            candidate = attribution_candidate(
                attr,
                {
                    "boxes": evidence["boxes"],
                    "candidate_category": evidence["candidate_category"],
                    "annotation_basis": MIAP_BASIS,
                    "occluded_boxes": evidence["occluded_boxes"],
                    "truncated_boxes": evidence["truncated_boxes"],
                },
            )
        except ValueError as exc:
            reasons[str(exc)] += 1
            continue
        rank = int(hashlib.sha256(("person-miap-train-v2:" + ident).encode()).hexdigest(), 16)
        item = (-int(ident not in preferred), -rank, ident, candidate)
        heap = heaps[candidate["candidate_category"]]
        if len(heap) < 4096:
            heapq.heappush(heap, item)
        elif item[:3] > heap[0][:3]:
            heapq.heapreplace(heap, item)
    positives, counts = select(
        [item[3] for heap in heaps.values() for item in heap],
        targets={"one_person_box": 64, "multiple_person_boxes": 64},
        reserved_ids=reserved_ids,
        reserved_authors=reserved_authors,
        preferred_ids=preferred,
    )
    if counts != {"one_person_box": 64, "multiple_person_boxes": 64}:
        raise ValueError("Insufficient canonical positive pool; do not change frozen targets")
    selected = positives + negatives
    if time.monotonic() - started >= 120:
        raise RuntimeError("MIAP reconciliation time budget exhausted")
    plan = {
        "schema_version": "1",
        "status": "METADATA_RECONCILED_RIGHTS_AND_VISUAL_REVIEW_PENDING",
        "selected": selected,
        "selected_categories": {**counts, "person_absent": len(negatives)},
        "previous_candidates": ledger,
        "MIAP_source_stats": stats,
        "attribution_rejections": dict(reasons),
        "positive_candidate_pool": sum(map(len, heaps.values())),
        "maximum_positive_pool": 8192,
        "source_sha256": receipt["sha256"],
        "source_url": receipt["url"],
        "source_annotation_license": "CC-BY-4.0",
        "validation_plan_sha256": digest(val_path),
        "previous_train_plan_sha256": digest(old_path),
        "cached_train_attribution_sha256": digest(metadata),
        "training_annotation_approval_sha256": digest(approval_path),
        "scanned_attribution_rows": scanned,
        "maximum_seconds": 120,
        "elapsed_seconds": time.monotonic() - started,
        "person_count_ground_truth_verified": False,
        "demographic_attributes_in_model_data": False,
        "image_bytes_downloaded": 0,
        "images_opened": 0,
        "training_runs": 0,
        "test_media_access": False,
        "GPU_used": False,
        "ready_for_training": False,
        "ready_for_integration": False,
        "remaining_work": [
            "Per-image rights verification",
            "Separately approved image acquisition",
            "Visual annotation review and duplicate audit",
            "Frozen training configuration/compute authorization",
            "Independent webcam-video evaluation",
        ],
    }
    output.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    summary = {k: v for k, v in plan.items() if k != "selected"}
    summary.update(
        candidate_plan=str(output),
        candidate_plan_sha256=digest(output),
        original_ids_retained=sum(r["id"] in preferred for r in selected),
        selected_count=len(selected),
        reconciliation_status_counts=dict(Counter(row["status"] for row in ledger)),
        source_files={str(p): digest(p) for p in Path("ml/person_training").glob("*.py")},
    )
    tracked.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "previous_candidates"}, indent=2))


if __name__ == "__main__":
    run()
