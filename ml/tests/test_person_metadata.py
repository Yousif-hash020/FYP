import pytest

from person_training.metadata_audit import PERSON, inventory_label


def box(**changes):
    return {
        "LabelName": PERSON,
        "Confidence": "1",
        "XMin": "0.1",
        "XMax": "0.3",
        "YMin": "0.2",
        "YMax": "0.6",
        "IsGroupOf": "0",
        "IsDepiction": "0",
        **changes,
    }


def test_missing_or_machine_annotation_never_establishes_person_absence():
    for labels in ([], [{"LabelName": PERSON, "Source": "machine", "Confidence": "0"}]):
        with pytest.raises(ValueError, match="cannot establish absence"):
            inventory_label([], labels)
    absent = {"LabelName": PERSON, "Source": "verification", "Confidence": "0"}
    assert (
        inventory_label([], [absent])["candidate_category"]
        == "human_absence_pending_hierarchy_review"
    )
    with pytest.raises(ValueError, match="Contradictory"):
        inventory_label([box()], [absent])


def test_group_depiction_duplicates_and_bad_geometry_are_not_individual_people():
    for boxes in (
        [box(IsGroupOf="1")],
        [box(IsDepiction="1")],
        [box(), box()],
        [box(XMin="nan")],
        [box(XMax="0.05")],
    ):
        with pytest.raises(ValueError):
            inventory_label(boxes, [])
    assert inventory_label([box()], [])["candidate_category"] == "one_direct_box"
    assert (
        inventory_label([box(), box(XMin="0.5", XMax="0.7")], [])["candidate_category"]
        == "multiple_direct_boxes"
    )
