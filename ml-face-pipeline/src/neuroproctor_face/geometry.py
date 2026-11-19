"""Image-coordinate geometry; outputs have no fabricated probability."""

from collections import deque
from dataclasses import dataclass

import cv2
import numpy as np

# Camera coordinates: x right, y down, z forward. Generic face, not a subject scan.
MODEL_POINTS = np.array(
    [
        (0, 0, 0),
        (0, 330, 65),
        (-225, -170, 135),
        (225, -170, 135),
        (-150, 150, 125),
        (150, 150, 125),
    ],
    dtype=np.float64,
)
POSE_INDICES = [30, 8, 36, 45, 48, 54]


@dataclass(frozen=True)
class PoseConfig:
    yaw_threshold: float = 20.0
    pitch_threshold: float = 15.0
    roll_threshold: float = 20.0
    smoothing_frames: int = 5
    calibration_frames: int = 5
    maximum_calibration_std: float = 3.0
    maximum_reprojection_ratio: float = 0.15

    def __post_init__(self):
        if (
            not all(
                np.isfinite(v) and 0 < v <= 60
                for v in (
                    self.yaw_threshold,
                    self.pitch_threshold,
                    self.roll_threshold,
                    self.maximum_calibration_std,
                )
            )
            or not 1 <= self.smoothing_frames <= 30
            or not 3 <= self.calibration_frames <= 30
            or not 0 < self.maximum_reprojection_ratio < 1
        ):
            raise ValueError("Invalid pose configuration")


def pose_angles(points, width, height, *, camera_matrix=None, distortion=None, maximum_error=0.15):
    if (
        not isinstance(points, np.ndarray)
        or points.shape != (68, 2)
        or not np.isfinite(points).all()
        or min(width, height) < 32
    ):
        return None
    image_points = points[POSE_INDICES].astype(np.float64)
    interocular = np.linalg.norm(points[45] - points[36])
    if interocular < 8 or np.linalg.matrix_rank(image_points - image_points.mean(axis=0)) < 2:
        return None
    focal = float(max(width, height))
    camera = (
        np.array([[focal, 0, width / 2], [0, focal, height / 2], [0, 0, 1]])
        if camera_matrix is None
        else np.asarray(camera_matrix, dtype=np.float64)
    )
    dist = np.zeros((4, 1)) if distortion is None else np.asarray(distortion, dtype=np.float64)
    if (
        camera.shape != (3, 3)
        or not np.isfinite(camera).all()
        or camera[0, 0] <= 0
        or camera[1, 1] <= 0
        or not np.isfinite(dist).all()
        or dist.size not in {4, 5, 8, 12, 14}
    ):
        return None
    try:
        ok, rotation, translation = cv2.solvePnP(
            MODEL_POINTS, image_points, camera, dist, flags=cv2.SOLVEPNP_ITERATIVE
        )
        if not ok or not np.isfinite(rotation).all() or translation[2, 0] <= 0:
            return None
        projected, _ = cv2.projectPoints(MODEL_POINTS, rotation, translation, camera, dist)
        error = float(
            np.sqrt(np.mean(np.sum((projected.reshape(6, 2) - image_points) ** 2, axis=1)))
            / interocular
        )
        if error > maximum_error:
            return None
        angles = np.array(cv2.RQDecomp3x3(cv2.Rodrigues(rotation)[0])[0])
        if not np.isfinite(angles).all() or np.max(np.abs(angles)) > 85:
            return None
        return angles, error
    except cv2.error:
        return None


