import pytest

from person_training.annotations import absence_evidence, miap_evidence, person_family
from person_training.metadata_audit import PERSON
from person_training.prepare_validation import select


def test_selection_preserves_author_separation_and_reserved_ids_deterministically():
    pool = [
        {"id": ident, "author_id": author, "candidate_category": "person_absent"}
        for ident, author in (
            ("old", "same"),
            ("preferred", "same"),
            ("fresh", "other"),
            ("reserved-id", "new"),
            ("blocked-author", "reserved-author"),
        )
    ]
    kwargs = dict(
        targets={"person_absent": 2},
        reserved_ids={"reserved-id"},
        reserved_authors={"reserved-author"},
        preferred_ids={"preferred"},
    )
    selected, counts = select(pool, **kwargs)
    assert {row["id"] for row in selected} == {"preferred", "fresh"}
    assert counts == {"person_absent": 2} and select(list(reversed(pool)), **kwargs)[0] == selected


def test_person_subtree_excludes_other_objects_and_fails_missing_or_ambiguous_root():
    child = {"LabelName": "person-child"}
    tree = {
        "LabelName": "root",
        "Subcategory": [{"LabelName": PERSON, "Subcategory": [child]}, {"LabelName": "other"}],
    }
    assert person_family(tree) == {PERSON, "person-child"}
    for bad in (
        {"LabelName": "other"},
        {"LabelName": "root", "Subcategory": [{"LabelName": PERSON}, {"LabelName": PERSON}]},
    ):
        with pytest.raises(ValueError, match="one Person subtree"):
            person_family(bad)


def miap_row(**changes):
    return {
        "LabelName": PERSON,
        "Confidence": "1",
        "XMin": "0.1",
        "XMax": "0.3",
        "YMin": "0.2",
        "YMax": "0.6",
        "IsGroupOf": "0",
        "IsDepictionOf": "0",
        "IsOccluded": "1",
        "IsTruncated": "1",
        "GenderPresentation": "unused",
        "AgePresentation": "unused",
        **changes,
    }


def test_miap_box_projection_preserves_difficult_boxes_without_demographic_model_labels():
    result = miap_evidence([miap_row(), miap_row(XMin="0.5", XMax="0.8")])
    assert result["candidate_category"] == "multiple_person_boxes"
    assert len(result["boxes"]) == 2 and result["occluded_boxes"] == result["truncated_boxes"] == 2
    assert "GenderPresentation" not in str(result) and "AgePresentation" not in str(result)
    for bad in (
        [miap_row(IsGroupOf="1")],
        [miap_row(IsDepictionOf="1")],
        [miap_row(), miap_row()],
        [miap_row(XMin="nan")],
    ):
        with pytest.raises(ValueError):
            miap_evidence(bad)


def test_parent_absence_cannot_override_positive_descendants_or_exhaustive_boxes():
    absent = {"LabelName": PERSON, "Source": "verification", "Confidence": "0"}
    child = {"LabelName": "person-child", "Source": "verification", "Confidence": "1"}
    family = {PERSON, "person-child"}
    assert absence_evidence([], [absent], [], family)["candidate_category"] == "person_absent"
    for boxes, labels, miap in (
        ([], [absent, child], []),
        ([child], [absent], []),
        ([], [absent], [miap_row()]),
    ):
        with pytest.raises(ValueError, match="conflicts"):
            absence_evidence(boxes, labels, miap, family)
    with pytest.raises(ValueError, match="explicitly human"):
        absence_evidence([], [{**absent, "Source": "machine"}], [], family)
