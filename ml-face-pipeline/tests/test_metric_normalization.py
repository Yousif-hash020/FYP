"""Analytic geometry checks independent of gaze model predictions or labels."""

import importlib.util
import sys
import types
from pathlib import Path

import cv2
import numpy as np
import pytest
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from normalized_gaze import (  # noqa: E402
    Calibration,
    MetricNormalizer,
    camera_angles,
    normalize_rotation,
    projection,
    template68,
)
from optimization2 import LOCAL  # noqa: E402


def test_look_at_rotation_removes_head_roll_and_centers_camera_ray():
    rng = np.random.default_rng(42)
    for _ in range(25):
        center = np.r_[rng.uniform(-0.12, 0.12, 2), rng.uniform(0.4, 0.9)]
        head = Rotation.from_euler("xyz", rng.uniform(-0.3, 0.3, 3)).as_matrix()
        rotation = normalize_rotation(center, head)
        np.testing.assert_allclose(rotation @ rotation.T, np.eye(3), atol=1e-12)
        np.testing.assert_allclose(
            rotation @ (center / np.linalg.norm(center)), [0, 0, 1], atol=1e-12
        )
        assert np.linalg.det(rotation) == pytest.approx(1)
        assert (rotation @ head[:, 0])[1] == pytest.approx(0, abs=1e-12)


def test_warp_maps_face_center_to_virtual_optical_center():
    k = np.array([[1000.0, 0.0, 640.0], [0.0, 1000.0, 360.0], [0.0, 0.0, 1.0]])
    center = np.array([0.08, -0.03, 0.75])
    rotation = normalize_rotation(center, np.eye(3))
    mapped = projection(k, center, rotation) @ (k @ center)
    np.testing.assert_allclose(mapped[:2] / mapped[2], [112, 112], atol=1e-10)


def test_output_axes_are_yaw_right_pitch_down_without_depth_scaling():
    np.testing.assert_allclose(camera_angles(np.radians([20, 0]), np.eye(3)), [0, -20], atol=1e-10)
    np.testing.assert_allclose(camera_angles(np.radians([0, 15]), np.eye(3)), [-15, 0], atol=1e-10)
    center = np.array([0.1, 0.05, 0.5])
    rotation = normalize_rotation(center, np.eye(3))
    actual = camera_angles([0, 0], rotation)
    expected = np.degrees(
        [np.arctan2(-center[0], center[2]), np.arctan2(-center[1], np.hypot(center[0], center[2]))]
    )
    np.testing.assert_allclose(actual, expected, atol=1e-10)


@pytest.mark.parametrize("fit", ["all68", "six"])
def test_synthetic_distorted_landmarks_recover_metric_pose(fit):
    k = np.array([[900.0, 0.0, 320.0], [0.0, 910.0, 240.0], [0.0, 0.0, 1.0]])
    d = np.array([-0.12, 0.03, 0.001, -0.001, 0.0])
    camera = Calibration(k, d, (640, 480))
    model = template68()
    rvec = np.array([0.12, -0.2, 0.08])
    tvec = np.array([0.02, -0.01, 0.65])
    points = cv2.projectPoints(model, rvec, tvec, k, d)[0].reshape(68, 2)
    image = np.random.default_rng(0).integers(30, 220, (480, 640, 3), np.uint8)
    patch, rotation, info = MetricNormalizer(camera, fit=fit).prepare(image, points)
    expected = model @ cv2.Rodrigues(rvec)[0].T + tvec
    np.testing.assert_allclose(
        info["center_m"], expected[[36, 39, 42, 45, 31, 35]].mean(axis=0), atol=1e-5
    )
    assert info["reprojection_error_px"] < 0.001
    assert patch.shape == (224, 224, 3)
    assert rotation.shape == (3, 3)


def test_missing_or_mismatched_calibration_and_invalid_geometry_fail_closed():
    with pytest.raises(ValueError):
        Calibration(np.zeros((3, 3)), np.zeros(5), (640, 480))
    camera = Calibration(np.diag([900.0, 900.0, 1.0]), np.zeros(5), (640, 480))
    with pytest.raises(ValueError, match="resolution"):
        MetricNormalizer(camera).prepare(np.zeros((720, 1280, 3), np.uint8), np.zeros((68, 2)))
    with pytest.raises(ValueError, match="landmarks"):
        MetricNormalizer(camera).prepare(
            np.zeros((480, 640, 3), np.uint8), np.full((68, 2), np.nan)
        )
    with pytest.raises(ValueError):
        normalize_rotation([0, 0, -1], np.eye(3))
    with pytest.raises(ValueError):
        normalize_rotation([0, 0, 1], np.diag([-1.0, 1.0, 1.0]))
    with pytest.raises(ValueError):
        camera_angles([np.nan, 0], np.eye(3))


def test_warp_matches_pinned_author_implementation(monkeypatch):
    # This reviewed pure-math source imports only cv2/numpy/scipy and these value types.
    parent = types.ModuleType("ptgaze")
    parent.__path__ = []
    common = types.ModuleType("ptgaze.common")
    common.Camera = types.SimpleNamespace
    common.NormalizedPatch = types.SimpleNamespace
    monkeypatch.setitem(sys.modules, "ptgaze", parent)
    monkeypatch.setitem(sys.modules, "ptgaze.common", common)
    spec = importlib.util.spec_from_file_location(
        "author_normalizer",
        LOCAL / "ptgaze-source/ptgaze/head_pose_estimation/head_pose_normalizer.py",
    )
    oracle = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(oracle)
    k = np.array([[1000.0, 0.0, 640.0], [0.0, 1000.0, 360.0], [0.0, 0.0, 1.0]])
    virtual = np.array([[960.0, 0.0, 112.0], [0.0, 960.0, 112.0], [0.0, 0.0, 1.0]])
    author = oracle.HeadPoseNormalizer(
        types.SimpleNamespace(camera_matrix=k),
        types.SimpleNamespace(camera_matrix=virtual, width=224, height=224),
        0.6,
    )
    center = np.array([0.06, -0.02, 0.65])
    head = Rotation.from_euler("xyz", [0.1, -0.2, 0.15])
    image = np.random.default_rng(42).integers(0, 255, (720, 1280, 3), np.uint8)
    expected = author.normalize(image, head, center)
    rotation = normalize_rotation(center, head.as_matrix())
    np.testing.assert_allclose(rotation, expected.normalizing_rot.as_matrix(), atol=1e-12)
    actual = cv2.warpPerspective(image, projection(k, center, rotation), (224, 224))
    np.testing.assert_array_equal(actual, expected.image)