class PoseState:
    def __init__(self, config=None):
        config = PoseConfig() if config is None else config
        self.config = config
        self.history = deque(maxlen=config.smoothing_frames)
        self.samples = deque(maxlen=config.calibration_frames)
        self.baseline = None
        self.calibrating = False

    def reset(self):
        self.history.clear()
        self.samples.clear()
        self.baseline = None
        self.calibrating = False

    def request_calibration(self):
        self.reset()
        self.calibrating = True

    def observe(self, angles):
        if angles is None or np.asarray(angles).shape != (3,) or not np.isfinite(angles).all():
            self.history.clear()
            self.samples.clear()
            return "UNKNOWN", None
        self.history.append(np.array(angles, dtype=float, copy=True))
        if self.calibrating:
            self.samples.append(np.array(angles, copy=True))
            if (
                len(self.samples) == self.config.calibration_frames
                and np.max(np.std(self.samples, axis=0)) <= self.config.maximum_calibration_std
            ):
                self.baseline = np.mean(self.samples, axis=0)
                self.calibrating = False
                self.history.clear()
                self.history.append(np.array(angles, copy=True))
        if self.baseline is None:
            return "UNKNOWN", None
        offsets = np.mean(self.history, axis=0) - self.baseline
        return self.direction(offsets), offsets.tolist()

    def direction(self, offsets):
        if offsets is None:
            return "UNKNOWN"
        pitch, yaw, roll = offsets
        direction = "FORWARD"
        if abs(yaw) >= self.config.yaw_threshold:
            direction = "RIGHT" if yaw > 0 else "LEFT"
        elif abs(pitch) >= self.config.pitch_threshold:
            direction = "DOWN" if pitch > 0 else "UP"
        elif abs(roll) >= self.config.roll_threshold:
            direction = "TILTED"
        return direction


def pupil_position(gray, eye):
    if (
        not isinstance(gray, np.ndarray)
        or gray.ndim != 2
        or gray.dtype != np.uint8
        or not isinstance(eye, np.ndarray)
        or eye.shape != (6, 2)
        or not np.isfinite(eye).all()
    ):
        return None
    horizontal = eye[3] - eye[0]
    width = float(np.linalg.norm(horizontal))
    if width < 12:
        return None
    horizontal /= width
    vertical = np.array([-horizontal[1], horizontal[0]])
    upper, lower = eye[[1, 2]].mean(axis=0), eye[[4, 5]].mean(axis=0)
    height = float(np.dot(lower - upper, vertical))
    if height / width < 0.18:
        return None
    x, y, w, h = cv2.boundingRect(eye.astype(np.int32))
    if x < 0 or y < 0 or x + w > gray.shape[1] or y + h > gray.shape[0] or h < 5:
        return None
    roi = gray[y : y + h, x : x + w]
    mask = np.zeros(roi.shape, np.uint8)
    cv2.fillConvexPoly(mask, np.rint(eye - (x, y)).astype(np.int32), 255)
    pixels = roi[mask > 0]
    if pixels.size < 30 or float(pixels.std()) < 8 or float(np.percentile(pixels, 90)) < 45:
        return None
    threshold = min(75.0, float(np.percentile(pixels, 20)))
    dark = ((roi <= threshold) & (mask > 0)).astype(np.uint8)
    count, _, stats, centroids = cv2.connectedComponentsWithStats(dark)
    candidates = [
        i for i in range(1, count) if 0.025 <= stats[i, cv2.CC_STAT_AREA] / pixels.size <= 0.3
    ]
    if len(candidates) != 1:
        return None
    center = centroids[candidates[0]] + (x, y)
    rx = float(np.dot(center - eye[0], horizontal) / width)
    ry = float(np.dot(center - upper, vertical) / height)
    return (rx, ry) if 0.1 < rx < 0.9 and 0.1 < ry < 0.9 else None


def eye_direction(gray, points, *, maximum_head_angle=35.0, head_angles=None):
    if not isinstance(points, np.ndarray) or points.shape != (68, 2):
        return "UNKNOWN", None
    if head_angles is not None and np.max(np.abs(np.asarray(head_angles)[:2])) > maximum_head_angle:
        return "UNKNOWN", None
    positions = [
        pupil_position(gray, points[start : start + 6].astype(float)) for start in (36, 42)
    ]
    if any(p is None for p in positions):
        return "UNKNOWN", None
    if np.max(np.abs(np.subtract(*positions))) > 0.2:
        return "UNKNOWN", None
    position = np.mean(positions, axis=0)
    return classify_pupil(position), tuple(float(v) for v in position)


def classify_pupil(position):
    x, y = position
    direction = "CENTER"
    if x < 0.35:
        direction = "LEFT"
    elif x > 0.65:
        direction = "RIGHT"
    elif y < 0.3:
        direction = "UP"
    elif y > 0.7:
        direction = "DOWN"
    return direction
