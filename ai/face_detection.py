"""
NeuroProctor AI — SCRFD-10G High-Performance Face Detector.
Architecture: Sample and Computation Redistribution (Guo et al., ICLR 2022).
Backend: ONNX Runtime.
Features:
- Sub-20ms multi-scale face localization
- 5-point canonical facial landmarks for affine face alignment
- Heuristic examinee priority ranking to prioritize candidate face over bystanders
"""

from dataclasses import dataclass
from typing import List, Tuple, Optional, Dict, Any
import time
from pathlib import Path
import numpy as np
import cv2
import onnxruntime as ort
from .model_paths import get_model_path


@dataclass
class FaceDetection:
    bbox: Tuple[float, float, float, float]  # (x1, y1, x2, y2)
    score: float                             # Confidence score [0, 1]
    landmarks: np.ndarray                    # (5, 2) float32 coordinates: left eye, right eye, nose, left mouth, right mouth
    area: float                              # Bounding box area (px^2)
    center_dist: float                       # Normalized distance to image center [0, 1]
    is_primary: bool = False                 # Flag identifying primary examinee face

    @property
    def width(self) -> float:
        return max(0.0, self.bbox[2] - self.bbox[0])

    @property
    def height(self) -> float:
        return max(0.0, self.bbox[3] - self.bbox[1])

    @property
    def center(self) -> Tuple[float, float]:
        return ((self.bbox[0] + self.bbox[2]) / 2.0, (self.bbox[1] + self.bbox[3]) / 2.0)


