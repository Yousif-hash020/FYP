"""Optional pinned head/gaze research models; never biometric verdicts.

6DRepNet deploy topology adapted from thohemp/6DRepNet (MIT, license bundled).
L2CS heads follow Ahmednull/L2CS-Net (MIT, license bundled). No downloads occur.
"""

import cv2
import numpy as np
import torch
from PIL import Image
from torch import nn

from neuroproctor_face.detection import checked, validate_rgb

HEAD_SHA = "9bdcd0e072df0d21e92288b40ea1d1b3cf7173c44728ab9c45c4d673f361e018"
GAZE_SHA = "8a7f3480d868dd48261e1d59f915b0ef0bb33ea12ea00938fb2168f212080665"


def face_crop(rgb, box, margin=0.0):
    validate_rgb(rgb)
    box = np.asarray(box, float)
    if (
        box.shape != (4,)
        or not np.isfinite(box).all()
        or min(box[2:] - box[:2]) < 32
        or not 0 <= margin <= 0.5
    ):
        return None
    w, h = box[2:] - box[:2]
    x1, y1 = np.floor(np.maximum(0, box[:2] - (w, h) * np.array(margin))).astype(int)
    x2, y2 = np.ceil(
        np.minimum((rgb.shape[1], rgb.shape[0]), box[2:] + (w, h) * np.array(margin))
    ).astype(int)
    crop = rgb[y1:y2, x1:x2]
    if min(crop.shape[:2]) < 32 or crop.mean() < 25 or crop.mean() > 235 or crop.std() < 8:
        return None
    return np.ascontiguousarray(crop)


def rotation_6d(values):
    x = nn.functional.normalize(values[:, :3], dim=1, eps=1e-8)
    z = nn.functional.normalize(torch.cross(x, values[:, 3:6], dim=1), dim=1, eps=1e-8)
    y = torch.cross(z, x, dim=1)
    return torch.stack((x, y, z), dim=2)


def euler_angles(matrix):
    matrix = np.asarray(matrix, float)
    if matrix.shape != (3, 3) or not np.isfinite(matrix).all():
        return None
    sy = np.hypot(matrix[0, 0], matrix[1, 0])
    pitch = (
        np.arctan2(matrix[2, 1], matrix[2, 2])
        if sy >= 1e-6
        else np.arctan2(-matrix[1, 2], matrix[1, 1])
    )
    yaw = np.arctan2(-matrix[2, 0], sy)
    roll = np.arctan2(matrix[1, 0], matrix[0, 0]) if sy >= 1e-6 else 0.0
    return np.degrees([pitch, yaw, roll])


class RepBlock(nn.Module):
    def __init__(self, input_channels, output_channels, stride, groups=1):
        super().__init__()
        self.rbr_reparam = nn.Conv2d(input_channels, output_channels, 3, stride, 1, groups=groups)

    def forward(self, x):
        return torch.relu(self.rbr_reparam(x))


class HeadNetwork(nn.Module):
    def __init__(self):
        super().__init__()
        self.layer0 = RepBlock(3, 64, 2)
        previous, index = 64, 1
        for stage, (channels, count) in enumerate([(128, 4), (256, 6), (512, 16), (2048, 1)], 1):
            blocks = []
            for block in range(count):
                groups = 2 if index in range(2, 27, 2) else 1
                blocks.append(RepBlock(previous, channels, 2 if block == 0 else 1, groups))
                previous, index = channels, index + 1
            setattr(self, f"layer{stage}", nn.Sequential(*blocks))
        self.gap = nn.AdaptiveAvgPool2d(1)
        self.linear_reg = nn.Linear(2048, 6)

    def forward(self, x):
        for stage in range(5):
            x = getattr(self, f"layer{stage}")(x)
        return rotation_6d(self.linear_reg(torch.flatten(self.gap(x), 1)))


