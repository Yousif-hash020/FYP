"""Bounded streaming selection from cached train CSVs; exhaustive labels still required."""

import hashlib
import heapq
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

from person_training.annotations import person_family, provisional_family_evidence
from person_training.metadata_audit import rows
from person_training.prepare_validation import (
    PERSON_ROOT,
    PHONE_ROOT,
    SOURCE_ROOT,
    attribution_candidate,
    checked_sources,
    select,
)
from phone_training.data import CC_BY, digest

TRAIN_HASHES = {
    "train_boxes": "dfc9637907a6b105f87e435bac91a5ee9b29af3ff8391168f86c1d63879786b6",
    "train_labels": "f9bec2d40b4e12d67c9f726292b5db88285713267fc3dc6496ae72839b2fd9de",
    "train_images": "05f3d68dbbb03728d1a37e51479f4f35c062b871e1a6cae8c4cefbe0e0c80ed0",
}


def run():
    started = time.monotonic()
    maximum_seconds, maximum_pool = 180, 8192
    output = PERSON_ROOT / "train-candidate-plan-v1.json"
    tracked = Path("ml/reports/person-train-candidates-20261024.json")
    if output.exists() or tracked.exists():
        raise ValueError("Preserve previous train preparation")

    def check_time():
        if time.monotonic() - started >= maximum_seconds:
            raise RuntimeError("Cached train metadata preparation time limit reached")

    source_hashes = checked_sources()
    family = person_family(json.loads((SOURCE_ROOT / "hierarchy.json").read_text()))
    validation_path = PERSON_ROOT / "validation-candidate-plan-v2.json"
    validation_report = json.loads(
        Path("ml/reports/person-validation-reconciliation-20261024.json").read_text()
    )
    if digest(validation_path) != validation_report["candidate_plan_sha256"]:
        raise ValueError("Reconciled validation plan changed")
    validation = json.loads(validation_path.read_text())["selected"]
    phone_path = PHONE_ROOT / "small-phone-v1/reviewed-dataset-v1.json"
    if digest(phone_path) != "2d105780f9be0771cbae2003b4d1c93b7fc8945dc8a311c2c9003b468406741d":
        raise ValueError("Reserved phone manifest changed")
    phone = json.loads(phone_path.read_text())["samples"]
    reserved_ids = {r["id"] for r in phone + validation}
    reserved_authors = {r["author_id"] for r in phone + validation}
    metadata = PHONE_ROOT / "metadata"
    for name, expected in TRAIN_HASHES.items():
        check_time()
        if digest(metadata / f"{name}.csv") != expected:
            raise ValueError("Cached train metadata changed")
    heap = []
    scanned = {}
    for index, attr in enumerate(rows(metadata / "train_images.csv"), 1):
        if index % 10000 == 0:
            check_time()
        if (
            attr.get("Subset") != "train"
            or attr.get("Rotation") not in ("0", "0.0")
            or attr.get("License", "").replace("http://", "https://") != CC_BY
            or not attr.get("AuthorProfileURL")
            or not attr.get("OriginalLandingURL")
            or attr["ImageID"] in reserved_ids
            or attr["AuthorProfileURL"] in reserved_authors
        ):
            continue
        rank = int(
            hashlib.sha256(("person-train-pool-v1:" + attr["ImageID"]).encode()).hexdigest(), 16
        )
        item = (-rank, attr["ImageID"], attr)
        if len(heap) < maximum_pool:
            heapq.heappush(heap, item)
        elif item[:2] > heap[0][:2]:
            heapq.heapreplace(heap, item)
    scanned["train_images"] = index
    attrs = {ident: attr for _, ident, attr in heap}
    boxes, labels = defaultdict(list), defaultdict(list)
    # csv.reader avoids allocating a dict for every row in the large cached tables.
    import csv

    for name, target in (("train_boxes", boxes), ("train_labels", labels)):
        with (metadata / f"{name}.csv").open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream)
            header = next(reader)
            id_index, label_index = header.index("ImageID"), header.index("LabelName")
            for index, values in enumerate(reader, 1):
                if index % 10000 == 0:
                    check_time()
                if values[id_index] in attrs and values[label_index] in family:
                    target[values[id_index]].append(dict(zip(header, values, strict=True)))
        scanned[name] = index
        print(
            json.dumps({"scanned": name, "rows": index, "seconds": time.monotonic() - started}),
            flush=True,
        )
    candidates, rejected = [], Counter()
    for ident, attr in attrs.items():
        try:
            label = provisional_family_evidence(boxes[ident], labels[ident], family)
            candidates.append(attribution_candidate(attr, label))
        except ValueError as exc:
            rejected[str(exc)] += 1
    targets = {"one_person_box": 64, "multiple_person_boxes": 64, "person_absent": 64}
    selected, counts = select(
        candidates, targets=targets, reserved_ids=reserved_ids, reserved_authors=reserved_authors
    )
    check_time()
    if counts != targets:
        raise ValueError(f"Insufficient bounded train pool; no automatic expansion: {counts}")
    plan = {
        "schema_version": "1",
        "status": "PROVISIONAL_CANDIDATES_NEED_MIAP_AND_VISUAL_REVIEW",
        "selected": selected,
        "selected_categories": counts,
        "eligible_categories": dict(Counter(r["candidate_category"] for r in candidates)),
        "rejections": dict(rejected),
        "source_hashes": {**source_hashes, **TRAIN_HASHES},
        "validation_plan_sha256": digest(validation_path),
        "publisher_split": "train",
        "person_family": sorted(family),
        "maximum_candidate_pool": maximum_pool,
        "actual_candidate_pool": len(attrs),
        "scanned_rows": scanned,
        "maximum_seconds": maximum_seconds,
        "elapsed_seconds": time.monotonic() - started,
        "reserved_image_ids": len(reserved_ids),
        "source_author_groups_disjoint": True,
        "verified_subject_session_groups": False,
        "ready_for_training": False,
        "image_bytes_downloaded": 0,
        "images_opened": 0,
        "test_media_access": False,
        "training_runs": 0,
        "GPU_used": False,
        "new_metadata_download_bytes": 0,
        "next_dependency": "MIAP train annotations, per-image rights and visual review",
    }
    output.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    summary = {k: v for k, v in plan.items() if k != "selected"}
    summary.update(
        selected_count=len(selected),
        candidate_plan=str(output),
        candidate_plan_sha256=digest(output),
        source_sha256=digest(Path(__file__)),
    )
    tracked.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    run()
