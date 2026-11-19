import cv2
import numpy as np
import pytest

from neuroproctor_face.geometry import (
    MODEL_POINTS,
    POSE_INDICES,
    PoseConfig,
    PoseState,
    eye_direction,
    pose_angles,
)


def projected(angles, width=640, height=480):
    x, y, z = np.deg2rad(angles)
    rx = np.array([[1, 0, 0], [0, np.cos(x), -np.sin(x)], [0, np.sin(x), np.cos(x)]])
    ry = np.array([[np.cos(y), 0, np.sin(y)], [0, 1, 0], [-np.sin(y), 0, np.cos(y)]])
    rz = np.array([[np.cos(z), -np.sin(z), 0], [np.sin(z), np.cos(z), 0], [0, 0, 1]])
    vector, _ = cv2.Rodrigues(rz @ ry @ rx)
    focal = max(width, height)
    camera = np.array([[focal, 0, width / 2], [0, focal, height / 2], [0, 0, 1.0]])
    points, _ = cv2.projectPoints(
        MODEL_POINTS, vector, np.array([0.0, 0.0, 1800.0]), camera, np.zeros((4, 1))
    )
    landmarks = np.zeros((68, 2))
    landmarks[POSE_INDICES] = points.reshape(6, 2)
    return landmarks


@pytest.mark.parametrize(
    "angles,label",
    [
        ((0, 0, 0), "FORWARD"),
        ((0, -30, 0), "LEFT"),
        ((0, 30, 0), "RIGHT"),
        ((-25, 0, 0), "UP"),
        ((25, 0, 0), "DOWN"),
        ((0, 0, 25), "TILTED"),
        ((0, 0, -25), "TILTED"),
    ],
)
@pytest.mark.parametrize("resolution", [(640, 480), (320, 240), (1280, 720)])
def test_labeled_projection_angles_and_calibrated_directions(angles, label, resolution):
    estimate = pose_angles(projected(angles, *resolution), *resolution)
    assert estimate is not None and np.max(np.abs(estimate[0] - angles)) < 0.01
    state = PoseState()
    state.request_calibration()
    for _ in range(5):
        state.observe(np.zeros(3))
    for _ in range(5):
        actual, _ = state.observe(estimate[0])
    assert actual == label


def test_uncalibrated_nonfinite_and_degenerate_pose_are_unknown():
    state = PoseState()
    assert state.observe(np.array([0.0, 30.0, 0.0]))[0] == "UNKNOWN"
    assert state.observe(np.array([0.0, np.nan, 0.0])) == ("UNKNOWN", None)
    assert pose_angles(np.zeros((68, 2)), 640, 480) is None
    assert pose_angles(np.zeros((4, 2)), 640, 480) is None


def test_unstable_neutral_samples_do_not_calibrate():
    state = PoseState()
    state.request_calibration()
    for yaw in [-25, 25, -25, 25, 0]:
        state.observe(np.array([0.0, yaw, 0.0]))
    assert state.baseline is None and state.calibrating
    with pytest.raises(ValueError):
        PoseConfig(smoothing_frames=0)


def make_eyes(pupil, *, right=None, tilt=0.0, closed=False):
    gray = np.full((180, 320), 240, np.uint8)
    points = np.zeros((68, 2), float)
    eye = np.array([[20, 70], [36, 50], [84, 50], [100, 70], [84, 90], [36, 90]], float)
    theta = np.deg2rad(tilt)
    rotation = np.array([[np.cos(theta), -np.sin(theta)], [np.sin(theta), np.cos(theta)]])
    for index, offset, value in [(36, 0, pupil), (42, 140, pupil if right is None else right)]:
        current = eye.copy()
        if closed:
            current[:, 1] = 70
        current = (current - (60, 70)) @ rotation.T + (60 + offset, 70)
        points[index : index + 6] = current
        center = (np.array(value) - (60, 70)) @ rotation.T + (60 + offset, 70)
        cv2.circle(gray, tuple(np.rint(center).astype(int)), 6, 0, -1)
    return gray, points


@pytest.mark.parametrize(
    "pupil,label",
    [
        ((60, 70), "CENTER"),
        ((42, 70), "LEFT"),
        ((78, 70), "RIGHT"),
        ((60, 60), "UP"),
        ((60, 80), "DOWN"),
    ],
)
@pytest.mark.parametrize("tilt", [0.0, 25.0, -25.0])
def test_pupil_direction_with_eye_rotation(pupil, label, tilt):
    actual, _ = eye_direction(*make_eyes(pupil, tilt=tilt))
    assert actual == label


@pytest.mark.parametrize(
    "case", ["closed", "conflict", "flat", "out_of_frame", "small", "head_rotation"]
)
def test_eye_failure_modes_are_unknown(case):
    gray, points = make_eyes((60, 70))
    options = {}
    if case == "closed":
        gray, points = make_eyes((60, 70), closed=True)
    if case == "conflict":
        gray, points = make_eyes((42, 70), right=(78, 70))
    if case == "flat":
        gray[:] = 240
    if case == "out_of_frame":
        points[36:42] -= 500
    if case == "small":
        points[36:42] = points[36:42].mean(axis=0)
    if case == "head_rotation":
        options["head_angles"] = np.array([0, 50, 0])
    assert eye_direction(gray, points, **options) == ("UNKNOWN", None)
