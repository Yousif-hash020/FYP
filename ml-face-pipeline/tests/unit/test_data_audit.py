import hashlib

import numpy as np
import pytest
from PIL import Image

from neuroproctor_face.data_audit import audit_samples


def record(tmp_path, *, split="validation", subject="s1"):
    image = np.random.default_rng(111).integers(0, 255, (32, 32, 3), np.uint8)
    path = tmp_path / "sample.png"
    Image.fromarray(image).save(path)
    return {
        "id": "a",
        "rights_reviewed": True,
        "labels_reviewed": True,
        "label_origin": "human_or_publisher_ground_truth",
        "license": "declared-test-fixture",
        "source_url": "https://synthetic.invalid",
        "subject_id": subject,
        "session_id": "session-" + subject,
        "split": split,
        "relative_path": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "face_boxes": [],
    }


def test_preparation_success_is_not_model_or_rights_acceptance(tmp_path):
    result = audit_samples(tmp_path, [record(tmp_path)])
    assert result["status"] == "PREPARATION_CHECKS_PASSED"
    assert not result["model_qualified"] and not result["legal_or_consent_certification"]


def test_unverified_rights_do_not_read_missing_image(tmp_path):
    value = record(tmp_path)
    value["rights_reviewed"] = False
    value["relative_path"] = "missing.png"
    assert (
        audit_samples(tmp_path, [value])["issues"][0]["reason"]
        == "RIGHTS_OR_GROUND_TRUTH_UNVERIFIED"
    )


def test_group_and_duplicate_leakage_block_preparation(tmp_path):
    first = record(tmp_path)
    second = {**first, "id": "b", "split": "test"}
    reasons = {v["reason"] for v in audit_samples(tmp_path, [first, second])["issues"]}
    assert {
        "SUBJECT_OR_SESSION_SPLIT_LEAKAGE",
        "EXACT_OR_PIXEL_DUPLICATE",
        "NEAR_DUPLICATE_ACROSS_SPLITS",
    } <= reasons


def test_path_escape_and_model_generated_labels_rejected(tmp_path):
    value = record(tmp_path)
    value["relative_path"] = "../outside.png"
    with pytest.raises(ValueError):
        audit_samples(tmp_path, [value])
    value["label_origin"] = "model_prediction"
    assert audit_samples(tmp_path, [value])["status"] == "BLOCKED"
