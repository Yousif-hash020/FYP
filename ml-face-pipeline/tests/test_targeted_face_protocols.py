"""Measured-pose conventions, identity grouping and cross-scale adapter integrity."""

import sys
from pathlib import Path

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from compare_scale_fusion import fuse  # noqa: E402
from evaluate_biwi_resume import label, score  # noqa: E402
from evaluate_resolution_resume import ResolutionSCRFD  # noqa: E402
from prepare_biwi_resume import identities, pose  # noqa: E402


def test_measured_biwi_convention_is_fixed_before_predictions():
    expected = np.array([12.0, 25.0, -21.0])
    rotation = Rotation.from_euler("xyz", -expected, degrees=True).as_matrix().T
    data = "\n".join(" ".join(map(str, r)) for r in [*rotation, [0, 0, 900]]).encode()
    np.testing.assert_allclose(pose(data), expected, atol=1e-10)
    assert label([0, 0, 25]) == "TILTED"
    assert label([0, -25, 25]) == "LEFT"


@pytest.mark.parametrize("data", [b"0 0 0\n0 0 0", b"1 0 0\n0 1 0\n0 0 -1\n0 0 900"])
def test_invalid_measured_rotation_is_not_silently_used(data):
    with pytest.raises(ValueError):
        pose(data)


def test_repeated_biwi_sessions_share_canonical_identity():
    subjects = identities()
    assert len(subjects) == 24 and len(set(subjects.values())) == 20
    assert subjects["03"] == subjects["15"]
    assert subjects["02"] == subjects["21"]
    assert subjects["07"] == subjects["22"]


def test_missing_reference_keeps_probe_in_head_failure_denominator():
    rows = [
        {
            "subject": "one",
            "pose": "ref",
            "is_reference": True,
            "truth_angles": [0, 0, 0],
            "angles": None,
        },
        {
            "subject": "one",
            "pose": "probe",
            "is_reference": False,
            "truth_angles": [0, 30, 0],
            "angles": [0, 30, 0],
        },
    ]
    result = score(rows)
    assert result["metrics"]["samples"] == 1
    assert result["metrics"]["macro_f1_supported_classes"] == 0
    assert result["records"][0]["predicted"] == "UNKNOWN"


def test_scale_fusion_suppresses_duplicates_preserving_pixel_keypoints():
    low = {
        "bbox": [10, 10, 30, 30],
        "confidence": 0.7,
        "keypoints": [[12, 12], [25, 12], [20, 20], [14, 26], [25, 26]],
    }
    high = {**low, "confidence": 0.9}
    result = fuse([low], [high], "union")
    assert len(result) == 1
    assert result[0]["bbox"] == high["bbox"]
    assert result[0]["keypoints"] == high["keypoints"]


def test_unbounded_resolution_refused_before_model_loading():
    with pytest.raises(ValueError):
        ResolutionSCRFD(4096)
