"""CPU facial landmarks and diagnostic orientation/pupil estimates.

Independent adapter implementation; never imports upstream application code.
No calibrated accuracy/confidence is invented. These outputs cannot enable alerts.
"""

import hashlib
from collections import deque
from pathlib import Path

import cv2
import numpy as np

LANDMARK_SHA256 = "fbdc2cb80eb9aa7a758672cbfdda32ba6300efe9b6e6c7a299ff7e736b11b92f"
MODEL_POINTS = np.array(
    [
        (0, 0, 0),
        (0, -330, -65),
        (-225, 170, -135),
        (225, 170, -135),
        (-150, -150, -125),
        (150, -150, -125),
    ],
    dtype=np.float64,
)


def unknown(reason):
    return {
        "quality": reason,
        "head_direction": "UNKNOWN",
        "eye_direction": "UNKNOWN",
        "confidence": None,
        "diagnostic_only": True,
        "landmarks": None,
        "angles": None,
        "alerts_enabled": False,
    }


def pose_angles(points, width, height):
    if points.shape != (68, 2) or not np.isfinite(points).all() or width < 16 or height < 16:
        return None
    camera = np.array([[width, 0, width / 2], [0, width, height / 2], [0, 0, 1]], dtype=np.float64)
    ok, rotation, translation = cv2.solvePnP(
        MODEL_POINTS,
        points[[30, 8, 36, 45, 48, 54]].astype(np.float64),
        camera,
        np.zeros((4, 1)),
        flags=cv2.SOLVEPNP_ITERATIVE,
    )
    if not ok or not np.isfinite(rotation).all() or translation[2, 0] <= 0:
        return None
    matrix, _ = cv2.Rodrigues(rotation)
    angles = np.asarray(cv2.RQDecomp3x3(matrix)[0], dtype=float)
    if not np.isfinite(angles).all():
        return None
    return angles  # pitch, yaw, roll; camera-frame estimates, not gaze ground truth


def pupil_position(gray, points):
    """Return a normalized dark-region centroid only for an open usable eye."""
    if points.shape != (6, 2) or not np.isfinite(points).all():
        return None
    width = np.linalg.norm(points[0] - points[3])
    if width < 12:
        return None
    aspect = (np.linalg.norm(points[1] - points[5]) + np.linalg.norm(points[2] - points[4])) / (
        2 * width
    )
    if aspect < 0.18:
        return None  # blink/closed eye is unknown, never a direction
    x, y, w, h = cv2.boundingRect(points.astype(np.int32))
    if x < 0 or y < 0 or x + w > gray.shape[1] or y + h > gray.shape[0] or h < 5:
        return None
    roi = gray[y : y + h, x : x + w]
    mask = np.zeros(roi.shape, dtype=np.uint8)
    cv2.fillConvexPoly(mask, (points - (x, y)).astype(np.int32), 255)
    pixels = roi[mask > 0]
    if pixels.size < 20 or float(pixels.std()) < 8:
        return None
    threshold = min(70, float(np.percentile(pixels, 20)))
    dark = ((roi <= threshold) & (mask > 0)).astype(np.uint8)
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(dark)
    candidates = [
        i for i in range(1, count) if 0.025 <= stats[i, cv2.CC_STAT_AREA] / pixels.size <= 0.35
    ]
    if len(candidates) != 1:
        return None
    cx, cy = centroids[candidates[0]]
    if not 0.1 < cx / w < 0.9 or not 0.1 < cy / h < 0.9:
        return None
    return (float(cx / w), float(cy / h))


def eye_direction(gray, points):
    positions = [pupil_position(gray, points[start : start + 6]) for start in (36, 42)]
    if any(p is None for p in positions):
        return "UNKNOWN"
    left, right = positions
    if abs(left[0] - right[0]) > 0.2 or abs(left[1] - right[1]) > 0.2:
        return "UNKNOWN"
    x, y = np.mean(positions, axis=0)
    if x < 0.35:
        return "LOOKING_LEFT"
    if x > 0.65:
        return "LOOKING_RIGHT"
    if y < 0.3:
        return "LOOKING_UP"
    if y > 0.7:
        return "LOOKING_DOWN"
    return "CENTER"


class OrientationState:
    """One instance per authorized session; calibration is an explicit operation."""

    def __init__(self):
        self.baseline = None
        self.history = deque(maxlen=5)

    def reset(self):
        self.baseline = None
        self.history.clear()

    def observe(self, angles, *, calibrate=False):
        if angles is None:
            self.history.clear()
            return "UNKNOWN", None
        self.history.append(np.asarray(angles, dtype=float))
        smoothed = np.mean(self.history, axis=0)
        if calibrate:
            self.baseline = smoothed.copy()
        if self.baseline is None:
            return "UNKNOWN", smoothed.tolist()
        pitch, yaw, roll = smoothed - self.baseline
        direction = "FORWARD"
        if abs(yaw) >= 20:
            direction = "LOOKING_RIGHT" if yaw > 0 else "LOOKING_LEFT"
        elif abs(pitch) >= 15:
            direction = "LOOKING_DOWN" if pitch > 0 else "LOOKING_UP"
        elif abs(roll) >= 20:
            direction = "TILTED"
        return direction, [float(pitch), float(yaw), float(roll)]


class FaceDiagnostics:
    def __init__(self, predictor_path: Path):
        if hashlib.sha256(predictor_path.read_bytes()).hexdigest() != LANDMARK_SHA256:
            raise ValueError("Unrecognized facial-landmark artifact")
        import dlib

        self.detector = dlib.get_frontal_face_detector()
        self.predictor = dlib.shape_predictor(str(predictor_path))

    def estimate(self, rgb, state: OrientationState, *, calibrate=False):
        if (
            not isinstance(rgb, np.ndarray)
            or rgb.dtype != np.uint8
            or rgb.ndim != 3
            or rgb.shape[2] != 3
            or not 16 <= rgb.shape[0] <= 2160
            or not 16 <= rgb.shape[1] <= 3840
        ):
            state.reset()
            return unknown("INVALID_FRAME")
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        faces = self.detector(gray, 0)
        if len(faces) != 1:
            state.reset()
            return unknown("NO_FACE" if not faces else "MULTIPLE_FACES")
        if float(gray.std()) < 8 or cv2.Laplacian(gray, cv2.CV_64F).var() < 10:
            state.reset()
            return unknown("POOR_IMAGE_QUALITY")
        shape = self.predictor(gray, faces[0])
        if shape.num_parts != 68:
            state.reset()
            return unknown("INVALID_LANDMARK_COUNT")
        points = np.array([(shape.part(i).x, shape.part(i).y) for i in range(68)], dtype=np.float64)
        angles = pose_angles(points, rgb.shape[1], rgb.shape[0])
        direction, offsets = state.observe(angles, calibrate=calibrate)
        return {
            "quality": "DIAGNOSTIC_ONLY",
            "head_direction": direction,
            "eye_direction": eye_direction(gray, points),
            "confidence": None,
            "diagnostic_only": True,
            "landmarks": points.astype(int).tolist(),
            "angles": offsets,
            "alerts_enabled": False,
            "model_sha256": LANDMARK_SHA256,
            "compute_device": "cpu",
        }
