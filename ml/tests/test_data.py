import copy

import pytest

from phone_training.data import CC_BY, audit_records, phone_label, safe_path


def test_negatives_require_explicit_human_absence_and_boxes_are_audited():
    phone = "/m/050k8"
    absent = {"LabelName": phone, "Source": "verification", "Confidence": "0"}
    assert phone_label([], [absent], phone)["presence"] is False
    with pytest.raises(ValueError, match="not a negative"):
        phone_label([], [], phone)
    with pytest.raises(ValueError, match="not a negative"):
        phone_label([], [{**absent, "Source": "machine"}], phone)
    box = {"LabelName": phone, "XMin": "0.1", "YMin": "0.2", "XMax": "0.3", "YMax": "0.8"}
    assert phone_label([box], [], phone)["presence"] is True
    for bad in ({"XMin": "nan"}, {"XMax": "0.05"}, {"IsGroupOf": "1"}):
        with pytest.raises(ValueError):
            phone_label([{**box, **bad}], [], phone)
    with pytest.raises(ValueError, match="Contradictory"):
        phone_label([box], [absent], phone)


def samples():
    hashes = ["0123456789abcdef", "fedcba9876543210", "0f0f0f0f0f0f0f0f"]
    return [
        {
            "id": str(i),
            "split": split,
            "author_id": f"author-{i}",
            "source_url": f"https://example.org/{i}",
            "sha256": str(i) * 64,
            "pixel_sha256": str(i + 3) * 64,
            "dhash": hashes[i],
            "license_url": CC_BY,
            "rights_evidence_sha256": "a" * 64,
            "presence": True,
            "boxes": [[0.1, 0.1, 0.5, 0.5]],
        }
        for i, split in enumerate(("train", "validation", "test"))
    ]


def test_group_and_near_duplicate_leakage_quarantines_both_sides():
    rows = samples()
    assert len(audit_records(rows)[0]) == 3
    for field in ("author_id", "source_url", "sha256", "pixel_sha256", "dhash"):
        bad = copy.deepcopy(rows)
        bad[1][field] = bad[0][field]
        accepted, report = audit_records(bad)
        assert {r["id"] for r in accepted} == {"2"}, field
        assert "0" in report["rejected"] and "1" in report["rejected"]
    bad = copy.deepcopy(rows)
    bad[0]["license_url"] = "unknown"
    assert len(audit_records(bad)[0]) == 2


def test_dataset_paths_cannot_escape_root(tmp_path):
    for relative in ("../x", "C:/secrets", "/x", "a\\b", "a/./b", "a//b"):
        with pytest.raises(ValueError):
            safe_path(tmp_path, relative)
    assert safe_path(tmp_path, "images/1.jpg").parent == tmp_path / "images"


def test_raw_record_geometry_cannot_bypass_annotation_validation():
    for boxes in (
        [[0, 0, float("nan"), 1]],
        [[0.8, 0, 0.2, 1]],
        [[False, 0, 1, 1]],
        [[0, 0, 2, 1]],
        [[0, 1]],
        "invalid",
    ):
        rows = samples()
        rows[0]["boxes"] = boxes
        accepted, report = audit_records(rows)
        assert "0" not in {r["id"] for r in accepted}
        assert "invalid_box_geometry" in report["rejected"]["0"]
