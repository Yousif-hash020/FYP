"""Pinned MiniFASNetV2 research inference; no liveness or impersonation verdict."""

import cv2
import numpy as np

from neuroproctor_face.detection import checked, validate_rgb

PAD_SHA = "a5eb02e1843f19b5386b953cc4c9f011c3f985d0ee2bb9819eea9a142099bec0"


def pad_crop(rgb, bbox):
    validate_rgb(rgb)
    box = np.asarray(bbox, dtype=float)
    if (
        box.shape != (4,)
        or not np.isfinite(box).all()
        or (box[:2] < 0).any()
        or box[2] > rgb.shape[1]
        or box[3] > rgb.shape[0]
        or min(box[2:] - box[:2]) < 32
    ):
        raise ValueError("Invalid PAD face crop")
    x, y, x2, y2 = box
    width, height = x2 - x, y2 - y
    scale = min(2.7, (rgb.shape[0] - 1) / height, (rgb.shape[1] - 1) / width)
    center_x, center_y = x + width / 2, y + height / 2
    w, h = width * scale, height * scale
    left, top = center_x - w / 2, center_y - h / 2
    right, bottom = center_x + w / 2, center_y + h / 2
    if left < 0:
        right -= left
        left = 0
    if top < 0:
        bottom -= top
        top = 0
    if right > rgb.shape[1] - 1:
        left -= right - rgb.shape[1] + 1
        right = rgb.shape[1] - 1
    if bottom > rgb.shape[0] - 1:
        top -= bottom - rgb.shape[0] + 1
        bottom = rgb.shape[0] - 1
    cropped = rgb[int(top) : int(bottom) + 1, int(left) : int(right) + 1]
    return cv2.resize(cropped[:, :, ::-1], (80, 80))


class MiniFASPad:
    model_id = "minifasnet-v2-2.7-80:" + PAD_SHA

    def __init__(self, path, *, device="cuda", allow_cpu_fallback=True):
        import torch

        from neuroproctor_face.third_party.minifas import MiniFASNetV2

        checked(path, PAD_SHA, 1849453)
        if device not in {"cuda", "cpu"}:
            raise ValueError("Invalid PAD device")
        self.device = device if device != "cuda" or torch.cuda.is_available() else "cpu"
        if self.device != device and not allow_cpu_fallback:
            raise RuntimeError("CUDA unavailable")
        self.allow_cpu_fallback = allow_cpu_fallback
        state = torch.load(path, map_location="cpu", weights_only=True)
        if not isinstance(state, dict) or not all(
            isinstance(k, str) and isinstance(v, torch.Tensor) for k, v in state.items()
        ):
            raise ValueError("Invalid restricted PAD checkpoint")
        state = {k.removeprefix("module."): v for k, v in state.items()}
        self.model = MiniFASNetV2(conv6_kernel=(5, 5))
        self.model.load_state_dict(state, strict=True)
        self.model.eval()
        try:
            self.model.to(self.device)
        except torch.cuda.OutOfMemoryError:
            if not allow_cpu_fallback:
                raise
            self.model.cpu()
            self.device = "cpu"
            torch.cuda.empty_cache()

    def diagnose(self, rgb, bbox):
        import torch

        patch = pad_crop(rgb, bbox)
        with torch.inference_mode():
            try:
                tensor = (
                    torch.from_numpy(patch.transpose(2, 0, 1).copy())
                    .unsqueeze(0)
                    .float()
                    .to(self.device)
                )
                logits = self.model(tensor)
            except torch.cuda.OutOfMemoryError:
                if not self.allow_cpu_fallback:
                    raise
                self.model.cpu()
                self.device = "cpu"
                tensor = None
                torch.cuda.empty_cache()
                logits = self.model(
                    torch.from_numpy(patch.transpose(2, 0, 1).copy()).unsqueeze(0).float()
                )
            probabilities = torch.softmax(logits, dim=1).cpu().numpy().reshape(-1)
        if probabilities.shape != (3,) or not np.isfinite(probabilities).all():
            raise ValueError("PAD runtime produced invalid scores")
        return {
            "status": "UNQUALIFIED",
            "raw_non_bona_fide_score": float(1 - probabilities[1]),
            "model_class_scores": probabilities.tolist(),
            "decision": None,
            "tested_attack_types": [],
            "device": self.device,
            "model_id": self.model_id,
            "model_qualified": False,
        }

    def close(self):
        import torch

        self.model.cpu()
        self.model = None
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
