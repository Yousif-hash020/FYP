"""
NeuroProctor AI — L2CS-Net Eye Gaze Direction Estimator.
Primary Engine: Appearance-based L2CS-Net (ResNet-50) fine-tuned on strictly
subject-disjoint Gaze360 SCRFD crops (canonical 3D gaze vector).
Legacy Fallback: Head-Compensated NICR + 3D Head Pose Geometry when called with
(head_pose, landmarks) only. Output direction enum:
SCREEN, LOOKING_LEFT, LOOKING_RIGHT, LOOKING_DOWN, LOOKING_UP, UNKNOWN.
"""

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Optional, Tuple
import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torchvision.models.resnet import Bottleneck

from .head_pose import HeadPoseResult
from .facial_landmarks import LandmarkResult


class L2CSNet(nn.Module):
    """L2CS-Net ResNet-50 appearance-based gaze estimation architecture."""

    def __init__(self, block=Bottleneck, layers=(3, 4, 6, 3), num_bins: int = 90):
        super().__init__()
        self.inplanes = 64
        self.num_bins = num_bins
        self.conv1 = nn.Conv2d(3, 64, kernel_size=7, stride=2, padding=3, bias=False)
        self.bn1 = nn.BatchNorm2d(64)
        self.relu = nn.ReLU(inplace=True)
        self.maxpool = nn.MaxPool2d(kernel_size=3, stride=2, padding=1)
        self.layer1 = self._make_layer(block, 64, layers[0])
        self.layer2 = self._make_layer(block, 128, layers[1], stride=2)
        self.layer3 = self._make_layer(block, 256, layers[2], stride=2)
        self.layer4 = self._make_layer(block, 512, layers[3], stride=2)
        self.avgpool = nn.AdaptiveAvgPool2d((1, 1))
        feat_dim = 512 * block.expansion
        self.fc_yaw_gaze = nn.Linear(feat_dim, num_bins)
        self.fc_pitch_gaze = nn.Linear(feat_dim, num_bins)
        self.fc_finetune = nn.Linear(feat_dim + 3, 3)

    def _make_layer(self, block, planes, blocks, stride=1):
        downsample = None
        if stride != 1 or self.inplanes != planes * block.expansion:
            downsample = nn.Sequential(
                nn.Conv2d(self.inplanes, planes * block.expansion, kernel_size=1, stride=stride, bias=False),
                nn.BatchNorm2d(planes * block.expansion),
            )
        layers = [block(self.inplanes, planes, stride, downsample)]
        self.inplanes = planes * block.expansion
        for _ in range(1, blocks):
            layers.append(block(self.inplanes, planes))
        return nn.Sequential(*layers)

    def forward(self, x: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        x = self.maxpool(self.relu(self.bn1(self.conv1(x))))
        x = self.layer4(self.layer3(self.layer2(self.layer1(x))))
        x = torch.flatten(self.avgpool(x), 1)
        return self.fc_yaw_gaze(x), self.fc_pitch_gaze(x)


@dataclass
class GazeResult:
    gaze_yaw: float        # gaze yaw in degrees (canonical atan2(-x, -z))
    gaze_pitch: float      # gaze pitch in degrees (canonical arcsin(-y))
    iris_h_ratio: float    # horizontal iris ratio [0=left, 1=right] or 0.5 in appearance mode
    iris_v_ratio: float    # vertical iris ratio [0=top, 1=bottom] or 0.5 in appearance mode
    direction: str         # SCREEN, LOOKING_LEFT, LOOKING_RIGHT, LOOKING_DOWN, LOOKING_UP, UNKNOWN
    is_on_screen: bool
    confidence: float


_LEGACY_DIR_MAP = {
    "LEFT": "LOOKING_LEFT",
    "RIGHT": "LOOKING_RIGHT",
    "UP": "LOOKING_UP",
    "DOWN": "LOOKING_DOWN",
    "FORWARD": "SCREEN",
    "TILTED": "UNKNOWN",
}


class GazeEstimator:
    """Hybrid Appearance + Geometric Gaze Direction Estimator."""

    def __init__(
        self,
        weights_path: Optional[str] = None,
        eye_yaw_gain: float = 40.0,
        eye_pitch_gain: float = 30.0,
        screen_yaw_tolerance: float = 18.0,
        screen_pitch_tolerance: float = 14.0,
        device: Optional[str] = None,
    ):
        if weights_path is None:
            default_path = Path(__file__).resolve().parent.parent / "models" / "gaze" / "l2cs_scrfd_ft.pth"
            weights_path = str(default_path)

        if device is None:
            device = "cuda" if torch.cuda.is_available() else "cpu"

        self.weights_path = str(weights_path)
        self.device = device
        self.eye_yaw_gain = eye_yaw_gain
        self.eye_pitch_gain = eye_pitch_gain
        self.screen_yaw_tolerance = screen_yaw_tolerance
        self.screen_pitch_tolerance = screen_pitch_tolerance

        self.model: Optional[L2CSNet] = None
        self.crop_scale = 0.75
        self.crop_dy_frac = 0.08
        self.crop_out_size = 224

        if os.path.exists(self.weights_path):
            ckpt = torch.load(self.weights_path, map_location="cpu", weights_only=True)
            sd = ckpt["state_dict"] if (isinstance(ckpt, dict) and "state_dict" in ckpt) else ckpt
            cp = ckpt.get("crop_params", {}) if isinstance(ckpt, dict) else {}
            self.crop_scale = float(cp.get("scale", 0.75))
            self.crop_dy_frac = float(cp.get("dy_frac", 0.08))
            self.crop_out_size = int(cp.get("out_size", 224))

            self.model = L2CSNet().to(self.device).eval()
            self.model.load_state_dict(sd, strict=True)
            self._bins_raw = (torch.arange(90, dtype=torch.float32, device=self.device) * 4.0 - 178.0).unsqueeze(0)
            self._mean = torch.tensor([0.485, 0.456, 0.406], device=self.device).view(1, 3, 1, 1)
            self._std = torch.tensor([0.229, 0.224, 0.225], device=self.device).view(1, 3, 1, 1)

    def _classify_5way(self, yaw_deg: float, pitch_deg: float) -> Tuple[str, bool]:
        if abs(yaw_deg) <= self.screen_yaw_tolerance and abs(pitch_deg) <= self.screen_pitch_tolerance:
            return "SCREEN", True
        if (abs(yaw_deg) / self.screen_yaw_tolerance) >= (abs(pitch_deg) / self.screen_pitch_tolerance):
            return ("LOOKING_LEFT" if yaw_deg > 0 else "LOOKING_RIGHT"), False
        return ("LOOKING_UP" if pitch_deg > 0 else "LOOKING_DOWN"), False

    def estimate_from_frame(
        self,
        frame: Optional[np.ndarray],
        bbox: Tuple[float, float, float, float],
        head_pose: Optional[HeadPoseResult] = None,
        landmarks: Optional[LandmarkResult] = None,
    ) -> GazeResult:
        """Estimates 3D gaze yaw/pitch & proctoring direction directly from frame + bbox."""
        if landmarks is not None and landmarks.is_blink:
            return GazeResult(
                gaze_yaw=float(head_pose.yaw) if head_pose is not None else 0.0,
                gaze_pitch=float(head_pose.pitch) if head_pose is not None else 0.0,
                iris_h_ratio=0.5,
                iris_v_ratio=0.5,
                direction="UNKNOWN",
                is_on_screen=True,
                confidence=0.5,
            )

        if (
            self.model is None
            or frame is None
            or not isinstance(frame, np.ndarray)
            or frame.size == 0
            or frame.ndim != 3
            or not np.isfinite(list(bbox)).all()
        ):
            if head_pose is not None and landmarks is not None:
                return self.estimate(head_pose, landmarks)
            return GazeResult(0.0, 0.0, 0.5, 0.5, "UNKNOWN", False, 0.0)

        h, w = frame.shape[:2]
        x1, y1, x2, y2 = [float(v) for v in bbox]
        bw, bh = x2 - x1, y2 - y1
        if bw < 8.0 or bh < 8.0 or h < 12 or w < 12:
            if head_pose is not None and landmarks is not None:
                return self.estimate(head_pose, landmarks)
            return GazeResult(0.0, 0.0, 0.5, 0.5, "UNKNOWN", False, 0.0)

        cx = (x1 + x2) / 2.0
        cy = (y1 + y2) / 2.0 + self.crop_dy_frac * bh
        nx1 = max(0, int(cx - bw * self.crop_scale / 2.0))
        ny1 = max(0, int(cy - bh * self.crop_scale / 2.0))
        nx2 = min(w, int(cx + bw * self.crop_scale / 2.0))
        ny2 = min(h, int(cy + bh * self.crop_scale / 2.0))
        crop = frame[ny1:ny2, nx1:nx2] if (nx2 - nx1 >= 12 and ny2 - ny1 >= 12) else frame
        resized = cv2.resize(crop, (self.crop_out_size, self.crop_out_size), interpolation=cv2.INTER_LINEAR)
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB).transpose(2, 0, 1).astype(np.float32) / 255.0

        t = (torch.from_numpy(rgb).unsqueeze(0).to(self.device) - self._mean) / self._std
        with torch.inference_mode():
            yl, pl = self.model(t)
            yp = F.softmax(yl, dim=1)
            pp = F.softmax(pl, dim=1)
            yaw_deg = float(-((yp * self._bins_raw).sum(dim=1)).item())
            pitch_deg = float(-((pp * self._bins_raw).sum(dim=1)).item())
            conf = float(min(1.0, 0.5 * (float(yp.max().item()) + float(pp.max().item())) * 1.6 + 0.35))

        direction, is_on_screen = self._classify_5way(yaw_deg, pitch_deg)
        return GazeResult(
            gaze_yaw=round(yaw_deg, 2),
            gaze_pitch=round(pitch_deg, 2),
            iris_h_ratio=0.5,
            iris_v_ratio=0.5,
            direction=direction,
            is_on_screen=is_on_screen,
            confidence=round(conf, 3),
        )

    def estimate(
        self,
        head_pose: HeadPoseResult,
        landmarks: LandmarkResult,
        frame: Optional[np.ndarray] = None,
        bbox: Optional[Tuple[float, float, float, float]] = None,
    ) -> GazeResult:
        """Backward-compatible gaze entry point."""
        if frame is not None and bbox is not None and self.model is not None:
            return self.estimate_from_frame(frame, bbox, head_pose=head_pose, landmarks=landmarks)

        if landmarks.is_blink:
            return GazeResult(
                gaze_yaw=head_pose.yaw,
                gaze_pitch=head_pose.pitch,
                iris_h_ratio=0.5,
                iris_v_ratio=0.5,
                direction="UNKNOWN",
                is_on_screen=True,
                confidence=0.5,
            )

        if abs(head_pose.yaw) > 48.0 or abs(head_pose.pitch) > 40.0:
            mapped_dir = _LEGACY_DIR_MAP.get(head_pose.direction, head_pose.direction)
            if mapped_dir not in {"SCREEN", "LOOKING_LEFT", "LOOKING_RIGHT", "LOOKING_DOWN", "LOOKING_UP", "UNKNOWN"}:
                mapped_dir = "UNKNOWN"
            return GazeResult(
                gaze_yaw=head_pose.yaw,
                gaze_pitch=head_pose.pitch,
                iris_h_ratio=0.5,
                iris_v_ratio=0.5,
                direction=mapped_dir,
                is_on_screen=False,
                confidence=0.6,
            )

        l_inner, l_outer = landmarks.left_canthi
        l_span_h = abs(l_outer[0] - l_inner[0]) + 1e-6
        l_h_ratio = np.clip((landmarks.left_iris[0] - min(l_inner[0], l_outer[0])) / l_span_h, 0.0, 1.0)

        r_inner, r_outer = landmarks.right_canthi
        r_span_h = abs(r_outer[0] - r_inner[0]) + 1e-6
        r_h_ratio = np.clip((landmarks.right_iris[0] - min(r_inner[0], r_outer[0])) / r_span_h, 0.0, 1.0)
        avg_h_ratio = float((l_h_ratio + r_h_ratio) / 2.0)

        l_eye_pts = landmarks.left_eye_points
        r_eye_pts = landmarks.right_eye_points
        l_top, l_bot = np.min(l_eye_pts[:, 1]), np.max(l_eye_pts[:, 1])
        r_top, r_bot = np.min(r_eye_pts[:, 1]), np.max(r_eye_pts[:, 1])
        l_v_ratio = np.clip((landmarks.left_iris[1] - l_top) / (l_bot - l_top + 1e-6), 0.0, 1.0)
        r_v_ratio = np.clip((landmarks.right_iris[1] - r_top) / (r_bot - r_top + 1e-6), 0.0, 1.0)
        avg_v_ratio = float((l_v_ratio + r_v_ratio) / 2.0)

        eye_yaw_offset = (avg_h_ratio - 0.5) * self.eye_yaw_gain
        eye_pitch_offset = (0.5 - avg_v_ratio) * self.eye_pitch_gain
        total_gaze_yaw = float(head_pose.yaw + eye_yaw_offset)
        total_gaze_pitch = float(head_pose.pitch + eye_pitch_offset)

        direction, is_on_screen = self._classify_5way(total_gaze_yaw, total_gaze_pitch)
        return GazeResult(
            gaze_yaw=round(total_gaze_yaw, 2),
            gaze_pitch=round(total_gaze_pitch, 2),
            iris_h_ratio=round(avg_h_ratio, 3),
            iris_v_ratio=round(avg_v_ratio, 3),
            direction=direction,
            is_on_screen=is_on_screen,
            confidence=0.88 if is_on_screen else 0.82,
        )
