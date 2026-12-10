"""Existing official COCO person detector, loaded once with weights-only=True."""

import hashlib
from pathlib import Path

import numpy as np
import torch
from torchvision.models.detection import ssdlite320_mobilenet_v3_large

PERSON_SHA256 = "a79551df90c79834bcd3bb3845ef9d966b5449a3a9b2833ae8404778ca5d65d2"


class CocoPersonDetector:
    def __init__(self, checkpoint: Path, *, device: str, confidence: float = 0.5):
        if device not in {"cpu", "cuda:0"} or not 0 < confidence < 1:
            raise ValueError("Unsupported detector configuration")
        if hashlib.sha256(checkpoint.read_bytes()).hexdigest() != PERSON_SHA256:
            raise ValueError("Official person checkpoint digest mismatch")
        self.device, self.confidence = device, confidence
        self.model = ssdlite320_mobilenet_v3_large(weights=None, weights_backbone=None)
        self.model.load_state_dict(torch.load(checkpoint, map_location="cpu", weights_only=True))
        self.model.eval().to(device)
        self.metadata = {
            "sha256": PERSON_SHA256,
            "names": {1: "person"},
            "architecture": "ssdlite320_mobilenet_v3_large_coco",
            "weights_only": True,
            "input_size": 320,
        }

    def detect(self, rgb: np.ndarray) -> list[dict]:
        if (
            not isinstance(rgb, np.ndarray)
            or rgb.dtype != np.uint8
            or rgb.ndim != 3
            or rgb.shape[2] != 3
            or not 16 <= rgb.shape[0] <= 2160
            or not 16 <= rgb.shape[1] <= 3840
        ):
            raise ValueError("Expected bounded uint8 RGB video frame")
        height, width = rgb.shape[:2]
        tensor = torch.from_numpy(np.ascontiguousarray(rgb)).permute(2, 0, 1)
        tensor = tensor.to(self.device, dtype=torch.float32) / 255
        with torch.inference_mode():
            output = self.model([tensor])[0]
        rows = []
        for box, score, label in zip(
            output["boxes"].cpu().tolist(),
            output["scores"].cpu().tolist(),
            output["labels"].cpu().tolist(),
            strict=True,
        ):
            if label == 1 and score >= self.confidence:
                rows.append(
                    {
                        "label": "person",
                        "score": score,
                        "box": [
                            v / scale
                            for v, scale in zip(box, (width, height, width, height), strict=True)
                        ],
                        "model_sha256": PERSON_SHA256,
                    }
                )
        return rows[:16]
