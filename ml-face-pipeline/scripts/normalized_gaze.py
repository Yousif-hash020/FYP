"""Research-only metric normalization; RGB in, camera yaw-right/pitch-down out.

Geometry follows hysts/ptgaze (MIT), pinned in pass02 acquisition evidence.
No target, screen coordinates or annotated head pose enters inference.
"""

import ast
from dataclasses import dataclass

import cv2
import numpy as np
from optimization2 import LOCAL

from neuroproctor_face.detection import validate_rgb


def template68():
    """Read only the pinned numeric literal; do not execute downloaded modules."""
    path = LOCAL / "ptgaze-source/ptgaze/common/face_model_68.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "FaceModel68")
    node = next(n for n in cls.body if isinstance(n, ast.AnnAssign) and n.target.id == "LANDMARKS")
    numeric = node.value.keywords[0].value.body.args[0]
    result = np.array(ast.literal_eval(numeric), np.float64)
    assert result.shape == (68, 3)
    return result


@dataclass(frozen=True)
class Calibration:
    matrix: np.ndarray
    distortion: np.ndarray
    size: tuple

    def __post_init__(self):
        k, d = (
            np.array(self.matrix, float, copy=True),
            np.array(self.distortion, float, copy=True).reshape(-1),
        )
        if (
            k.shape != (3, 3)
            or not np.isfinite(k).all()
            or not np.isfinite(d).all()
            or len(d) not in {4, 5, 8, 12, 14}
            or min(k[0, 0], k[1, 1]) <= 0
            or not np.allclose(k[2], [0, 0, 1])
            or len(self.size) != 2
            or any(type(v) is not int or v < 32 for v in self.size)
        ):
            raise ValueError("Valid metric camera calibration and resolution required")
        k.setflags(write=False)
        d.setflags(write=False)
        object.__setattr__(self, "matrix", k)
        object.__setattr__(self, "distortion", d)


def normalize_rotation(center, head_rotation):
    center, head_rotation = np.asarray(center, float).reshape(3), np.asarray(head_rotation, float)
    if not np.isfinite(center).all() or center[2] <= 0 or head_rotation.shape != (3, 3):
        raise ValueError("Invalid estimated camera pose")
    if (
        not np.isfinite(head_rotation).all()
        or not np.allclose(head_rotation @ head_rotation.T, np.eye(3), atol=1e-5)
        or not np.isclose(np.linalg.det(head_rotation), 1.0, atol=1e-5)
    ):
        raise ValueError("Invalid head rotation")
    z = center / np.linalg.norm(center)
    y = np.cross(z, head_rotation[:, 0])
    if np.linalg.norm(y) < 1e-6:
        raise ValueError("Degenerate normalization axes")
    y /= np.linalg.norm(y)
    x = np.cross(y, z)
    x /= np.linalg.norm(x)
    return np.vstack([x, y, z])


def projection(camera_matrix, center, rotation):
    virtual = np.array([[960.0, 0.0, 112.0], [0.0, 960.0, 112.0], [0.0, 0.0, 1.0]])
    scale = np.diag([1.0, 1.0, 0.6 / np.linalg.norm(center)])
    return virtual @ scale @ rotation @ np.linalg.inv(camera_matrix)


def camera_angles(pitch_yaw_radians, rotation):
    values = np.asarray(pitch_yaw_radians, float)
    if values.shape != (2,) or not np.isfinite(values).all() or np.any(np.abs(values) > np.pi):
        raise ValueError("Invalid normalized gaze angles")
    pitch, yaw = values
    vector = -np.array([np.cos(pitch) * np.sin(yaw), np.sin(pitch), np.cos(pitch) * np.cos(yaw)])
    vector = vector @ rotation  # inverse rotation for a row vector; no depth scaling
    return np.degrees(
        [np.arctan2(vector[0], -vector[2]), np.arctan2(vector[1], np.hypot(vector[0], vector[2]))]
    )


class MetricNormalizer:
    def __init__(self, calibration, *, fit="all68"):
        if fit not in {"all68", "six"}:
            raise ValueError("Unknown fixed pose-fit variant")
        self.camera = calibration
        self.model = template68()
        self.indices = np.arange(68) if fit == "all68" else np.array([36, 39, 42, 45, 48, 54])

    def prepare(self, rgb, landmarks):
        validate_rgb(rgb)
        if rgb.shape[1::-1] != self.camera.size:
            raise ValueError("Frame resolution differs from calibrated camera")
        points = np.asarray(landmarks, float)
        if points.shape != (68, 2) or not np.isfinite(points).all():
            raise ValueError("Native68 finite image landmarks required")
        k, dist = self.camera.matrix, self.camera.distortion
        undistorted = cv2.undistortPoints(points[:, None], k, dist, P=k).reshape(68, 2)
        indices = self.indices
        success, rvec, tvec = cv2.solvePnP(
            self.model[indices],
            undistorted[indices],
            k,
            np.zeros(5),
            np.zeros(3),
            np.array([0.0, 0.0, 1.0]),
            useExtrinsicGuess=True,
            flags=cv2.SOLVEPNP_ITERATIVE,
        )
        if not success:
            raise ValueError("Pose fitting unavailable")
        rmat = cv2.Rodrigues(rvec)[0]
        posed = self.model @ rmat.T + tvec.reshape(3)
        center = posed[[36, 39, 42, 45, 31, 35]].mean(axis=0)  # ETH eye/nose center
        if not 0.15 < center[2] < 3:
            raise ValueError("Implausible estimated metric face distance")
        reconstructed = cv2.projectPoints(self.model[indices], rvec, tvec, k, np.zeros(5))[
            0
        ].reshape(-1, 2)
        residual = float(np.linalg.norm(reconstructed - undistorted[indices], axis=1).mean())
        eye_width = np.linalg.norm(undistorted[36] - undistorted[45])
        if eye_width < 16 or residual / eye_width > 0.15:
            raise ValueError("Unreliable geometry: normalized reprojection error")
        rot = normalize_rotation(center, rmat)
        warp = projection(k, center, rot)
        image = cv2.undistort(rgb, k, dist)
        patch = cv2.warpPerspective(image, warp, (224, 224))
        if patch.std() < 8 or patch.mean() < 20 or patch.mean() > 240:
            raise ValueError("Insufficient normalized face detail")
        return (
            patch,
            rot,
            {
                "center_m": center.tolist(),
                "reprojection_error_px": residual,
                "head_rotation": rmat.tolist(),
            },
        )
