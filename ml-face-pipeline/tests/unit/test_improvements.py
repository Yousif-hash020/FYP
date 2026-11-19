"""Regressions for new bounded research adapters and original defaults."""

import numpy as np
import pytest
import torch

from neuroproctor_face import FacePipeline
from neuroproctor_face.accuracy import detection_metrics
from neuroproctor_face.geometry import PoseState
from neuroproctor_face.landmarks import fan_crop, fan_geometry, heatmap_points
from neuroproctor_face.learned import LearnedGaze, euler_angles, face_crop, rotation_6d
from neuroproctor_face.pipeline import SessionState
from neuroproctor_face.scrfd import SCRFDDetector


def test_crowd_scoring_counts_every_face_and_duplicate_prediction():
    boxes = [[i * 10, 0, i * 10 + 8, 8] for i in range(60)]
    truth = {"crowd": {"valid": boxes}}
    pred = [{"bbox": b, "confidence": 0.9} for b in boxes]
    limited = detection_metrics(truth, {"crowd": pred[:32]})
    full = detection_metrics(truth, {"crowd": pred + [pred[0]]})
    assert limited["false_negatives"] == 28
    assert full["true_positives"] == 60 and full["false_positives"] == 1


def test_face_caps_remain_bounded_and_default_preserved():
    assert FacePipeline(None).maximum_faces == 32
    p = FacePipeline(None, maximum_faces=512)
    p._validate_faces([{"bbox": [0, 0, 8, 8], "confidence": 0.5}] * 60, (240, 320, 3))
    with pytest.raises(ValueError):
        FacePipeline(None)._validate_faces([{"bbox": [0, 0, 8, 8]}] * 60, (240, 320, 3))
    with pytest.raises(ValueError):
        FacePipeline(None, maximum_faces=True)


def test_fan_inverse_coordinates_are_native_pixels():
    hm = np.zeros((68, 64, 64))
    hm[:, 31, 31] = 1
    observed = heatmap_points(hm, [100.0, 80.0], 1.0)
    assert np.allclose(observed, [98.4375, 78.4375])
    assert np.allclose(heatmap_points(hm, [130.0, 100.0], 1.0) - observed, [30, 20])
    assert fan_geometry([1, 2, 10, 11]) is None
    assert heatmap_points(np.full((68, 64, 64), np.nan), [0, 0], 1) is None


def test_fan_border_padding_and_unavailable_gaze():
    image = np.full((100, 100, 3), 100, np.uint8)
    cropped = fan_crop(image, [0, 0], 1.0)
    assert cropped.shape == (256, 256, 3) and (cropped[:100, :100] == 0).all()
    assert face_crop(image, [20, 20, 20, 80]) is None
    model = object.__new__(LearnedGaze)
    model.direction_threshold = 10
    assert model.direction(None) == model.direction([np.nan, 0]) == "UNKNOWN"
    assert model.direction([10, -20]) == "RIGHT"
    assert model.direction([0, -10]) == "UP"


def test_rotation_axes_and_degenerate_input_are_explicit():
    matrix = rotation_6d(torch.tensor([[1.0, 0, 0, 0, 1, 0]]))[0].numpy()
    assert np.allclose(matrix, np.eye(3))
    assert np.allclose(euler_angles(matrix), [0, 0, 0])
    assert euler_angles(np.full((3, 3), np.nan)) is None


def test_untrusted_scrfd_rejected_before_execution(tmp_path):
    bad = tmp_path / "model.onnx"
    bad.write_bytes(b"not a checkpoint")
    with pytest.raises(ValueError):
        SCRFDDetector(bad)
    with pytest.raises(ValueError):
        SCRFDDetector(bad, maximum_detections=1001)


def test_quality_detail_gate_is_consistent_after_upsampling():
    import cv2

    # Mildly blurred texture demonstrates the old resolution-dependent gate:
    # the image content is the same at both scales.
    rng = np.random.default_rng(45)
    texture = rng.integers(30, 210, (120, 120, 3), np.uint8)
    texture = cv2.GaussianBlur(texture, (5, 5), 1.1)
    pipeline = FacePipeline(None)
    states = []
    for factor in [1, 4]:
        frame = cv2.resize(texture, (120 * factor, 120 * factor))
        result = {"face": {"quality": "DETECTED"}, "error": None}
        pipeline._single(
            frame, {"bbox": [0, 0, 120 * factor, 120 * factor]}, SessionState(PoseState()), result
        )
        states.append(result["face"]["quality"])
        assert result["error"] == "LANDMARK_MODEL_NOT_CONFIGURED"
    assert states == ["DETECTED", "DETECTED"]


def test_quality_detail_gate_still_abstains_on_flat_input():
    pipeline = FacePipeline(None)
    result = {"face": {"quality": "DETECTED"}, "error": None}
    pipeline._single(
        np.full((120, 120, 3), 100, np.uint8),
        {"bbox": [0, 0, 120, 120]},
        SessionState(PoseState()),
        result,
    )
    assert result["face"]["quality"] == "INSUFFICIENT"
