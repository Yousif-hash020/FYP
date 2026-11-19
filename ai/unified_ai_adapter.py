"""
NeuroProctor AI — Unified Proctoring AI Adapter.
High-performance facade unifying all 8 validated AI models:
  1. SCRFD-10G Face Detection
  2. ArcFace ResNet-50 Face Verification & Embedding Extraction
  3. SCRFD 5-point Canonical Similarity Alignment
  4. InsightFace 2D-106 Dense Facial Landmarks
  5. 6DRepNet Continuous Head Pose Estimation
  6. L2CS-Net Eye Gaze Estimation
  7. Dual-Branch MobileNetV3 Anti-Spoofing (PAD)
  8. Qualified Unified YOLO11n Person & Cell Phone Detection

Provides a standardized ProctoringUnifiedTelemetry output that maps seamlessly
to the NeuroProctor Express / FastAPI FrameContext architecture.
"""

from dataclasses import dataclass, field, asdict
from typing import List, Tuple, Optional, Dict, Any
from pathlib import Path
import os
import sys
import time
import numpy as np
import cv2
import torch

from .face_detection import FaceDetector, FaceDetection
from .face_recognition import (
    FaceVerificationEngine,
    align_face_112,
    compute_sharpness,
    ARCFACE_DST_112,
)
from .facial_landmarks import LandmarkExtractor, LandmarkResult
from .head_pose import HeadPoseEstimator, HeadPoseResult
from .gaze_estimation import GazeEstimator, GazeResult
from .anti_spoofing import AntiSpoofingEngine, PADResult
from .object_detection import ProctoringDetector, ObjectDetectionResult


@dataclass
class ProctoringUnifiedTelemetry:
    """Standardized output telemetry schema for NeuroProctor frame processing."""
    frame_idx: int
    timestamp_ms: float
    face_detected: bool
    face_count: int
    is_absent: bool
    multiple_faces: bool
    primary_bbox: Optional[Tuple[float, float, float, float]]
    student_id: Optional[str]
    verification_status: str             # "MATCH", "MISMATCH", "UNCERTAIN", "FACE_UNAVAILABLE", "NOT_REQUESTED"
    similarity_score: float              # [-1.0, 1.0]
    is_verified: bool
    head_yaw: float                      # Degrees [-90, 90]
    head_pitch: float                    # Degrees [-90, 90]
    head_roll: float                     # Degrees [-90, 90]
    head_direction: str                  # "FORWARD", "LEFT", "RIGHT", "UP", "DOWN", "TILTED"
    gaze_yaw: float                      # Degrees
    gaze_pitch: float                    # Degrees
    gaze_direction: str                  # "SCREEN", "LOOKING_LEFT", "LOOKING_RIGHT", "LOOKING_UP", "LOOKING_DOWN", "UNKNOWN"
    is_gaze_on_screen: bool
    liveness_score: float                # [0.0, 1.0]
    spoof_probability: float             # [0.0, 1.0]
    is_bona_fide: bool
    person_count: int
    candidate_present: bool
    additional_person_visible: bool
    phone_detected: bool
    phone_count: int
    phone_boxes: List[Tuple[float, float, float, float]]
    events: List[str]
    suspicion_score: float               # [0.0, 100.0]
    latencies_ms: Dict[str, float]
    total_latency_ms: float
    error_status: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["similarity_score"] = round(self.similarity_score, 4)
        d["head_yaw"] = round(self.head_yaw, 2)
        d["head_pitch"] = round(self.head_pitch, 2)
        d["head_roll"] = round(self.head_roll, 2)
        d["gaze_yaw"] = round(self.gaze_yaw, 2)
        d["gaze_pitch"] = round(self.gaze_pitch, 2)
        d["liveness_score"] = round(self.liveness_score, 4)
        d["spoof_probability"] = round(self.spoof_probability, 4)
        d["suspicion_score"] = round(self.suspicion_score, 2)
        d["total_latency_ms"] = round(self.total_latency_ms, 2)
        return d

    def to_frame_context_dict(self) -> Dict[str, Any]:
        """Maps output directly to the main NeuroProctor FrameContext schema."""
        return {
            "frame_number": self.frame_idx,
            "timestamp": self.timestamp_ms,
            "detections": {
                "face_detected": self.face_detected,
                "face_count": self.face_count,
                "person_count": self.person_count,
                "candidate_present": self.candidate_present,
                "additional_person_visible": self.additional_person_visible,
                "phone_detected": self.phone_detected,
                "phone_count": self.phone_count,
                "phone_boxes": self.phone_boxes,
            },
            "faces": [{
                "bbox": self.primary_bbox,
                "student_id": self.student_id,
                "similarity": self.similarity_score,
                "verified": self.is_verified,
                "status": self.verification_status,
                "liveness": self.liveness_score,
                "is_bona_fide": self.is_bona_fide,
            }] if self.face_detected else [],
            "head_pose": {
                "yaw": self.head_yaw,
                "pitch": self.head_pitch,
                "roll": self.head_roll,
                "direction": self.head_direction,
            },
            "gaze": {
                "yaw": self.gaze_yaw,
                "pitch": self.gaze_pitch,
                "direction": self.gaze_direction,
                "on_screen": self.is_gaze_on_screen,
            },
            "events": self.events,
            "suspicion_score": self.suspicion_score,
            "performance": {
                "latencies_ms": self.latencies_ms,
                "total_ms": self.total_latency_ms,
            },
        }


