import pytest

from phone_training.data import CC_BY
from phone_training.prepare_small_phone import phone_rows, select
from phone_training.small_phone import authorize


def row(key, author, publisher="train"):
    return {
        "id": key,
        "author_id": author,
        "source_url": key,
        "license_url": CC_BY,
        "publisher_split": publisher,
    }


def test_small_selection_blocks_all_old_authors_and_never_moves_official_validation_to_train():
    previous = [{"id": "old", "author_id": "old-train"}]
    pool = [
        row("a", "old-train"),
        row("b", "new"),
        row("c", "new"),
        row("d", "other"),
        row("v", "official-val", "validation"),
    ]
    plan = select(pool, previous, train_target=10, validation_target=1)
    assert not any(r["author_id"] == "old-train" for r in plan["selected"])
    assert len({r["author_id"] for r in plan["selected"]}) == len(plan["selected"])
    assert all(r["publisher_split"] == "train" for r in plan["selected"] if r["split"] == "train")
    assert plan == select(pool, previous, train_target=10, validation_target=1)


def test_small_acquisition_rejects_unapproved_changed_or_excessive_budgets():
    budget = {
        "approval_status": "APPROVED",
        "approval_evidence": "fixture",
        "plan_sha256": "a" * 64,
        "additional_download_bytes": 32 * 1024**2,
    }
    authorize(budget, "a" * 64)
    for delta in (
        {"approval_status": "PREPARED_NOT_APPROVED"},
        {"plan_sha256": "b" * 64},
        {"additional_download_bytes": 33 * 1024**2},
    ):
        with pytest.raises(ValueError):
            authorize({**budget, **delta}, "a" * 64)


def test_filtered_numeric_metadata_keeps_exact_phone_rows(tmp_path):
    path = tmp_path / "annotations.csv"
    path.write_text("ImageID,Source,LabelName,Confidence\na,x,/m/phone,1\nb,x,/m/other,1\n")
    assert list(phone_rows(path, "/m/phone")) == [
        {"ImageID": "a", "Source": "x", "LabelName": "/m/phone", "Confidence": "1"}
    ]
