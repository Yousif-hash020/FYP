"""Regression for low-score collapsed boxes; fixtures are not accuracy evidence."""

from types import SimpleNamespace

import numpy as np
import pytest
import torch

from monitoring.sania import SaniaPhoneDetector, load_phone_checkpoint


def detector_with_boxes(boxes):
    detector = SaniaPhoneDetector.__new__(SaniaPhoneDetector)
    detector.invalid_box_count = 0
    output = SimpleNamespace(
        boxes=SimpleNamespace(
            xyxy=torch.tensor(boxes),
            conf=torch.tensor([0.5] * len(boxes)),
            cls=torch.zeros(len(boxes)),
        )
    )
    detector.predictor = lambda source: [output]
    return detector


def test_collapsed_boxes_are_counted_and_excluded_without_inventing_geometry():
    detector = detector_with_boxes([[0.0, 0.0, 0.0, 0.0], [4.0, 4.0, 16.0, 16.0]])
    rows = detector.detect(np.zeros((32, 32, 3), np.uint8))
    assert detector.invalid_box_count == 1
    assert len(rows) == 1 and rows[0]["box"] == [0.125, 0.125, 0.5, 0.5]


def test_nonfinite_geometry_fails_instead_of_becoming_an_observation():
    detector = detector_with_boxes([[0.0, 0.0, float("nan"), 10.0]])
    with pytest.raises(ValueError, match="Nonfinite"):
        detector.detect(np.zeros((32, 32, 3), np.uint8))


def test_unrecognized_checkpoint_is_rejected_before_deserialization(tmp_path):
    path = tmp_path / "best_yolov8.pt"
    path.write_bytes(b"\r\n")
    with pytest.raises(ValueError, match="checkpoint size"):
        load_phone_checkpoint(path)