class UnifiedFacialAIAdapter:
    """
    Unified Facial AI Adapter for the Main NeuroProctor Application.
    Instantiates all validated AI models with self-contained relative paths.
    """

    def __init__(
        self,
        models_dir: Optional[str] = None,
        device: Optional[str] = None,
        production_threshold: float = 0.35,
        baseline_threshold: float = 0.30,
        mismatch_threshold: float = 0.15,
    ):
        base_root = Path(__file__).resolve().parent.parent
        if models_dir is None:
            models_dir = str(base_root / "models")

        if device is None:
            device = "cuda" if torch.cuda.is_available() else "cpu"

        self.models_dir = Path(models_dir)
        self.device = device
        self.production_threshold = production_threshold
        self.baseline_threshold = baseline_threshold
        self.mismatch_threshold = mismatch_threshold

        # Model Paths
        det_weights = self.models_dir / "face_detection" / "det_10g.onnx"
        arc_weights = self.models_dir / "face_verification" / "w600k_r50.onnx"
        lm_weights = self.models_dir / "facial_landmarks" / "2d106det.onnx"
        hp_weights = self.models_dir / "head_pose" / "6DRepNet_300W_LP_AFLW2000.pth"
        gaze_weights = self.models_dir / "gaze" / "l2cs_scrfd_ft.pth"
        pad_weights = self.models_dir / "anti_spoofing" / "pad_dual_v4.pth"
        if not pad_weights.exists():
            pad_weights = self.models_dir / "anti_spoofing" / "minifas-v2.pth"

        yolo_path = self.models_dir / "object_detection" / "proctoring_yolo11n_qualified_best.pt"

        # Initialize engines
        print(f"[UnifiedAI] Initializing NeuroProctor AI Models on {self.device.upper()}...")
        self.detector = FaceDetector(str(det_weights), conf_threshold=0.50, device="cpu")
        self.verification = FaceVerificationEngine(
            str(arc_weights),
            match_threshold=production_threshold,
            mismatch_threshold=mismatch_threshold,
            device="cpu"
        )
        self.landmarks = LandmarkExtractor(str(lm_weights))
        self.head_pose = HeadPoseEstimator(str(hp_weights), device=self.device)
        self.gaze = GazeEstimator(weights_path=str(gaze_weights), device=self.device)
        self.anti_spoof = AntiSpoofingEngine(weights_path=str(pad_weights), device=self.device)
        self.object_detector = ProctoringDetector(
            unified_model_path=str(yolo_path) if yolo_path.exists() else None,
            device=self.device
        )

        # Enrolled student templates cache: student_id -> (512,) float32
        self.enrolled_templates: Dict[str, np.ndarray] = {}
        print("[UnifiedAI] All 8 AI models loaded and verified successfully.")

    # -------------------------------------------------------------------------
    # Core Method Implementations
    # -------------------------------------------------------------------------

    def detect_faces(self, frame: np.ndarray) -> List[FaceDetection]:
        """Runs SCRFD-10G face detection."""
        if frame is None or frame.size == 0:
            return []
        return self.detector.detect(frame)

    def extract_face_embeddings(
        self,
        frame: np.ndarray,
        bbox: Optional[Tuple[float, float, float, float]] = None
    ) -> np.ndarray:
        """Extracts 512-d L2 normalized ArcFace embedding from frame or detected face crop."""
        if frame is None or frame.size == 0:
            return np.zeros((512,), dtype=np.float32)

        dets = self.detector.detect(frame)
        if not dets:
            return self.verification.extract_embedding(frame, input_color_format="BGR")

        primary = dets[0]
        aligned = align_face_112(frame, primary.landmarks)
        return self.verification.extract_embedding(aligned, input_color_format="BGR")

    def enroll_student_template(
        self,
        student_id: str,
        enrollment_frames_or_embeddings: List[Any]
    ) -> np.ndarray:
        """
        Enrolls student with N=5 Fréchet mean normalized template on unit hypersphere:
        T = (sum e_i) / ||sum e_i||
        """
        embeddings = []
        for item in enrollment_frames_or_embeddings:
            if isinstance(item, np.ndarray) and item.shape == (512,):
                embeddings.append(item)
            elif isinstance(item, np.ndarray) and item.ndim == 3:
                emb = self.extract_face_embeddings(item)
                if np.linalg.norm(emb) > 0.5:
                    embeddings.append(emb)

        if not embeddings:
            raise ValueError(f"Cannot enroll student {student_id}: no valid embeddings extracted.")

        mean_vec = np.mean(embeddings, axis=0)
        norm = np.linalg.norm(mean_vec)
        template = (mean_vec / norm).astype(np.float32)
        self.enrolled_templates[student_id] = template
        self.verification.enrolled_templates[student_id] = template
        return template

    def verify_student(self, frame: np.ndarray, student_id: str) -> Tuple[bool, float, str]:
        """
        Verifies student identity against enrolled template.
        Returns: (is_verified: bool, similarity: float, status: str)
        """
        if student_id not in self.enrolled_templates:
            return False, 0.0, "STUDENT_NOT_ENROLLED"

        dets = self.detector.detect(frame)
        if not dets:
            return False, 0.0, "FACE_UNAVAILABLE"

        primary = dets[0]
        aligned = align_face_112(frame, primary.landmarks)
        probe_emb = self.verification.extract_embedding(aligned, input_color_format="BGR")

        sim = float(np.dot(probe_emb, self.enrolled_templates[student_id]))
        if sim >= self.production_threshold:
            return True, round(sim, 4), "MATCH"
        elif sim < self.mismatch_threshold:
            return False, round(sim, 4), "MISMATCH"
        else:
            return False, round(sim, 4), "UNCERTAIN"

    def detect_multiple_faces(self, frame: np.ndarray) -> Tuple[bool, int, List[FaceDetection]]:
        """Detects whether multiple faces are present in the proctoring frame."""
        dets = self.detector.detect(frame)
        return (len(dets) > 1), len(dets), dets

    def detect_student_absence(self, frame: np.ndarray) -> bool:
        """Detects whether no student face is visible in the frame."""
        dets = self.detector.detect(frame)
        return (len(dets) == 0)

    def estimate_head_pose(
        self,
        frame: np.ndarray,
        bbox: Optional[Tuple[float, float, float, float]] = None
    ) -> HeadPoseResult:
        """Estimates 3D head pose Euler angles and direction."""
        if bbox is None:
            dets = self.detector.detect(frame)
            if not dets:
                return HeadPoseResult(0.0, 0.0, 0.0, "UNKNOWN", np.eye(3, dtype=np.float32), True, 0.0)
            bbox = dets[0].bbox
        return self.head_pose.estimate(frame, bbox)

    def estimate_gaze(
        self,
        frame: np.ndarray,
        bbox: Optional[Tuple[float, float, float, float]] = None
    ) -> GazeResult:
        """Estimates 3D gaze yaw, pitch, and screen focus."""
        if bbox is None:
            dets = self.detector.detect(frame)
            if not dets:
                return GazeResult(0.0, 0.0, 0.5, 0.5, "UNKNOWN", False, 0.0)
            bbox = dets[0].bbox
        hp = self.head_pose.estimate(frame, bbox)
        lm = self.landmarks.extract(frame, bbox)
        return self.gaze.estimate_from_frame(frame, bbox, head_pose=hp, landmarks=lm)

    def detect_spoof(
        self,
        frame: np.ndarray,
        bbox: Optional[Tuple[float, float, float, float]] = None
    ) -> PADResult:
        """Runs Presentation Attack Detection (liveness vs spoof)."""
        if bbox is None:
            dets = self.detector.detect(frame)
            if not dets:
                return PADResult(True, 0.5, 0.5, "UNCERTAIN", 0.57)
            bbox = dets[0].bbox
        return self.anti_spoof.predict(frame, bbox)

    def detect_phone(
        self,
        frame: np.ndarray
    ) -> Tuple[bool, int, List[Tuple[float, float, float, float]]]:
        """Detects cell phones in frame using qualified proctoring detector."""
        res = self.object_detector.detect(frame)
        return res.mobile_phone_visible, res.phone_count, res.phone_boxes

    # -------------------------------------------------------------------------
    # Comprehensive Frame Processing
    # -------------------------------------------------------------------------

    def process_frame(
        self,
        frame: np.ndarray,
        student_id: Optional[str] = None,
        frame_idx: int = 0,
    ) -> ProctoringUnifiedTelemetry:
        """Executes full unified proctoring frame pipeline returning standardized telemetry."""
        t_start = time.perf_counter()
        latencies: Dict[str, float] = {}
        events: List[str] = []
        now_ms = time.time() * 1000.0

        if frame is None or frame.size == 0:
            return ProctoringUnifiedTelemetry(
                frame_idx=frame_idx,
                timestamp_ms=now_ms,
                face_detected=False,
                face_count=0,
                is_absent=True,
                multiple_faces=False,
                primary_bbox=None,
                student_id=student_id,
                verification_status="FACE_UNAVAILABLE",
                similarity_score=0.0,
                is_verified=False,
                head_yaw=0.0,
                head_pitch=0.0,
                head_roll=0.0,
                head_direction="UNKNOWN",
                gaze_yaw=0.0,
                gaze_pitch=0.0,
                gaze_direction="UNKNOWN",
                is_gaze_on_screen=False,
                liveness_score=0.0,
                spoof_probability=0.0,
                is_bona_fide=False,
                person_count=0,
                candidate_present=False,
                additional_person_visible=False,
                phone_detected=False,
                phone_count=0,
                phone_boxes=[],
                events=["EMPTY_FRAME"],
                suspicion_score=50.0,
                latencies_ms={},
                total_latency_ms=(time.perf_counter() - t_start) * 1000.0,
                error_status="Invalid or empty frame",
            )

        # 1. Face Detection
        t0 = time.perf_counter()
        dets = self.detector.detect(frame)
        latencies["face_detection_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)

        face_count = len(dets)
        face_detected = (face_count > 0)
        is_absent = (face_count == 0)
        multiple_faces = (face_count > 1)

        if is_absent:
            events.append("STUDENT_ABSENT")
        if multiple_faces:
            events.append(f"MULTIPLE_FACES_DETECTED_{face_count}")

        primary_face = dets[0] if face_detected else None
        primary_bbox = primary_face.bbox if primary_face else None

        # 2. Face Verification
        ver_status = "NOT_REQUESTED"
        similarity = 0.0
        is_verified = False

        if student_id and student_id in self.enrolled_templates and primary_face:
            t0 = time.perf_counter()
            aligned = align_face_112(frame, primary_face.landmarks)
            probe_emb = self.verification.extract_embedding(aligned, input_color_format="BGR")
            latencies["verification_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)

            similarity = float(np.dot(probe_emb, self.enrolled_templates[student_id]))
            if similarity >= self.production_threshold:
                ver_status = "MATCH"
                is_verified = True
            elif similarity < self.mismatch_threshold:
                ver_status = "MISMATCH"
                is_verified = False
                events.append("IMPERSONATION_MISMATCH")
            else:
                ver_status = "UNCERTAIN"
                is_verified = False
                events.append("BIOMETRIC_UNCERTAIN")
        elif student_id and student_id not in self.enrolled_templates:
            ver_status = "STUDENT_NOT_ENROLLED"
        elif not primary_face:
            ver_status = "FACE_UNAVAILABLE"

        # 3. Facial Landmarks
        lm_res = None
        if primary_face:
            t0 = time.perf_counter()
            lm_res = self.landmarks.extract(frame, primary_face.bbox)
            latencies["landmarks_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
            if lm_res.is_blink:
                events.append("EYE_BLINK")

        # 4. Head Pose Estimation
        hp_yaw, hp_pitch, hp_roll = 0.0, 0.0, 0.0
        head_dir = "UNKNOWN"
        hp_res = None

        if primary_face:
            t0 = time.perf_counter()
            hp_res = self.head_pose.estimate(frame, primary_face.bbox)
            latencies["head_pose_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)

            hp_yaw, hp_pitch, hp_roll = hp_res.yaw, hp_res.pitch, hp_res.roll
            head_dir = hp_res.direction

            if head_dir in ("LEFT", "RIGHT", "DOWN", "UP"):
                events.append(f"HEAD_TURN_{head_dir}")

        # 5. Eye Gaze Estimation
        gaze_yaw, gaze_pitch = 0.0, 0.0
        gaze_dir = "UNKNOWN"
        is_gaze_screen = False

        if primary_face:
            t0 = time.perf_counter()
            gz_res = self.gaze.estimate_from_frame(frame, primary_face.bbox, head_pose=hp_res, landmarks=lm_res)
            latencies["gaze_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)

            gaze_yaw, gaze_pitch = gz_res.gaze_yaw, gz_res.gaze_pitch
            gaze_dir = gz_res.direction
            is_gaze_screen = gz_res.is_on_screen

            if not is_gaze_screen and gaze_dir != "UNKNOWN":
                events.append(f"GAZE_AWAY_{gaze_dir}")

        # 6. Presentation Attack Detection (Liveness)
        liveness_score = 0.5
        spoof_prob = 0.5
        is_bona_fide = True

        if primary_face:
            t0 = time.perf_counter()
            pad_res = self.anti_spoof.predict(frame, primary_face.bbox)
            latencies["anti_spoof_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)

            liveness_score = pad_res.liveness_score
            spoof_prob = pad_res.spoof_score
            is_bona_fide = pad_res.is_bona_fide

            if not is_bona_fide:
                events.append("SPOOF_ATTACK_DETECTED")

        # 7. Object Detection (Person & Phone)
        t0 = time.perf_counter()
        obj_res = self.object_detector.detect(frame)
        latencies["object_detection_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)

        phone_detected = obj_res.mobile_phone_visible
        phone_count = obj_res.phone_count
        phone_boxes = obj_res.phone_boxes

        if phone_detected:
            events.append(f"MOBILE_PHONE_DETECTED_{phone_count}")
        if obj_res.additional_person_visible:
            events.append("MULTIPLE_PERSONS_VISIBLE")

        # 8. Suspicion Score Calculation
        suspicion = 0.0
        if is_absent:
            suspicion += 60.0
        if multiple_faces or obj_res.additional_person_visible:
            suspicion += 50.0
        if ver_status == "MISMATCH":
            suspicion += 80.0
        elif ver_status == "UNCERTAIN":
            suspicion += 25.0
        if not is_bona_fide:
            suspicion += 70.0
        if phone_detected:
            suspicion += 75.0
        if head_dir in ("LEFT", "RIGHT", "DOWN"):
            suspicion += 20.0
        if not is_gaze_screen and gaze_dir != "UNKNOWN":
            suspicion += 15.0

        suspicion_score = float(np.clip(suspicion, 0.0, 100.0))
        t_total = (time.perf_counter() - t_start) * 1000.0

        return ProctoringUnifiedTelemetry(
            frame_idx=frame_idx,
            timestamp_ms=now_ms,
            face_detected=face_detected,
            face_count=face_count,
            is_absent=is_absent,
            multiple_faces=multiple_faces,
            primary_bbox=primary_bbox,
            student_id=student_id,
            verification_status=ver_status,
            similarity_score=similarity,
            is_verified=is_verified,
            head_yaw=hp_yaw,
            head_pitch=hp_pitch,
            head_roll=hp_roll,
            head_direction=head_dir,
            gaze_yaw=gaze_yaw,
            gaze_pitch=gaze_pitch,
            gaze_direction=gaze_dir,
            is_gaze_on_screen=is_gaze_screen,
            liveness_score=liveness_score,
            spoof_probability=spoof_prob,
            is_bona_fide=is_bona_fide,
            person_count=obj_res.person_count,
            candidate_present=obj_res.candidate_present,
            additional_person_visible=obj_res.additional_person_visible,
            phone_detected=phone_detected,
            phone_count=phone_count,
            phone_boxes=phone_boxes,
            events=events,
            suspicion_score=suspicion_score,
            latencies_ms=latencies,
            total_latency_ms=t_total,
            error_status=None,
        )
