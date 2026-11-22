"""
NeuroProctor AI — Continuous 6DRepNet Head Pose Estimator.
Backend: PyTorch on CUDA / CPU.
Architecture: Continuous 6D Rotation Representation (Hempel et al., ICIP 2022).
Features:
- Complete elimination of Euler gimbal lock via SO(3) continuous manifold
- Directional 5-way classification (FORWARD, LEFT, RIGHT, DOWN, UP)
- Calibrated exam proctoring deadbands with Answer-Sheet & Writing Posture Awareness
- Ordinary downward head movement is recognized as normal writing behavior
"""

from dataclasses import dataclass
from typing import Tuple, Dict, Any, Optional
from pathlib import Path
import cv2
import numpy as np
import torch
from PIL import Image
try:
    from sixdrepnet import SixDRepNet, utils
except ImportError:
    SixDRepNet = None
    utils = None

from .model_paths import get_model_path


@dataclass
class HeadPoseResult:
    pitch: float               # Nodding up/down in degrees [-90, 90]
    yaw: float                 # Turning left/right in degrees [-90, 90]
    roll: float                # Tilting sideways in degrees [-90, 90]
    direction: str             # FORWARD, LEFT, RIGHT, DOWN, UP, TILTED
    rotation_matrix: np.ndarray# (3, 3) float32 SO(3) matrix
    is_forward: bool
    confidence: float = 1.0
    is_writing_posture: bool = False
    exam_posture: str = "SCREEN_READING"

    @property
    def angles(self) -> Tuple[float, float, float]:
        return (self.yaw, self.pitch, self.roll)


class HeadPoseEstimator:
    """6DRepNet Continuous SO(3) Head Pose Estimator with Exam Posture Awareness."""

    def __init__(
        self,
        weights_path: Optional[str] = None,
        device: Optional[str] = None,
        yaw_threshold: float = 22.0,
        pitch_threshold: float = 18.0,
        roll_threshold: float = 20.0,
        writing_pitch_min: float = -48.0,
        writing_pitch_max: float = -10.0,
        writing_yaw_max: float = 28.0,
    ):
        if weights_path is None:
            weights_path = str(get_model_path("head_pose/6DRepNet_300W_LP_AFLW2000.pth"))

        if device is None:
            device = "cuda" if torch.cuda.is_available() else "cpu"

        self.weights_path = str(weights_path)
        self.device = device
        self.yaw_threshold = yaw_threshold
        self.pitch_threshold = pitch_threshold
        self.roll_threshold = roll_threshold
        self.writing_pitch_min = writing_pitch_min
        self.writing_pitch_max = writing_pitch_max
        self.writing_yaw_max = writing_yaw_max

        gpu_id = 0 if device == "cuda" and torch.cuda.is_available() else -1
        self.model = SixDRepNet(gpu_id=gpu_id, dict_path=self.weights_path)

    def estimate(
        self,
        frame: np.ndarray,
        bbox: Tuple[float, float, float, float]
    ) -> HeadPoseResult:
        """Estimates 3D head pose Euler angles and rotation matrix from face crop."""
        if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
            return HeadPoseResult(
                pitch=0.0, yaw=0.0, roll=0.0,
                direction="FORWARD",
                rotation_matrix=np.eye(3, dtype=np.float32),
                is_forward=True, confidence=0.0,
                is_writing_posture=False,
                exam_posture="SCREEN_READING",
            )

        h_frame, w_frame = frame.shape[:2]
        x1, y1, x2, y2 = [int(v) for v in bbox]
        x1 = max(0, min(w_frame - 1, x1))
        y1 = max(0, min(h_frame - 1, y1))
        x2 = max(x1 + 1, min(w_frame, x2))
        y2 = max(y1 + 1, min(h_frame, y2))

        crop = frame[y1:y2, x1:x2]
        if crop.size == 0 or crop.shape[0] < 8 or crop.shape[1] < 8:
            return HeadPoseResult(
                pitch=0.0, yaw=0.0, roll=0.0,
                direction="FORWARD",
                rotation_matrix=np.eye(3, dtype=np.float32),
                is_forward=True, confidence=0.0,
                is_writing_posture=False,
                exam_posture="SCREEN_READING",
            )

        # RepVGG backbone forward
        img_rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
        img_pil = Image.fromarray(img_rgb)
        img_tensor = self.model.transformations(img_pil)[None, :]
        if self.model.gpu != -1:
            img_tensor = img_tensor.cuda(self.model.gpu)

        with torch.inference_mode():
            rot_mat = self.model.model(img_tensor)
            R = rot_mat[0].cpu().numpy()
            euler = utils.compute_euler_angles_from_rotation_matrices(rot_mat) * 180 / np.pi
            pitch = float(euler[:, 0].cpu().item())
            yaw = float(euler[:, 1].cpu().item())
            roll = float(euler[:, 2].cpu().item())

        # Examination-aware posture classification
        # Pitch: negative values correspond to nodding down toward desk
        is_writing_posture = False
        exam_posture = "SCREEN_READING"

        # Check if head is oriented toward desk/answer-sheet zone
        if (self.writing_pitch_min <= pitch <= self.writing_pitch_max) and (abs(yaw) <= self.writing_yaw_max):
            is_writing_posture = True
            exam_posture = "WRITING_POSTURE"
            direction = "DOWN"
            is_forward = False
        elif abs(yaw) <= self.yaw_threshold and abs(pitch) <= self.pitch_threshold:
            if abs(roll) > self.roll_threshold:
                direction = "TILTED"
                exam_posture = "TILTED"
                is_forward = False
            else:
                direction = "FORWARD"
                exam_posture = "SCREEN_READING"
                is_forward = True
        elif abs(yaw) > abs(pitch):
            direction = "RIGHT" if yaw > 0 else "LEFT"
            exam_posture = f"HEAD_TURN_{direction}"
            is_forward = False
        else:
            direction = "UP" if pitch > 0 else "DOWN"
            exam_posture = "HEAD_UP" if pitch > 0 else "HEAD_DOWN_DEEP"
            is_forward = False

        return HeadPoseResult(
            pitch=round(pitch, 2),
            yaw=round(yaw, 2),
            roll=round(roll, 2),
            direction=direction,
            rotation_matrix=R.astype(np.float32),
            is_forward=is_forward,
            confidence=1.0,
            is_writing_posture=is_writing_posture,
            exam_posture=exam_posture,
        )
