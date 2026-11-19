import pytest

from phone_training.data import CC_BY, canonical_hash
from phone_training.pilot import validate_dataset
from phone_training.selection import require_reviewed, select_candidates


def candidate(key, author, split="train", positive=True):
    return {
        "id": key,
        "author_id": author,
        "split": split,
        "presence": positive,
        "source_url": f"https://example.org/{key}",
        "license_url": CC_BY,
        "rights_evidence_sha256": "a" * 64,
        "hard_negative": not positive,
    }


def test_new_split_cannot_reuse_old_test_authors_or_cross_author_groups():
    previous = [{"id": "locked", "author_id": "old-test", "split": "test"}]
    rows = [
        candidate("same-author", "old-test"),
        candidate("good", "new"),
        candidate("crossing", "new", "validation"),
        candidate("locked", "another"),
    ]
    targets = {s: {"positive": 10, "negative": 10} for s in ("train", "validation")}
    plan = select_candidates(rows, previous, targets=targets, seed="fixed")
    ids = {r["id"] for r in plan["selected"]}
    assert "locked" not in ids and "same-author" not in ids
    assert len(ids & {"good", "crossing"}) == 1
    assert plan == select_candidates(rows, previous, targets=targets, seed="fixed")
    assert not plan["ready_for_training"]


def test_annotation_review_is_bound_to_bytes_and_labels():
    row = {"id": "1", "sha256": "a" * 64, "presence": True, "boxes": [[0, 0, 1, 1]]}
    decision = {
        "id": "1",
        "decision": "APPROVE",
        "reviewer": "fixture",
        "scope": "TRAINING_DEVELOPMENT_ONLY",
        "sample_label_binding": canonical_hash(
            {k: row[k] for k in ("sha256", "presence", "boxes")}
        ),
    }
    require_reviewed([row], [decision])
    with pytest.raises(ValueError, match="explicit"):
        require_reviewed([row], [])
    with pytest.raises(ValueError, match="no longer matches"):
        require_reviewed([{**row, "boxes": [[0, 0, 0.5, 0.5]]}], [decision])


def test_training_entrypoint_rejects_unreviewed_expansion_before_framework_import():
    import hashlib

    rows = []
    for index, split in enumerate(("train", "validation", "test")):
        key = str(index)
        rows.append(
            {
                **candidate(key, key, split),
                "sha256": hashlib.sha256(key.encode()).hexdigest(),
                "pixel_sha256": key * 64,
                "dhash": ("0123456789abcdef", "fedcba9876543210", "0f0f0f0f0f0f0f0f")[index],
                "boxes": [[0, 0, 1, 1]],
                "label_basis": "publisher_human_boxes",
            }
        )
    dataset = {"samples": rows, "audit": {}, "audit_sha256": canonical_hash({})}
    with pytest.raises(ValueError, match="explicit annotation review"):
        validate_dataset({"require_annotation_review": True}, dataset)
