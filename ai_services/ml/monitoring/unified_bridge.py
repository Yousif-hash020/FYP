"""
NeuroProctor AI — Monitoring Pipeline Bridge.
Connects the high-performance unified AI layer (SCRFD-10G, ArcFace, 2D-106, 6DRepNet,
L2CS-Net, DualBranchPAD, and YOLO11n) into the FYP monitoring pipeline.
"""

from typing import List, Dict, Any, Optional
from pathlib import Path
import numpy as np

from ai.unified_ai_adapter import UnifiedFacialAIAdapter, ProctoringUnifiedTelemetry
from ai.object_detection import ProctoringDetector, ObjectDetectionResult


class YoloPersonDetectorBridge:
    """Wraps YOLO person detector to conform to UnifiedInferenceService protocol."""

    def __init__(self, detector: ProctoringDetector, model_sha256: str):
        self.detector = detector
        self.metadata = {
            "sha256": model_sha256,
            "architecture": "yolo11n_qualified_proctoring",
            "names": {0: "person"},
        }

    def detect(self, rgb: np.ndarray) -> List[Dict[str, Any]]:
        h, w = rgb.shape[:2]
        # ProctoringDetector expects BGR for OpenCV
        bgr = rgb[..., ::-1] if rgb.ndim == 3 else rgb
        res = self.detector.detect(bgr)

        rows = []
        for box, score in zip(res.person_boxes, res.person_scores):
            # Normalize to 0..1 bounding box [xmin, ymin, xmax, ymax]
            x1, y1, x2, y2 = box
            norm_box = [
                float(np.clip(x1 / w, 0.0, 1.0)),
                float(np.clip(y1 / h, 0.0, 1.0)),
                float(np.clip(x2 / w, 0.0, 1.0)),
                float(np.clip(y2 / h, 0.0, 1.0)),
            ]
            rows.append({
                "label": "person",
                "score": float(score),
                "box": norm_box,
                "model_sha256": self.metadata["sha256"],
            })
        return rows


class YoloPhoneDetectorBridge:
    """Wraps YOLO phone detector to conform to UnifiedInferenceService protocol."""

    def __init__(self, detector: ProctoringDetector, model_sha256: str):
        self.detector = detector
        self.metadata = {
            "sha256": model_sha256,
            "architecture": "yolo11n_qualified_proctoring",
            "names": {1: "phone"},
        }

    def detect(self, rgb: np.ndarray) -> List[Dict[str, Any]]:
        h, w = rgb.shape[:2]
        bgr = rgb[..., ::-1] if rgb.ndim == 3 else rgb
        res = self.detector.detect(bgr)

        rows = []
        for box, score in zip(res.phone_boxes, res.phone_scores):
            x1, y1, x2, y2 = box
            norm_box = [
                float(np.clip(x1 / w, 0.0, 1.0)),
                float(np.clip(y1 / h, 0.0, 1.0)),
                float(np.clip(x2 / w, 0.0, 1.0)),
                float(np.clip(y2 / h, 0.0, 1.0)),
            ]
            rows.append({
                "label": "phone",
                "score": float(score),
                "box": norm_box,
                "model_sha256": self.metadata["sha256"],
            })
        return rows


class UnifiedMonitoringBridge:
    """Complete bridge providing single-call proctoring analysis for webcam frames."""

    def __init__(self, adapter: Optional[UnifiedFacialAIAdapter] = None):
        self.adapter = adapter if adapter is not None else UnifiedFacialAIAdapter()

    def process_rgb_frame(
        self,
        rgb_frame: np.ndarray,
        student_id: Optional[str] = None,
        frame_idx: int = 0
    ) -> ProctoringUnifiedTelemetry:
        """Processes RGB video frame (converts to BGR internally for OpenCV models)."""
        bgr = rgb_frame[..., ::-1] if (rgb_frame is not None and rgb_frame.ndim == 3) else rgb_frame
        return self.adapter.process_frame(bgr, student_id=student_id, frame_idx=frame_idx)