class FaceDetector:
    """SCRFD-10G Face Detector using ONNX Runtime."""

    def __init__(
        self,
        weights_path: Optional[str] = None,
        input_size: int = 640,
        conf_threshold: float = 0.40,
        nms_threshold: float = 0.40,
        device: str = "cpu"
    ):
        if weights_path is None:
            weights_path = str(get_model_path("face_detection/det_10g.onnx"))

        self.weights_path = str(weights_path)
        self.input_size = input_size
        self.conf_threshold = conf_threshold
        self.nms_threshold = nms_threshold
        self.device = device
        self.last_timings_ms: Dict[str, float] = {}

        # Precompute anchor centers for strides 8, 16, 32 (2 anchors per cell)
        self.anchors_by_stride: Dict[int, np.ndarray] = {}
        for stride in [8, 16, 32]:
            feat_h = input_size // stride
            feat_w = input_size // stride
            xv, yv = np.meshgrid(np.arange(feat_w), np.arange(feat_h))
            pts = np.stack([xv * stride, yv * stride], axis=-1).reshape(-1, 2).astype(np.float32)
            self.anchors_by_stride[stride] = np.repeat(pts, 2, axis=0)

        # ONNX Runtime Session with Hardware Optimization
        opts = ort.SessionOptions()
        opts.inter_op_num_threads = 4
        opts.intra_op_num_threads = 4
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL

        available = ort.get_available_providers()
        if device == "cuda" and "CUDAExecutionProvider" in available:
            providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
        else:
            providers = ["CPUExecutionProvider"]

        self.sess = ort.InferenceSession(self.weights_path, sess_options=opts, providers=providers)
        self.actual_provider = "CUDA" if "CUDAExecutionProvider" in self.sess.get_providers() else "CPU"
        self.input_name = self.sess.get_inputs()[0].name
        self.output_names = [o.name for o in self.sess.get_outputs()]
        self._canvas = np.zeros((self.input_size, self.input_size, 3), dtype=np.uint8)

    def detect(
        self,
        frame: np.ndarray,
        conf_thresh: Optional[float] = None
    ) -> List[FaceDetection]:
        """Detects visible faces in frame and assigns primary candidate face."""
        if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
            return []

        t0 = time.perf_counter()
        h_orig, w_orig = frame.shape[:2]
        thresh = conf_thresh if conf_thresh is not None else self.conf_threshold

        scale = min(self.input_size / float(h_orig), self.input_size / float(w_orig))
        nw = int(round(w_orig * scale))
        nh = int(round(h_orig * scale))

        resized = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_LINEAR)
        self._canvas.fill(0)
        self._canvas[:nh, :nw] = resized

        blob = cv2.dnn.blobFromImage(
            self._canvas,
            1.0 / 128.0,
            (self.input_size, self.input_size),
            (127.5, 127.5, 127.5),
            swapRB=False,
        )

        t1 = time.perf_counter()
        outputs = self.sess.run(self.output_names, {self.input_name: blob})
        t2 = time.perf_counter()

        strides = [8, 16, 32]
        candidates = []

        for idx, stride in enumerate(strides):
            scores = outputs[idx][:, 0]
            mask = scores > thresh
            if not np.any(mask):
                continue

            pts = self.anchors_by_stride[stride][mask]
            b_off = outputs[idx + 3][mask] * stride
            k_off = outputs[idx + 6][mask] * stride
            sc = scores[mask]

            x1 = pts[:, 0] - b_off[:, 0]
            y1 = pts[:, 1] - b_off[:, 1]
            x2 = pts[:, 0] + b_off[:, 2]
            y2 = pts[:, 1] + b_off[:, 3]

            kps = np.zeros((len(pts), 10), dtype=np.float32)
            for k in range(5):
                kps[:, k * 2] = pts[:, 0] + k_off[:, k * 2]
                kps[:, k * 2 + 1] = pts[:, 1] + k_off[:, k * 2 + 1]

            for b_i in range(len(pts)):
                candidates.append([
                    x1[b_i], y1[b_i], x2[b_i] - x1[b_i], y2[b_i] - y1[b_i],
                    *kps[b_i], sc[b_i]
                ])

        detections = []
        if candidates:
            arr = np.array(candidates, dtype=np.float32)
            keep = cv2.dnn.NMSBoxes(
                arr[:, :4].tolist(),
                arr[:, -1].tolist(),
                thresh,
                self.nms_threshold,
                top_k=500
            )
            for f in arr[np.asarray(keep).reshape(-1)]:
                x, y, w, h = f[:4]
                box = np.array([x, y, x + w, y + h]) / scale
                box[[0, 2]] = np.clip(box[[0, 2]], 0, w_orig)
                box[[1, 3]] = np.clip(box[[1, 3]], 0, h_orig)

                if min(box[2:] - box[:2]) < 4:
                    continue

                lm = (f[4:14].reshape(5, 2) / scale).astype(np.float32)
                area = float((box[2] - box[0]) * (box[3] - box[1]))
                cx = (box[0] + box[2]) / 2.0
                cy = (box[1] + box[3]) / 2.0
                diag = np.sqrt(w_orig ** 2 + h_orig ** 2)
                c_dist = float(np.sqrt((cx - w_orig / 2.0) ** 2 + (cy - h_orig / 2.0) ** 2) / diag)

                detections.append(FaceDetection(
                    bbox=(float(box[0]), float(box[1]), float(box[2]), float(box[3])),
                    score=float(f[-1]),
                    landmarks=lm,
                    area=area,
                    center_dist=c_dist
                ))

        t3 = time.perf_counter()
        self.last_timings_ms = {
            "preprocess": (t1 - t0) * 1000.0,
            "inference": (t2 - t1) * 1000.0,
            "postprocess": (t3 - t2) * 1000.0,
            "total": (t3 - t0) * 1000.0
        }

        return self._rank_primary_face(detections, w_orig, h_orig)

    def _rank_primary_face(
        self,
        dets: List[FaceDetection],
        w_orig: int,
        h_orig: int
    ) -> List[FaceDetection]:
        if not dets:
            return []
        frame_area = float(w_orig * h_orig)

        def priority(d: FaceDetection) -> float:
            area_weight = d.area / frame_area
            center_weight = np.exp(-4.0 * (d.center_dist ** 2))
            return area_weight * center_weight * (d.score ** 0.5)

        sorted_dets = sorted(dets, key=priority, reverse=True)
        sorted_dets[0].is_primary = True
        return sorted_dets
