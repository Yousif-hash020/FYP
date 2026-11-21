"""
NeuroProctor AI — Dense 2D 106-Point Facial Landmark Extractor.
Backend: ONNX Runtime.
Architecture: InsightFace 2D-106 Landmark Detection.
Features:
- Dense 106 fiducial points across contours, brows, eyes, nose, and mouth
- Eye contour isolation and medial/lateral canthi extraction
- Eye Aspect Ratio (EAR) blink calculation
- Sub-5ms inference on 192x192 face crops
"""

from dataclasses import dataclass
from typing import Tuple, List, Optional
from pathlib import Path
import cv2
import numpy as np
import onnxruntime as ort
from insightface.model_zoo.landmark import Landmark
from insightface.app.common import Face
from .model_paths import get_model_path


@dataclass
class LandmarkResult:
    points: np.ndarray             # (106, 2) float32 coordinates on original frame
    left_eye_points: np.ndarray    # (10, 2) left eye contour points
    right_eye_points: np.ndarray   # (10, 2) right eye contour points
    left_canthi: Tuple[Tuple[float, float], Tuple[float, float]]   # (medial, lateral)
    right_canthi: Tuple[Tuple[float, float], Tuple[float, float]]  # (medial, lateral)
    left_iris: Tuple[float, float]
    right_iris: Tuple[float, float]
    left_ear: float
    right_ear: float
    is_blink: bool
    confidence: float = 1.0


def _calculate_ear(eye_pts: np.ndarray) -> float:
    """Computes Eye Aspect Ratio (EAR) across 10-point contour."""
    if len(eye_pts) < 8:
        return 0.30
    p1 = eye_pts[0]
    p5 = eye_pts[4]
    d_horiz = np.linalg.norm(p1 - p5) + 1e-6

    p2, p8 = eye_pts[1], eye_pts[7]
    p3, p7 = eye_pts[2], eye_pts[6]
    p4, p6 = eye_pts[3], eye_pts[5]

    d_v1 = np.linalg.norm(p2 - p8)
    d_v2 = np.linalg.norm(p3 - p7)
    d_v3 = np.linalg.norm(p4 - p6)

    return float((d_v1 + d_v2 + d_v3) / (3.0 * d_horiz))


class LandmarkExtractor:
    """InsightFace 2D 106 Landmark Extractor."""

    def __init__(
        self,
        weights_path: Optional[str] = None,
        input_size: int = 192,
        ear_blink_threshold: float = 0.18,
        device: str = "cuda",
    ):
        if weights_path is None:
            weights_path = str(get_model_path("facial_landmarks/2d106det.onnx"))

        self.weights_path = str(weights_path)
        self.input_size = input_size
        self.ear_blink_threshold = ear_blink_threshold
        self.device = device
        providers = ["CPUExecutionProvider"] if device == "cpu" else ["CUDAExecutionProvider", "CPUExecutionProvider"]
        session = ort.InferenceSession(self.weights_path, providers=providers)
        self.lm_model = Landmark(model_file=self.weights_path, session=session)
        sess = getattr(self.lm_model, "session", None)
        self.actual_provider = "CUDA" if (sess and "CUDAExecutionProvider" in sess.get_providers() and device != "cpu") else "CPU"

    def extract(
        self,
        frame: np.ndarray,
        bbox: Tuple[float, float, float, float]
    ) -> LandmarkResult:
        """Extracts 106 landmarks from the face region."""
        if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
            dummy_pts = np.zeros((106, 2), dtype=np.float32)
            dummy_eye = np.zeros((10, 2), dtype=np.float32)
            return LandmarkResult(
                points=dummy_pts,
                left_eye_points=dummy_eye,
                right_eye_points=dummy_eye,
                left_canthi=((0.0, 0.0), (0.0, 0.0)),
                right_canthi=((0.0, 0.0), (0.0, 0.0)),
                left_iris=(0.0, 0.0),
                right_iris=(0.0, 0.0),
                left_ear=0.0,
                right_ear=0.0,
                is_blink=False,
                confidence=0.0
            )

        face_obj = Face(bbox=np.array(bbox, dtype=np.float32))
        pts = self.lm_model.get(frame, face_obj)

        if pts is None or len(pts) != 106:
            dummy_pts = np.zeros((106, 2), dtype=np.float32)
            dummy_eye = np.zeros((10, 2), dtype=np.float32)
            return LandmarkResult(
                points=dummy_pts,
                left_eye_points=dummy_eye,
                right_eye_points=dummy_eye,
                left_canthi=((0.0, 0.0), (0.0, 0.0)),
                right_canthi=((0.0, 0.0), (0.0, 0.0)),
                left_iris=(0.0, 0.0),
                right_iris=(0.0, 0.0),
                left_ear=0.0,
                right_ear=0.0,
                is_blink=False,
                confidence=0.0
            )

        pts = np.asarray(pts, dtype=np.float32)

        # Standard 2D-106 eye indices
        left_eye_indices = [35, 36, 37, 38, 39, 40, 41, 42]
        right_eye_indices = [89, 90, 91, 92, 93, 94, 95, 96]

        left_eye = pts[left_eye_indices]
        right_eye = pts[right_eye_indices]

        # Canthi: medial (inner) and lateral (outer)
        left_canthi = (tuple(pts[39]), tuple(pts[35]))
        right_canthi = (tuple(pts[89]), tuple(pts[93]))

        # Pupil centroids
        left_iris = tuple(np.mean(left_eye, axis=0))
        right_iris = tuple(np.mean(right_eye, axis=0))

        # Blink calculation
        l_ear = _calculate_ear(left_eye)
        r_ear = _calculate_ear(right_eye)
        is_blink = (l_ear < self.ear_blink_threshold) and (r_ear < self.ear_blink_threshold)

        return LandmarkResult(
            points=pts,
            left_eye_points=left_eye,
            right_eye_points=right_eye,
            left_canthi=(left_canthi[0], left_canthi[1]),
            right_canthi=(right_canthi[0], right_canthi[1]),
            left_iris=(float(left_iris[0]), float(left_iris[1])),
            right_iris=(float(right_iris[0]), float(right_iris[1])),
            left_ear=round(l_ear, 3),
            right_ear=round(r_ear, 3),
            is_blink=is_blink,
            confidence=1.0
        )
