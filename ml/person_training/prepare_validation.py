"""Reconcile old candidates and prepare a fresh MIAP/hierarchy-bound review plan."""

import json
from collections import Counter, defaultdict
from pathlib import Path

from person_training.annotations import absence_evidence, miap_evidence, person_family
from person_training.metadata_audit import PERSON, rows
from phone_training.data import CC_BY, canonical_hash, digest

SOURCE_ROOT = Path("D:/NeuroProctorML/source-metadata/person-miap-20261024")
PHONE_ROOT = Path("D:/NeuroProctorML/datasets/phone-openimages-v1")
PERSON_ROOT = Path("D:/NeuroProctorML/datasets/person-openimages-v1")


def checked_sources():
    hashes = {
        "hierarchy.json": "a28f06e83c8378c4285d92d768ceda7568a48cac3c02994b6c346df804e7d612",
        "miap-validation.csv": "86ea219627891189ee9ddcf71845ba3e90a377d6589a780fa91e97bd22d4f9a9",
        "miap-data-card.pdf": "e06afa7a3dd652e293046a664c8c79a30e23b49fe7c989a13adf8ae3c48d5ad0",
    }
    previous = json.loads(Path("ml/reports/person-metadata-audit-20261024.json").read_text())
    for source in previous["source_evidence"].values():
        if digest(Path(source["path"])) != source["sha256"]:
            raise ValueError("Cached Open Images validation metadata changed")
    for name, expected in hashes.items():
        if digest(SOURCE_ROOT / name) != expected:
            raise ValueError("MIAP/hierarchy source changed")
    return hashes


def attribution_candidate(attr, evidence):
    if (
        attr.get("Subset") not in ("train", "validation")
        or attr.get("License", "").replace("http://", "https://") != CC_BY
        or not attr.get("AuthorProfileURL")
        or not attr.get("OriginalLandingURL")
        or attr.get("Rotation") not in ("0", "0.0")
    ):
        raise ValueError("Source rights/rotation prerequisites unresolved")
    return {
        "id": attr["ImageID"],
        **evidence,
        "official_split": attr["Subset"],
        "author_id": attr["AuthorProfileURL"],
        "source_url": attr["OriginalLandingURL"],
        "license_url": CC_BY,
        "rights_evidence_sha256": canonical_hash(attr),
        "attribution": attr,
        "annotation_review": "NOT_PERFORMED",
        "person_count_ground_truth": None,
        "identity_ground_truth": None,
    }


def select(pool, *, targets, reserved_ids, reserved_authors, preferred_ids=()):
    import hashlib

    selected, authors, counts = [], set(reserved_authors), Counter()
    for row in sorted(
        pool,
        key=lambda r: (
            r["id"] not in preferred_ids,
            hashlib.sha256(("person-preparation-v2:" + r["id"]).encode()).hexdigest(),
        ),
    ):
        category = row["candidate_category"]
        if (
            counts[category] >= targets[category]
            or row["id"] in reserved_ids
            or row["author_id"] in authors
        ):
            continue
        selected.append(row)
        authors.add(row["author_id"])
        counts[category] += 1
    return selected, dict(counts)


