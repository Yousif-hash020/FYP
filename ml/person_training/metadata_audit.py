"""Inventory cached direct-Person annotations; never infer exhaustive people counts."""

import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from phone_training.data import CC_BY, canonical_hash, digest

PERSON = "/m/01g317"
METADATA_HASHES = {
    "classes": "1839e0e7e84130ae281f7f67413768601b031581c0c42e7fc17527b8e2a99aa9",
    "validation_boxes": "d8bbd59410af14835d7733165a7bb8a3f0213981b22dd5077b0b9f7878991ff2",
    "validation_labels": "d5ff236d3cdbba36dac1ee6f7fdf9a26934205cbec5b933b0872722e2b6d3417",
    "validation_images": "ed93a0e121fe345effdfc7359b848dbc64a1ff6778c8c73563157cb500b33a17",
}


def inventory_label(boxes, labels):
    """Candidates only: direct class boxes, not complete person ground truth."""
    selected = [b for b in boxes if b["LabelName"] == PERSON]
    human = [
        r
        for r in labels
        if r["LabelName"] == PERSON and r["Source"] in ("verification", "crowdsource-verification")
    ]
    absent = any(r["Confidence"] == "0" for r in human)
    present = any(r["Confidence"] == "1" for r in human)
    if absent and (selected or present):
        raise ValueError("Contradictory person evidence")
    if not selected:
        if not absent:
            raise ValueError("Missing person annotations cannot establish absence")
        return {"candidate_category": "human_absence_pending_hierarchy_review", "boxes": []}
    result = []
    for box in selected:
        if any(box.get(k) != "0" for k in ("IsGroupOf", "IsDepiction")):
            raise ValueError("Group or depiction cannot establish individual person counts")
        coords = [float(box[k]) for k in ("XMin", "YMin", "XMax", "YMax")]
        if (
            box.get("Confidence") != "1"
            or any(not math.isfinite(v) or not 0 <= v <= 1 for v in coords)
            or coords[0] >= coords[2]
            or coords[1] >= coords[3]
        ):
            raise ValueError("Invalid person box")
        result.append(coords)
    if len({tuple(b) for b in result}) != len(result):
        raise ValueError("Duplicate person boxes")
    return {
        "candidate_category": "one_direct_box" if len(result) == 1 else "multiple_direct_boxes",
        "boxes": result,
    }


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def run():
    root = Path("D:/NeuroProctorML/datasets/phone-openimages-v1")
    metadata = root / "metadata"
    output = Path(
        "D:/NeuroProctorML/datasets/person-openimages-v1/validation-candidate-plan-v1.json"
    )
    tracked = Path("ml/reports/person-metadata-audit-20261024.json")
    if output.exists() or tracked.exists():
        raise ValueError("Preserve existing person audit revisions")
    evidence = {}
    for name, expected in METADATA_HASHES.items():
        path = metadata / f"{name}.csv"
        receipt = json.loads(path.with_suffix(".csv.receipt.json").read_text(encoding="utf-8"))
        if digest(path) != expected or receipt["sha256"] != expected:
            raise ValueError("Cached metadata binding changed")
        evidence[name] = {"path": str(path), "sha256": expected, "url": receipt["url"]}
    with (metadata / "classes.csv").open(encoding="utf-8", newline="") as stream:
        if dict(csv.reader(stream)).get(PERSON) != "Person":
            raise ValueError("Person class mapping changed")
    previous_path = root / "small-phone-v1/reviewed-dataset-v1.json"
    if digest(previous_path) != "2d105780f9be0771cbae2003b4d1c93b7fc8945dc8a311c2c9003b468406741d":
        raise ValueError("Protected phone dataset changed")
    previous = json.loads(previous_path.read_text(encoding="utf-8"))["samples"]
    reserved_ids = {r["id"] for r in previous}
    reserved_authors = {r["author_id"] for r in previous}
    boxes, labels = defaultdict(list), defaultdict(list)
    for row in rows(metadata / "validation_boxes.csv"):
        if row["LabelName"] == PERSON:
            boxes[row["ImageID"]].append(row)
    for row in rows(metadata / "validation_labels.csv"):
        if row["LabelName"] == PERSON:
            labels[row["ImageID"]].append(row)
    reasons, categories = Counter(), Counter()
    eligible = []
    for attr in rows(metadata / "validation_images.csv"):
        ident = attr["ImageID"]
        if ident not in boxes and ident not in labels:
            continue
        try:
            label = inventory_label(boxes[ident], labels[ident])
        except ValueError as exc:
            reasons[str(exc)] += 1
            continue
        license_url = attr.get("License", "").replace("http://", "https://")
        if (
            license_url != CC_BY
            or not attr.get("AuthorProfileURL")
            or not attr.get("OriginalLandingURL")
            or attr.get("Rotation") not in ("0", "0.0")
            or attr.get("Subset") != "validation"
        ):
            reasons["rights_source_or_rotation_pending"] += 1
            continue
        if ident in reserved_ids or attr["AuthorProfileURL"] in reserved_authors:
            reasons["reserved_phone_image_or_author"] += 1
            continue
        categories[label["candidate_category"]] += 1
        eligible.append(
            {
                "id": ident,
                **label,
                "official_split": "validation",
                "author_id": attr["AuthorProfileURL"],
                "source_url": attr["OriginalLandingURL"],
                "license_url": license_url,
                "rights_evidence_sha256": canonical_hash(attr),
                "attribution": attr,
                "annotation_review": "NOT_PERFORMED",
                "person_count_ground_truth": None,
                "identity_ground_truth": None,
            }
        )
    targets = {
        "one_direct_box": 24,
        "multiple_direct_boxes": 24,
        "human_absence_pending_hierarchy_review": 16,
    }
    selected, authors, counts = [], set(), Counter()
    ordered = sorted(
        eligible,
        key=lambda r: hashlib.sha256(
            ("person-metadata-20261024-v1:" + r["id"]).encode()
        ).hexdigest(),
    )
    for row in ordered:
        category = row["candidate_category"]
        if counts[category] >= targets[category] or row["author_id"] in authors:
            continue
        selected.append(row)
        authors.add(row["author_id"])
        counts[category] += 1
    plan = {
        "schema_version": "1",
        "status": "CANDIDATES_ONLY_NOT_A_TRAINING_DATASET",
        "task": "person_objects",
        "label": "person",
        "publisher_class": PERSON,
        "publisher_split_preserved": "validation",
        "source_evidence": evidence,
        "selected": selected,
        "selected_categories": dict(counts),
        "metadata_eligible_categories": dict(categories),
        "rejections": dict(reasons),
        "phone_reserved_ids": len(reserved_ids),
        "image_bytes_downloaded": 0,
        "images_opened": 0,
        "test_media_access": False,
        "training_runs": 0,
        "ready_for_training": False,
        "ready_for_integration": False,
        "blocked_on": [
            "Exhaustive person labels/hierarchy and MIAP assessment",
            "Per-image rights and visual annotation review",
            "Fresh publisher-train cohort and leakage/duplicate checks",
            "Representative independently grouped webcam-video data",
        ],
        "scope_limits": [
            "Direct Person boxes can omit other people and subclass boxes",
            "Author proxy is not a verified subject or session",
            "Human absence candidates still need hierarchy/visual review",
            "No camera collection, identity embeddings or demographic classification",
        ],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    report = {k: v for k, v in plan.items() if k != "selected"}
    report.update(
        candidate_plan=str(output),
        candidate_plan_sha256=digest(output),
        selected_candidate_count=len(selected),
        source_sha256=digest(Path(__file__)),
    )
    tracked.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    run()
