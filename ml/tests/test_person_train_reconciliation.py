import pytest

from person_training.metadata_audit import PERSON
from person_training.reconcile_train import index_miap, reconcile_previous


def box(ident, **changes):
    return {
        "ImageID": ident,
        "LabelName": PERSON,
        "Confidence": "1",
        "XMin": "0.1",
        "XMax": "0.3",
        "YMin": "0.2",
        "YMax": "0.6",
        "IsGroupOf": "0",
        "IsDepictionOf": "0",
        "IsOccluded": "1",
        "IsTruncated": "0",
        "GenderPresentation": "unused",
        "AgePresentation": "unused",
        **changes,
    }


def test_streaming_index_preserves_boxes_quality_and_quarantines_entire_ambiguous_image():
    a, b, c = (f"{i:016x}" for i in (1, 2, 3))
    index, stats = index_miap(
        [box(a), box(a, XMin="0.5", XMax="0.8"), box(b), box(b), box(c, IsGroupOf="1")]
    )
    assert index[a]["candidate_category"] == "multiple_person_boxes"
    assert len(index[a]["boxes"]) == 2 and index[a]["occluded_boxes"] == 2
    assert index[b]["error"] == "Duplicate MIAP person boxes" and index[b]["boxes"] == []
    assert index[c]["error"] is not None and index[c]["boxes"] == []
    assert stats["annotation_rows"] == 5 and stats["source_images"] == 3
    assert sum(stats["quarantined_images_by_reason"].values()) == 2
    assert "AgePresentation" not in str(index) and "GenderPresentation" not in str(index)


def test_old_candidates_keep_every_outcome_and_cannot_turn_miap_presence_into_absence():
    a, b, absent, outside = (f"{i:016x}" for i in (1, 2, 4, 5))
    index, _ = index_miap([box(a), box(a, XMin="0.5", XMax="0.8"), box(b, IsGroupOf="1")])
    previous = [
        {
            "id": ident,
            "boxes": [] if category == "person_absent" else [[0.1, 0.2, 0.3, 0.6]],
            "candidate_category": category,
        }
        for ident, category in (
            (a, "one_person_box"),
            (b, "multiple_person_boxes"),
            (absent, "person_absent"),
            (outside, "one_person_box"),
        )
    ]
    ledger = reconcile_previous(previous, index)
    assert len(ledger) == len(previous) and {r["id"] for r in ledger} == {r["id"] for r in previous}
    assert ledger[0]["revised_box_count"] == 2 and ledger[1]["status"] == "MIAP_REVIEW_REQUIRED"
    assert ledger[2]["status"] == "HIERARCHY_ABSENCE_CONSISTENT"
    assert ledger[3]["status"] == "OUTSIDE_MIAP_TRAIN"
    assert (
        reconcile_previous(
            [{**previous[0], "candidate_category": "person_absent", "boxes": []}], index
        )[0]["status"]
        == "CONFLICTING_ABSENCE"
    )


def test_malformed_annotation_identifiers_are_rejected_before_candidate_paths_can_be_built():
    with pytest.raises(ValueError, match="Invalid or excessive"):
        index_miap([box("../escape")])
