"""Person hierarchy and box-only MIAP evidence; no demographic model labels."""

import math

from person_training.metadata_audit import PERSON


def person_family(tree):
    found = []

    def visit(node, depth=0):
        if depth > 32 or not isinstance(node, dict) or not isinstance(node.get("LabelName"), str):
            raise ValueError("Invalid class hierarchy")
        yield node
        children = node.get("Subcategory", [])
        if not isinstance(children, list):
            raise ValueError("Invalid class hierarchy")
        for child in children:
            yield from visit(child, depth + 1)

    for node in visit(tree):
        if node["LabelName"] == PERSON:
            found.append(node)
    if len(found) != 1:
        raise ValueError("Expected one Person subtree")
    return {node["LabelName"] for node in visit(found[0])}


def checked_box(row, *, depiction_field):
    if row.get("Confidence") != "1":
        raise ValueError("Unverified person box")
    if row.get("IsGroupOf") != "0" or row.get(depiction_field) != "0":
        raise ValueError("Group or depiction requires separate review")
    box = [float(row[k]) for k in ("XMin", "YMin", "XMax", "YMax")]
    if any(not math.isfinite(v) or not 0 <= v <= 1 for v in box) or not (
        box[0] < box[2] and box[1] < box[3]
    ):
        raise ValueError("Invalid person box geometry")
    return box


def miap_evidence(rows):
    if not rows or any(row.get("LabelName") != PERSON for row in rows):
        raise ValueError("Missing or wrongly mapped MIAP person boxes")
    boxes = [checked_box(row, depiction_field="IsDepictionOf") for row in rows]
    if len({tuple(box) for box in boxes}) != len(boxes):
        raise ValueError("Duplicate MIAP person boxes")
    # Intentionally project a whitelist: demographic attributes are not model inputs/labels.
    return {
        "boxes": boxes,
        "candidate_category": "one_person_box" if len(boxes) == 1 else "multiple_person_boxes",
        "annotation_basis": "MIAP_PUBLISHER_EXHAUSTIVE_PERSON_BOXES_PENDING_VISUAL_REVIEW",
        "occluded_boxes": sum(row.get("IsOccluded") == "1" for row in rows),
        "truncated_boxes": sum(row.get("IsTruncated") == "1" for row in rows),
    }


def absence_evidence(boxes, labels, miap_rows, family):
    human = [row for row in labels if row["Source"] in ("verification", "crowdsource-verification")]
    if not any(row["LabelName"] == PERSON and row["Confidence"] == "0" for row in human):
        raise ValueError("Person absence must be explicitly human verified")
    if (
        miap_rows
        or any(row["LabelName"] in family for row in boxes)
        or any(row["LabelName"] in family and row["Confidence"] == "1" for row in human)
    ):
        raise ValueError("Person absence conflicts with family or MIAP evidence")
    return {
        "boxes": [],
        "candidate_category": "person_absent",
        "annotation_basis": "HUMAN_ABSENCE_HIERARCHY_CHECKED_PENDING_VISUAL_REVIEW",
    }


def provisional_family_evidence(boxes, labels, family):
    if any(
        row["LabelName"] == PERSON
        and row["Confidence"] == "0"
        and row["Source"] in ("verification", "crowdsource-verification")
        for row in labels
    ):
        return absence_evidence(boxes, labels, [], family)
    selected = [row for row in boxes if row["LabelName"] in family]
    if not selected:
        raise ValueError("Missing family boxes cannot establish a person label")
    coordinates = [checked_box(row, depiction_field="IsDepiction") for row in selected]
    # Parent/subclass duplicate coordinates are retained as unresolved candidate evidence.
    if len({tuple(box) for box in coordinates}) != len(coordinates):
        raise ValueError("Duplicate parent/subclass boxes require exhaustive-label review")
    return {
        "boxes": coordinates,
        "candidate_category": "one_person_box"
        if len(coordinates) == 1
        else "multiple_person_boxes",
        "annotation_basis": "PROVISIONAL_FAMILY_BOXES_NOT_EXHAUSTIVE_NEEDS_MIAP",
    }