def run():
    output = PERSON_ROOT / "validation-candidate-plan-v2.json"
    tracked = Path("ml/reports/person-validation-reconciliation-20261024.json")
    if output.exists() or tracked.exists():
        raise ValueError("Preserve previous preparation revisions")
    hashes = checked_sources()
    family = person_family(json.loads((SOURCE_ROOT / "hierarchy.json").read_text()))
    phone_path = PHONE_ROOT / "small-phone-v1/reviewed-dataset-v1.json"
    if digest(phone_path) != "2d105780f9be0771cbae2003b4d1c93b7fc8945dc8a311c2c9003b468406741d":
        raise ValueError("Protected phone manifest changed")
    phone = json.loads(phone_path.read_text())["samples"]
    previous_path = PERSON_ROOT / "validation-candidate-plan-v1.json"
    if digest(previous_path) != "c5ffea585232aa3bc3bf79ef4416c58839486295f6bb46a42c5cabdb2e47f794":
        raise ValueError("Original candidates changed")
    previous = json.loads(previous_path.read_text())["selected"]
    original = {row["id"]: row for row in previous}
    boxes, labels, miap = defaultdict(list), defaultdict(list), defaultdict(list)
    for name, target in (("validation_boxes", boxes), ("validation_labels", labels)):
        for row in rows(PHONE_ROOT / "metadata" / f"{name}.csv"):
            if row["LabelName"] in family:
                target[row["ImageID"]].append(row)
    for row in rows(SOURCE_ROOT / "miap-validation.csv"):
        miap[row["ImageID"]].append(row)
    pool, rejections, reconciled = [], Counter(), []
    for attr in rows(PHONE_ROOT / "metadata/validation_images.csv"):
        ident = attr["ImageID"]
        parent_absent = any(
            row["LabelName"] == PERSON
            and row["Confidence"] == "0"
            and row["Source"] in ("verification", "crowdsource-verification")
            for row in labels[ident]
        )
        if ident not in miap and not parent_absent:
            if ident in original:
                reconciled.append({"id": ident, "status": "OUTSIDE_MIAP_NEEDS_EXHAUSTIVE_REVIEW"})
            continue
        try:
            if parent_absent:
                evidence = absence_evidence(
                    boxes[ident], labels[ident], miap.get(ident, []), family
                )
            else:
                evidence = miap_evidence(miap[ident])
            candidate = attribution_candidate(attr, evidence)
        except ValueError as exc:
            rejections[str(exc)] += 1
            if ident in original:
                reconciled.append({"id": ident, "status": "REVIEW_REQUIRED", "reason": str(exc)})
            continue
        pool.append(candidate)
        if ident in original:
            reconciled.append(
                {
                    "id": ident,
                    "status": "METADATA_RECONCILED_REVIEW_PENDING",
                    "previous_direct_box_count": len(original[ident]["boxes"]),
                    "revised_box_count": len(candidate["boxes"]),
                    "category": candidate["candidate_category"],
                }
            )
    reserved_ids = {row["id"] for row in phone}
    reserved_authors = {row["author_id"] for row in phone}
    targets = {"one_person_box": 24, "multiple_person_boxes": 24, "person_absent": 16}
    selected, counts = select(
        pool,
        targets=targets,
        reserved_ids=reserved_ids,
        reserved_authors=reserved_authors,
        preferred_ids=set(original),
    )
    if counts != targets or len(reconciled) != 64:
        raise ValueError("Incomplete frozen metadata preparation")
    plan = {
        "schema_version": "1",
        "status": "METADATA_RECONCILED_VISUAL_REVIEW_PENDING",
        "source_hashes": hashes,
        "person_family": sorted(family),
        "selected": selected,
        "selected_categories": counts,
        "previous_candidates": reconciled,
        "rejections": dict(rejections),
        "person_box_demographic_attributes_projected_out": True,
        "source_annotation_license": "CC-BY-4.0",
        "image_license_evidence": "publisher CC-BY-2.0 metadata only",
        "image_bytes_downloaded": 0,
        "images_opened": 0,
        "test_media_access": False,
        "training_runs": 0,
        "ready_for_training": False,
        "next_dependencies": [
            "Per-image rights and visual annotation review",
            "MIAP train annotations for provisional training candidates",
            "Image integrity/duplicate checks after approved acquisition",
        ],
    }
    output.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    summary = {k: v for k, v in plan.items() if k != "selected"}
    summary.update(
        candidate_plan=str(output),
        candidate_plan_sha256=digest(output),
        selected_count=len(selected),
        selected_original_ids=sum(r["id"] in original for r in selected),
        MIAP_validation_images=len(miap),
        MIAP_validation_rows=sum(map(len, miap.values())),
        original_covered_by_MIAP=sum(r["id"] in miap for r in previous),
        original_MIAP_box_counts_differ=sum(
            len(r["boxes"]) != len(miap[r["id"]]) for r in previous if r["id"] in miap
        ),
    )
    tracked.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "previous_candidates"}, indent=2))


if __name__ == "__main__":
    run()
