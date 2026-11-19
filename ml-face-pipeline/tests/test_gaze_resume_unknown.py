"""Uncertain camera-gaze inputs must not turn into a confident CENTER result."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from evaluate_gaze360_resume import Gaze360ResNet18  # noqa: E402


def test_invalid_direction_inputs_remain_unknown():
    for angles in [None, [np.nan, 0], [0, np.inf], [1], [1, 2, 3]]:
        assert Gaze360ResNet18.direction(angles) == "UNKNOWN"
    assert Gaze360ResNet18.direction([11, 0]) == "RIGHT"
    assert Gaze360ResNet18.direction([0, -11]) == "UP"


def test_flat_tiny_and_invalid_face_crops_abstain_before_model_execution():
    # No weights needed: these cases must be rejected before inference is reached.
    model = object.__new__(Gaze360ResNet18)
    frame = np.zeros((128, 128, 3), np.uint8)
    for box in [[0, 0, 128, 128], [0, 0, 2, 2], [10, 10, 0, 0], [0, 0, np.nan, 128]]:
        assert model.estimate(frame, box) is None