class ResearchNetwork:
    def _setup(self, model, path, digest, size, device):
        if device not in {"cuda", "cpu"}:
            raise ValueError("Invalid research model device")
        checked(path, digest, size)
        weights = torch.load(path, map_location="cpu", weights_only=True)
        model.load_state_dict(weights, strict=True)
        self.device = device if device != "cuda" or torch.cuda.is_available() else "cpu"
        self.fallbacks = int(self.device != device)
        self.model = model.eval()
        try:
            self.model.to(self.device)
        except torch.cuda.OutOfMemoryError:
            self.model.cpu()
            self.device, self.fallbacks = "cpu", self.fallbacks + 1
            torch.cuda.empty_cache()

    def forward(self, tensor):
        with torch.inference_mode():
            try:
                return self.model(tensor.to(self.device))
            except torch.cuda.OutOfMemoryError:
                if self.device != "cuda":
                    raise
                self.model.cpu()
                self.device, self.fallbacks = "cpu", self.fallbacks + 1
                torch.cuda.empty_cache()
                return self.model(tensor.cpu())

    def close(self):
        if self.model is None:
            return
        self.model.cpu()
        self.model = None
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


class LearnedHeadPose(ResearchNetwork):
    model_id = "6drepnet-300wlp-aflw2000:" + HEAD_SHA

    def __init__(self, path, *, device="cuda", margin=0.2, axis_signs=(1, 1, 1)):
        from torchvision import transforms

        if (
            not 0 <= margin <= 0.5
            or len(axis_signs) != 3
            or any(v not in {-1, 1} for v in axis_signs)
        ):
            raise ValueError("Invalid crop margin")
        self.margin = margin
        self.axis_signs = np.array(axis_signs)
        self.transform = transforms.Compose(
            [
                transforms.Resize(224),
                transforms.CenterCrop(224),
                transforms.ToTensor(),
                transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
            ]
        )
        self._setup(HeadNetwork(), path, HEAD_SHA, 157315191, device)

    def estimate(self, rgb, box):
        crop = face_crop(rgb, box, self.margin)
        if crop is None:
            return None
        tensor = self.transform(Image.fromarray(crop))[None]
        angles = euler_angles(self.forward(tensor)[0].cpu().numpy())
        return (
            angles * self.axis_signs if angles is not None and np.isfinite(angles).all() else None
        )


class LearnedGaze(ResearchNetwork):
    model_id = "l2cs-gaze360-mirror-unverified:" + GAZE_SHA

    def __init__(
        self, path, *, device="cuda", axis_order=(0, 1), axis_signs=(1, 1), direction_threshold=10.0
    ):
        from torchvision import transforms
        from torchvision.models.resnet import Bottleneck, ResNet

        if (
            sorted(axis_order) != [0, 1]
            or len(axis_signs) != 2
            or any(v not in {-1, 1} for v in axis_signs)
            or not 1 <= direction_threshold <= 45
        ):
            raise ValueError("Invalid gaze convention")
        self.axis_order, self.axis_signs = list(axis_order), np.array(axis_signs)
        self.direction_threshold = direction_threshold

        class GazeNetwork(ResNet):
            def __init__(self):
                super().__init__(Bottleneck, [3, 4, 6, 3])
                self.fc = nn.Identity()
                self.fc_yaw_gaze = nn.Linear(2048, 90)
                self.fc_pitch_gaze = nn.Linear(2048, 90)
                self.fc_finetune = nn.Linear(2051, 3)

            def forward(self, x):
                features = self._forward_impl(x)
                return self.fc_yaw_gaze(features), self.fc_pitch_gaze(features)

        self.transform = transforms.Compose(
            [
                transforms.ToPILImage(),
                transforms.Resize(448),
                transforms.ToTensor(),
                transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
            ]
        )
        self._setup(GazeNetwork(), path, GAZE_SHA, 95849977, device)

    def estimate(self, rgb, box):
        crop = face_crop(rgb, box)
        if crop is None:
            return None
        crop = cv2.resize(crop, (224, 224))
        heads = self.forward(self.transform(crop)[None])
        # Preserve model head order; evaluator declares the camera-axis conversion.
        raw = np.array(
            [
                float(
                    (torch.softmax(v, dim=1) * torch.arange(90, device=self.device)).sum() * 4 - 180
                )
                for v in heads
            ]
        )
        return raw[self.axis_order] * self.axis_signs

    def direction(self, angles):
        if angles is None or np.asarray(angles).shape != (2,) or not np.isfinite(angles).all():
            return "UNKNOWN"
        yaw, pitch = angles
        t = self.direction_threshold
        return (
            "RIGHT"
            if yaw >= t
            else "LEFT"
            if yaw <= -t
            else "DOWN"
            if pitch >= t
            else "UP"
            if pitch <= -t
            else "CENTER"
        )
