"""Pinned upstream checkpoint loading without unrestricted pickle execution.

No upstream Python is imported. Only this reviewed checkpoint and explicitly
named classes from the installed PyTorch/Ultralytics distributions are allowed.
This is an experimental local adapter, not an application acceptance decision.
"""

import hashlib
import importlib
import math
from pathlib import Path

import numpy as np
import torch

PHONE_SHA256 = "c9edee36f87fb8d450c1608f9e2bd88a7c3f16e5351c1cbdc7079de5ff470d2a"
REVIEWED_GLOBALS = frozenset(
    {
        "ultralytics.nn.tasks.DetectionModel",
        "ultralytics.nn.modules.block.A2C2f",
        "ultralytics.nn.modules.block.AAttn",
        "ultralytics.nn.modules.block.DFL",
        "ultralytics.nn.modules.block.C3k2",
        "ultralytics.nn.modules.block.C3k",
        "ultralytics.nn.modules.block.Bottleneck",
        "ultralytics.nn.modules.block.ABlock",
        "ultralytics.nn.modules.conv.Concat",
        "ultralytics.nn.modules.conv.DWConv",
        "ultralytics.nn.modules.conv.Conv",
        "ultralytics.nn.modules.head.Detect",
        "torch.nn.modules.upsampling.Upsample",
        "torch.nn.modules.container.ModuleList",
        "torch.nn.modules.container.Sequential",
        "torch.nn.modules.linear.Identity",
        "torch.nn.modules.activation.SiLU",
        "torch.nn.modules.batchnorm.BatchNorm2d",
        "torch.nn.modules.conv.Conv2d",
    }
)


def load_phone_checkpoint(path: Path):
    if not path.is_file() or path.stat().st_size != 18930963:
        raise ValueError("Unrecognized phone checkpoint size")
    if hashlib.sha256(path.read_bytes()).hexdigest() != PHONE_SHA256:
        raise ValueError("Phone checkpoint digest differs from preserved upstream")
    globals_found = set(torch.serialization.get_unsafe_globals_in_checkpoint(path))
    if not globals_found <= REVIEWED_GLOBALS:
        raise ValueError("Checkpoint requests unreviewed serialization globals")
    classes = []
    for name in sorted(globals_found):
        module, member = name.rsplit(".", 1)
        classes.append(getattr(importlib.import_module(module), member))
    with torch.serialization.safe_globals(classes):
        checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    model = checkpoint.get("ema")
    if model is None:
        model = checkpoint.get("model")
    if not isinstance(model, torch.nn.Module) or model.names != {0: "phone"}:
        raise ValueError("Unexpected model type or class mapping")
    if any(not torch.isfinite(p).all() for p in model.parameters()):
        raise ValueError("Nonfinite model parameters")
    # Old checkpoints store training args not understood by newer predictors.
    # Keep only the task parameters here; original checkpoint remains untouched.
    model.args = {"task": "detect", "imgsz": 640, "single_cls": False}
    return model.float().eval(), {
        "sha256": PHONE_SHA256,
        "names": model.names,
        "architecture": model.yaml.get("yaml_file"),
        "checkpoint_ultralytics_version": checkpoint.get("version"),
        "checkpoint_epoch": checkpoint.get("epoch"),
        "weights_only": True,
    }


class SaniaPhoneDetector:
    """One cached predictor, explicit RGB input and normalized xyxy output."""

    def __init__(self, checkpoint: Path, *, device: str, size: int = 640, confidence: float = 0.25):
        if device not in {"cpu", "cuda:0"} or size not in {320, 640}:
            raise ValueError("Unsupported local inference configuration")
        if not math.isfinite(confidence) or not 0 < confidence < 1:
            raise ValueError("Invalid confidence threshold")
        from ultralytics.models.yolo.detect.predict import DetectionPredictor

        model, self.metadata = load_phone_checkpoint(checkpoint)
        self.invalid_box_count = 0
        self.predictor = DetectionPredictor(
            overrides={
                "device": device,
                "imgsz": size,
                "conf": confidence,
                "iou": 0.7,
                "max_det": 32,
                "save": False,
                "show": False,
                "verbose": False,
                "half": False,
                "task": "detect",
            }
        )
        self.predictor.setup_model(model=model, verbose=False)

    def detect(self, rgb: np.ndarray) -> list[dict]:
        if (
            not isinstance(rgb, np.ndarray)
            or rgb.dtype != np.uint8
            or rgb.ndim != 3
            or rgb.shape[2] != 3
            or not 16 <= rgb.shape[0] <= 2160
            or not 16 <= rgb.shape[1] <= 3840
        ):
            raise ValueError("Expected a bounded uint8 RGB video frame")
        height, width = rgb.shape[:2]
        results = self.predictor(source=np.ascontiguousarray(rgb[:, :, ::-1]))
        detections = []
        for result in results:
            for box, score, cls in zip(
                result.boxes.xyxy.cpu().tolist(),
                result.boxes.conf.cpu().tolist(),
                result.boxes.cls.cpu().tolist(),
                strict=True,
            ):
                if int(cls) != 0 or not math.isfinite(score) or not 0 <= score <= 1:
                    raise ValueError("Unexpected model output")
                normalized = [
                    min(1.0, max(0.0, float(v) / scale))
                    for v, scale in zip(box, (width, height, width, height), strict=True)
                ]
                if not all(math.isfinite(float(v)) for v in box):
                    raise ValueError("Nonfinite predicted box")
                if normalized[0] >= normalized[2] or normalized[1] >= normalized[3]:
                    # Very low-score candidates may collapse at the image edge.
                    # Retain a rejection count rather than inventing valid geometry.
                    self.invalid_box_count += 1
                    continue
                detections.append(
                    {
                        "label": "phone",
                        "box": normalized,
                        "score": float(score),
                        "model_sha256": PHONE_SHA256,
                    }
                )
        return detections
