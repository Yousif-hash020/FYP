"""
NeuroProctor AI — Unified Proctoring AI Adapter.
High-performance facade unifying all 8 validated AI models and examination-aware behavior fusion:
  1. SCRFD-10G Face Detection
  2. ArcFace ResNet-50 Face Verification & Embedding Extraction
  3. SCRFD 5-point Canonical Similarity Alignment
  4. InsightFace 2D-106 Dense Facial Landmarks
  5. 6DRepNet Continuous Head Pose Estimation with Writing Posture Awareness
  6. L2CS-Net Eye Gaze Estimation with Screen & Answer Sheet Discrimination
  7. Dual-Branch MobileNetV3 / MiniFASNet Anti-Spoofing (PAD)
  8. Qualified Unified YOLO11n Person & Cell Phone Detection
  9. Multi-Modal Answer Sheet & Writing Workspace Detection
  10. Multi-Frame Examinee Face Tracker
  11. Examination-Aware Temporal Observation Layer

Provides standardized ProctoringUnifiedTelemetry and ExamObservationTelemetry outputs
that map seamlessly to the NeuroProctor Express / FastAPI FrameContext architecture
and Active AI Alerts Agent contract.
"""

from dataclasses import dataclass, field, asdict
from typing import List, Tuple, Optional, Dict, Any
from pathlib import Path
import os
import sys
import time
import uuid
import numpy as np
import cv2
import torch

from .model_paths import resolve_models_dir, get_model_path
from .face_detection import FaceDetector, FaceDetection
from .face_recognition import (
    FaceVerificationEngine,
    align_face_112,
    compute_sharpness,
    ARCFACE_DST_112,
)
from .face_tracker import MultiFrameFaceTracker, TrackedFace
from .facial_landmarks import LandmarkExtractor, LandmarkResult
from .head_pose import HeadPoseEstimator, HeadPoseResult
from .gaze_estimation import GazeEstimator, GazeResult
from .anti_spoofing import AntiSpoofingEngine, PADResult
from .object_detection import ProctoringDetector, ObjectDetectionResult
from .answer_sheet_detection import (
    CompositeAnswerSheetDetector,
    AnswerSheetDetectionResult,
    DeskZoneConfig,
)
from .telemetry_contract import ExamObservationTelemetry, BENIGN_EXAM_BEHAVIORS
from .temporal_fusion import (
    ExaminationTemporalFusionEngine,
    FrameSignals,
    TemporalAnalysisResult,
)


@dataclass
class CandidateTelemetry:
    """Detailed candidate-wise biometrics, temporal state, and alerts."""
    track_id: int
    candidate_id: Optional[str]
    face_bbox: Tuple[float, float, float, float]
    verification_status: str
    similarity_score: float
    is_verified: bool
    head_yaw: float
    head_pitch: float
    head_roll: float
    head_direction: str
    gaze_yaw: float
    gaze_pitch: float
    gaze_direction: str
    is_gaze_on_screen: bool
    liveness_score: float
    spoof_probability: float
    is_bona_fide: bool
    is_writing_posture: bool
    writing_posture_score: float
    has_answer_sheet: bool
    desk_roi: Tuple[float, float, float, float]
    associated_phone: bool
    behaviour_state: str
    suspicion_score: float
    events: List[str]
    last_analyzed_frame: int
    exam_telemetry_events: List[ExamObservationTelemetry] = field(default_factory=list)
    is_fresh_inference: bool = True
    observation_type: str = "FRESH_INFERENCE"  # "FRESH_INFERENCE", "CACHED_OBSERVATION", "TRACKER_PREDICTED", "MISSING", "EXPIRED"
    observation_timestamp_ms: float = 0.0
    observation_age_seconds: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "track_id": self.track_id,
            "candidate_id": self.candidate_id,
            "face_bbox": [round(c, 1) for c in self.face_bbox],
            "verification_status": self.verification_status,
            "similarity_score": round(self.similarity_score, 4),
            "is_verified": self.is_verified,
            "head_yaw": round(self.head_yaw, 2),
            "head_pitch": round(self.head_pitch, 2),
            "head_roll": round(self.head_roll, 2),
            "head_direction": self.head_direction,
            "gaze_yaw": round(self.gaze_yaw, 2),
            "gaze_pitch": round(self.gaze_pitch, 2),
            "gaze_direction": self.gaze_direction,
            "is_gaze_on_screen": self.is_gaze_on_screen,
            "liveness_score": round(self.liveness_score, 4),
            "spoof_probability": round(self.spoof_probability, 4),
            "is_bona_fide": self.is_bona_fide,
            "is_writing_posture": self.is_writing_posture,
            "writing_posture_score": round(self.writing_posture_score, 3),
            "has_answer_sheet": self.has_answer_sheet,
            "desk_roi": [round(c, 1) for c in self.desk_roi],
            "associated_phone": self.associated_phone,
            "behaviour_state": self.behaviour_state,
            "suspicion_score": round(self.suspicion_score, 2),
            "events": self.events,
            "last_analyzed_frame": self.last_analyzed_frame,
            "exam_telemetry_events": [e.to_dict() for e in self.exam_telemetry_events],
            "is_fresh_inference": self.is_fresh_inference,
            "observation_type": self.observation_type,
            "observation_timestamp_ms": self.observation_timestamp_ms,
            "observation_age_seconds": round(self.observation_age_seconds, 3),
        }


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
    gaze_direction: str                  # "SCREEN", "ANSWER_SHEET", "LOOKING_LEFT", "LOOKING_RIGHT", "LOOKING_UP", "LOOKING_DOWN", "UNKNOWN"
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

    # Examination-Aware Phase 2 Extensions (backward compatible with default values)
    behaviour_state: str = "NORMAL_SCREEN_READING"
    is_writing_posture: bool = False
    writing_posture_score: float = 0.0
    paper_detected: bool = False
    paper_confidence: float = 0.0
    paper_bbox: Optional[Tuple[float, float, float, float]] = None
    exam_telemetry_events: List[ExamObservationTelemetry] = field(default_factory=list)
    tracked_face_id: Optional[int] = None
    candidate_telemetry: List[CandidateTelemetry] = field(default_factory=list)
    active_execution_providers: Dict[str, str] = field(default_factory=dict)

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
        d["writing_posture_score"] = round(self.writing_posture_score, 3)
        d["paper_confidence"] = round(self.paper_confidence, 4)
        d["exam_telemetry_events"] = [e.to_dict() for e in self.exam_telemetry_events]
        d["candidate_telemetry"] = [c.to_dict() if hasattr(c, "to_dict") else c for c in self.candidate_telemetry]
        d["active_execution_providers"] = self.active_execution_providers
        return d

    def to_frame_context_dict(self) -> Dict[str, Any]:
        """Maps output directly to the main NeuroProctor FrameContext schema."""
        faces_list = []
        if self.candidate_telemetry:
            for c in self.candidate_telemetry:
                faces_list.append({
                    "bbox": c.face_bbox,
                    "student_id": c.candidate_id,
                    "similarity": c.similarity_score,
                    "verified": c.is_verified,
                    "status": c.verification_status,
                    "liveness": c.liveness_score,
                    "is_bona_fide": c.is_bona_fide,
                    "tracked_id": c.track_id,
                })
        elif self.face_detected:
            faces_list.append({
                "bbox": self.primary_bbox,
                "student_id": self.student_id,
                "similarity": self.similarity_score,
                "verified": self.is_verified,
                "status": self.verification_status,
                "liveness": self.liveness_score,
                "is_bona_fide": self.is_bona_fide,
                "tracked_id": self.tracked_face_id,
            })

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
                "paper_detected": self.paper_detected,
                "paper_confidence": self.paper_confidence,
                "paper_bbox": self.paper_bbox,
            },
            "faces": faces_list,
            "head_pose": {
                "yaw": self.head_yaw,
                "pitch": self.head_pitch,
                "roll": self.head_roll,
                "direction": self.head_direction,
                "is_writing_posture": self.is_writing_posture,
            },
            "gaze": {
                "yaw": self.gaze_yaw,
                "pitch": self.gaze_pitch,
                "direction": self.gaze_direction,
                "on_screen": self.is_gaze_on_screen,
            },
            "examination_behavior": {
                "state": self.behaviour_state,
                "is_writing": self.is_writing_posture,
                "paper_detected": self.paper_detected,
                "writing_score": self.writing_posture_score,
            },
            "candidate_telemetry": [c.to_dict() if hasattr(c, "to_dict") else c for c in self.candidate_telemetry],
            "events": self.events,
            "suspicion_score": self.suspicion_score,
            "telemetry_events": [e.to_dict() for e in self.exam_telemetry_events],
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
        enable_answer_sheet: bool = True,
        enable_temporal_fusion: bool = True,
        simulate_liveness: bool = False,
    ):
        self.models_dir = resolve_models_dir(models_dir)

        if device is None:
            device = "cuda" if torch.cuda.is_available() else "cpu"

        self.device = device
        self.production_threshold = production_threshold
        self.baseline_threshold = baseline_threshold
        self.mismatch_threshold = mismatch_threshold
        self.enable_answer_sheet = enable_answer_sheet
        self.enable_temporal_fusion = enable_temporal_fusion
        self.simulate_liveness = simulate_liveness

        # Model Paths via model resolver
        det_weights = get_model_path("face_detection/det_10g.onnx", str(self.models_dir))
        arc_weights = get_model_path("face_verification/w600k_r50.onnx", str(self.models_dir))
        lm_weights = get_model_path("facial_landmarks/2d106det.onnx", str(self.models_dir))
        hp_weights = get_model_path("head_pose/6DRepNet_300W_LP_AFLW2000.pth", str(self.models_dir))
        gaze_weights = get_model_path("gaze/l2cs_scrfd_ft.pth", str(self.models_dir))
        pad_weights = get_model_path("anti_spoofing/pad_dual_v4.pth", str(self.models_dir))
        if not pad_weights.exists():
            pad_weights = get_model_path("anti_spoofing/minifas-v2.pth", str(self.models_dir))

        yolo_path = get_model_path("object_detection/proctoring_yolo11n_qualified_best.pt", str(self.models_dir))

        # Initialize engines
        print(f"[UnifiedAI] Initializing NeuroProctor AI Models on {self.device.upper()} from {self.models_dir}...")
        self.detector = FaceDetector(str(det_weights), conf_threshold=0.45, device=self.device)
        self.verification = FaceVerificationEngine(
            str(arc_weights),
            match_threshold=production_threshold,
            mismatch_threshold=mismatch_threshold,
            device=self.device
        )
        self.landmarks = LandmarkExtractor(str(lm_weights), device=self.device)
        self.head_pose = HeadPoseEstimator(str(hp_weights), device=self.device)
        self.gaze = GazeEstimator(weights_path=str(gaze_weights), device=self.device)
        self.anti_spoof = AntiSpoofingEngine(weights_path=str(pad_weights), device=self.device)
        self.object_detector = ProctoringDetector(
            unified_model_path=str(yolo_path) if yolo_path.exists() else None,
            device=self.device
        )

        # Multi-Frame Face Tracker
        self.face_tracker = MultiFrameFaceTracker()
        self._session_trackers: Dict[Tuple[str, str, str], MultiFrameFaceTracker] = {}

        # Answer Sheet Detector
        self.answer_sheet_detector = CompositeAnswerSheetDetector() if enable_answer_sheet else None

        # Temporal Behavior Fusion Engine
        self.temporal_engine = ExaminationTemporalFusionEngine() if enable_temporal_fusion else None

        # Enrolled student templates cache: student_id -> (512,) float32
        self.enrolled_templates: Dict[str, np.ndarray] = {}

        # Multi-candidate independent temporal states and adaptive scheduling caches
        # Scoped strictly by 4-tuple: (institution_id, group_session_id, camera_source, track_id)
        self.candidate_temporal_engines: Dict[Tuple[str, str, str, int], ExaminationTemporalFusionEngine] = {}
        self.candidate_last_telemetry: Dict[Tuple[str, str, str, int], CandidateTelemetry] = {}
        self.candidate_last_frame_analyzed: Dict[Tuple[str, str, str, int], int] = {}
        self.max_candidate_biometrics_per_frame: int = 4

        # Identity cache configuration (monotonic elapsed time + contextual validity):
        self.max_identity_cache_age_seconds: float = 3.5  # Re-verify after 3.5s elapsed monotonic time
        # Key: (institution_id, group_session_id, camera_source, track_id) -> Dict[str, Any]
        self.candidate_identity_cache: Dict[Tuple[str, str, str, int], Dict[str, Any]] = {}
        # Candidate biometric temporal cache (anti-spoofing and gaze subsampling for high-FPS tracking)
        self.candidate_biometrics_cache: Dict[Tuple[str, str, str, int], Dict[str, Any]] = {}
        self._active_ephemeral_session: Optional[str] = None

        print("[UnifiedAI] All AI models and examination fusion layers initialized successfully.")

    def _scoped_candidate_key(
        self,
        t_id: int,
        institution_id: Optional[str] = None,
        group_session_id: Optional[str] = None,
        camera_source: str = "laptop_webcam",
        student_id: Optional[str] = None,
    ) -> Tuple[str, str, str, int]:
        """Derives a fully qualified, collision-free candidate state key."""
        inst = str(institution_id or "default_institution")
        if group_session_id:
            sess = str(group_session_id)
        elif student_id:
            sess = f"student_scoped_{student_id}"
        else:
            if not getattr(self, "_active_ephemeral_session", None):
                self._active_ephemeral_session = uuid.uuid4().hex
            sess = f"ephemeral_session_{self._active_ephemeral_session}"
        cam = str(camera_source or "laptop_webcam")
        return (inst, sess, cam, t_id)

    def get_execution_providers(self) -> Dict[str, str]:
        """Reports verified execution provider status for every proctoring model/engine."""
        return {
            "face_detection": getattr(self.detector, "actual_provider", "CPU"),
            "face_verification": getattr(self.verification, "actual_provider", "CPU"),
            "facial_landmarks": getattr(self.landmarks, "actual_provider", "CPU"),
            "object_detection": "CUDA" if (torch.cuda.is_available() and getattr(self.object_detector, "device", "") != "cpu") else "CPU",
            "head_pose": "CUDA" if (torch.cuda.is_available() and str(getattr(self.head_pose, "device", "")).startswith("cuda")) else "CPU",
            "eye_gaze": "CUDA" if (torch.cuda.is_available() and str(getattr(self.gaze, "device", "")).startswith("cuda")) else "CPU",
            "anti_spoofing": "CUDA" if (torch.cuda.is_available() and str(getattr(self.anti_spoof, "device", "")).startswith("cuda")) else "CPU",
            "answer_sheet_detection": "CPU",
            "temporal_fusion": "CPU",
        }

    def get_tracker(
        self,
        institution_id: Optional[str] = None,
        group_session_id: Optional[str] = None,
        camera_source: Optional[str] = None,
    ) -> MultiFrameFaceTracker:
        """Retrieves or creates a session-and-camera isolated face tracker."""
        inst = str(institution_id or "default_institution")
        if group_session_id:
            sess = str(group_session_id)
        else:
            if not getattr(self, "_active_ephemeral_session", None):
                self._active_ephemeral_session = uuid.uuid4().hex
            sess = f"ephemeral_session_{self._active_ephemeral_session}"
        cam = str(camera_source or "laptop_webcam")
        key = (inst, sess, cam)
        if key not in self._session_trackers:
            self._session_trackers[key] = MultiFrameFaceTracker()
        return self._session_trackers[key]

    def reset_temporal_state(self) -> None:
        """Resets temporal tracker and fusion buffers for a new exam session."""
        self._session_trackers.clear()
        self.face_tracker = MultiFrameFaceTracker()
        if self.temporal_engine:
            self.temporal_engine.reset()
        if self.object_detector:
            self.object_detector.reset_temporal()
        self.candidate_temporal_engines.clear()
        self.candidate_last_telemetry.clear()
        self.candidate_last_frame_analyzed.clear()
        self.candidate_identity_cache.clear()
        self.candidate_biometrics_cache.clear()
        self._active_ephemeral_session = None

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

    def detect_answer_sheet(self, frame: np.ndarray) -> AnswerSheetDetectionResult:
        """Runs answer sheet and writing workspace detection."""
        if self.answer_sheet_detector is None:
            return AnswerSheetDetectionResult(False, 0.0, "UNKNOWN")
        return self.answer_sheet_detector.detect(frame)

    # -------------------------------------------------------------------------
    # Comprehensive Frame Processing with Examination-Aware Fusion
    # -------------------------------------------------------------------------

    def process_frame(
        self,
        frame: np.ndarray,
        student_id: Optional[str] = None,
        frame_idx: int = 0,
        institution_id: Optional[str] = None,
        group_session_id: Optional[str] = None,
        simulate_liveness: Optional[bool] = None,
        camera_source: str = "laptop_webcam",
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
                suspicion_score=0.0,
                latencies_ms={},
                total_latency_ms=(time.perf_counter() - t_start) * 1000.0,
                error_status="Invalid or empty frame",
                behaviour_state="UNKNOWN_OBSERVATION",
                active_execution_providers=self.get_execution_providers(),
            )

        # 1. Face Detection
        t0 = time.perf_counter()
        dets = self.detector.detect(frame)
        latencies["face_detection_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)

        face_count = len(dets)
        face_detected = (face_count > 0)
        is_absent = (face_count == 0)

        # 2. Object Detection (Full frame: Person & Phone)
        t0 = time.perf_counter()
        obj_res = self.object_detector.detect(frame)
        latencies["object_detection_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)

        phone_detected = obj_res.mobile_phone_visible
        phone_count = obj_res.phone_count
        phone_boxes = list(obj_res.phone_boxes)

        if obj_res.additional_person_visible:
            events.append("MULTIPLE_PERSONS_VISIBLE")

        # 3. Answer Sheet & Desk Workspace Detection (Full frame)
        paper_detected = False
        paper_conf = 0.0
        paper_bbox = None
        writing_score = 0.0

        if self.answer_sheet_detector:
            t0 = time.perf_counter()
            sheet_res = self.answer_sheet_detector.detect(frame)
            latencies["answer_sheet_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
            paper_detected = sheet_res.detected
            paper_conf = sheet_res.confidence
            paper_bbox = sheet_res.paper_bbox
            writing_score = sheet_res.writing_posture_score

        # Suppress phone false positives overlapping answer sheet
        if paper_detected and paper_bbox and phone_detected:
            def _box_iou(b1, b2):
                x1 = max(b1[0], b2[0])
                y1 = max(b1[1], b2[1])
                x2 = min(b1[2], b2[2])
                y2 = min(b1[3], b2[3])
                inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
                a1 = max(0.0, b1[2] - b1[0]) * max(0.0, b1[3] - b1[1])
                a2 = max(0.0, b2[2] - b2[0]) * max(0.0, b2[3] - b2[1])
                union = a1 + a2 - inter
                return inter / union if union > 0 else 0.0

            clean_phones = [b for b in phone_boxes if _box_iou(b, paper_bbox) < 0.40]
            if len(clean_phones) < len(phone_boxes):
                phone_boxes = clean_phones
                phone_count = len(clean_phones)
                phone_detected = phone_count > 0

        if phone_detected:
            events.append(f"MOBILE_PHONE_DETECTED_{phone_count}")
        if paper_detected:
            events.append("PAPER_DETECTED")

        # 4. Multi-Frame Tracker (Assign stable track IDs per session and camera source)
        t0 = time.perf_counter()
        tracker = self.get_tracker(institution_id, group_session_id, camera_source)
        tracked_faces = tracker.update(
            dets,
            frame.shape,
            timestamp_ms=now_ms,
        )
        self.face_tracker = tracker
        latencies["face_tracker_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)

        # 5. Multi-Face Classification & Intimate Desk Collusion Check
        matched_candidates: List[str] = []
        unknown_faces_count = 0
        invigilator_detected = False
        unexpected_proximity = False

        if face_count > 1:
            for i in range(len(dets)):
                for j in range(i + 1, len(dets)):
                    b1, b2 = dets[i].bbox, dets[j].bbox
                    c1x, c1y = (b1[0] + b1[2]) / 2.0, (b1[1] + b1[3]) / 2.0
                    c2x, c2y = (b2[0] + b2[2]) / 2.0, (b2[1] + b2[3]) / 2.0
                    face_dist = np.sqrt((c1x - c2x) ** 2 + (c1y - c2y) ** 2)
                    min_fw = min(b1[2] - b1[0], b2[2] - b2[0])
                    if face_dist < 0.60 * min_fw:
                        unexpected_proximity = True

            if self.enrolled_templates:
                for d_face in dets:
                    aligned_d = align_face_112(frame, d_face.landmarks)
                    d_emb = self.verification.extract_embedding(aligned_d, input_color_format="BGR")
                    best_sim = -1.0
                    best_id = None
                    for eid, etemplate in self.enrolled_templates.items():
                        s_val = float(np.dot(d_emb, etemplate))
                        if s_val > best_sim:
                            best_sim = s_val
                            best_id = eid
                    if best_sim >= self.production_threshold and best_id:
                        if "invigilator" in best_id.lower() or "proctor" in best_id.lower():
                            invigilator_detected = True
                        else:
                            matched_candidates.append(best_id)
                    else:
                        unknown_faces_count += 1
            else:
                unknown_faces_count = face_count - 1
        elif face_count == 1 and student_id:
            matched_candidates.append(student_id)

        multiple_faces = (unknown_faces_count > 0 or unexpected_proximity)
        if face_count > 1 and unknown_faces_count == 0 and not unexpected_proximity:
            events.append("GROUP_EXAM_REGISTERED_CANDIDATES")
        elif unexpected_proximity:
            events.append("COLLUSION_PROXIMITY_DETECTED")
        elif unknown_faces_count > 0:
            events.append("UNAUTHORIZED_PERSON_DETECTED")

        # 6. Candidate-Wise Biometric Scheduling & Independent Analysis
        h_img, w_img = frame.shape[:2]
        diag = np.sqrt(w_img ** 2 + h_img ** 2)
        candidate_telemetry_list: List[CandidateTelemetry] = []
        effective_simulate_liveness = self.simulate_liveness if simulate_liveness is None else simulate_liveness

        # Determine which candidates are scheduled for detailed biometric inference in this frame
        total_tracked = len(tracked_faces)
        if total_tracked <= self.max_candidate_biometrics_per_frame:
            scheduled_track_ids = {t.track_id for t in tracked_faces}
        else:
            urgency_list = []
            for t in tracked_faces:
                cand_k = self._scoped_candidate_key(t.track_id, institution_id, group_session_id, camera_source, student_id)
                frames_since = frame_idx - self.candidate_last_frame_analyzed.get(cand_k, -100)
                last_susp = 0.0
                if cand_k in self.candidate_last_telemetry:
                    last_susp = self.candidate_last_telemetry[cand_k].suspicion_score
                urgency = frames_since * 10.0 + last_susp
                urgency_list.append((urgency, t.track_id))
            urgency_list.sort(reverse=True)
            scheduled_track_ids = {t_id for _, t_id in urgency_list[:self.max_candidate_biometrics_per_frame]}

        primary_candidate_telemetry: Optional[CandidateTelemetry] = None
        target_cand_id = student_id

        for tf in tracked_faces:
            t_id = tf.track_id
            cand_key = self._scoped_candidate_key(t_id, institution_id, group_session_id, camera_source, target_cand_id)
            fx1, fy1, fx2, fy2 = tf.bbox
            fw = max(1.0, fx2 - fx1)
            fh = max(1.0, fy2 - fy1)

            # Candidate Desk ROI (downwards from face bbox)
            desk_roi = (
                max(0.0, fx1 - 0.40 * fw),
                min(float(h_img), fy2),
                min(float(w_img), fx2 + 0.40 * fw),
                min(float(h_img), fy2 + 2.4 * fh),
            )

            # Spatial answer-sheet association
            has_cand_paper = False
            if paper_detected and paper_bbox:
                px1, py1, px2, py2 = paper_bbox
                ixA = max(desk_roi[0], px1)
                iyA = max(desk_roi[1], py1)
                ixB = min(desk_roi[2], px2)
                iyB = min(desk_roi[3], py2)
                inter_area = max(0.0, ixB - ixA) * max(0.0, iyB - iyA)
                paper_area = max(1.0, (px2 - px1) * (py2 - py1))
                desk_area = max(1.0, (desk_roi[2] - desk_roi[0]) * (desk_roi[3] - desk_roi[1]))
                if inter_area > 0.10 * paper_area or inter_area > 0.05 * desk_area:
                    has_cand_paper = True
            elif paper_detected and len(tracked_faces) == 1:
                has_cand_paper = True

            # Spatial phone association
            cand_phone = False
            for pbox in phone_boxes:
                pcx, pcy = (pbox[0] + pbox[2]) / 2.0, (pbox[1] + pbox[3]) / 2.0
                if desk_roi[0] <= pcx <= desk_roi[2] and desk_roi[1] <= pcy <= desk_roi[3]:
                    cand_phone = True
                    break
                fcx, fcy = (fx1 + fx2) / 2.0, (fy1 + fy2) / 2.0
                dist_norm = np.sqrt((pcx - fcx) ** 2 + (pcy - fcy) ** 2) / diag
                if dist_norm < 0.16:
                    cand_phone = True
                    break

            # Find matching detection in dets for landmarks
            best_det = None
            best_det_iou = -1.0
            for d in dets:
                dx1, dy1, dx2, dy2 = d.bbox
                x_left = max(fx1, dx1)
                y_top = max(fy1, dy1)
                x_right = min(fx2, dx2)
                y_bottom = min(fy2, dy2)
                if x_right > x_left and y_bottom > y_top:
                    intersection = (x_right - x_left) * (y_bottom - y_top)
                    union = fw * fh + (dx2 - dx1) * (dy2 - dy1) - intersection
                    iou = intersection / union if union > 0 else 0.0
                    if iou > best_det_iou:
                        best_det_iou = iou
                        best_det = d
            if best_det is None and dets:
                best_det = dets[0]

            # Biometric Processing (Scheduled or Cached)
            if t_id in scheduled_track_ids:
                cached_bio = self.candidate_biometrics_cache.get(cand_key, {})

                # Facial Landmarks
                t_sub = time.perf_counter()
                lm_res = self.landmarks.extract(frame, tf.bbox)
                latencies["landmarks_ms"] = round((time.perf_counter() - t_sub) * 1000.0, 2)

                # Head Pose
                t_sub = time.perf_counter()
                hp_res = self.head_pose.estimate(frame, tf.bbox)
                latencies["head_pose_ms"] = round((time.perf_counter() - t_sub) * 1000.0, 2)
                c_yaw, c_pitch, c_roll = hp_res.yaw, hp_res.pitch, hp_res.roll
                c_head_dir = hp_res.direction

                # Eye Gaze (Subsampled every 2 frames on stable pose, full accuracy with ~50% compute savings)
                pose_jump = False
                if "head_yaw" in cached_bio and "head_pitch" in cached_bio:
                    if abs(c_yaw - cached_bio["head_yaw"]) > 15.0 or abs(c_pitch - cached_bio["head_pitch"]) > 15.0:
                        pose_jump = True

                need_gaze = (
                    "gaze_res" not in cached_bio
                    or (frame_idx - cached_bio.get("last_gaze_frame", -999)) >= 2
                    or pose_jump
                )

                if need_gaze:
                    t_sub = time.perf_counter()
                    gz_res = self.gaze.estimate_from_frame(frame, tf.bbox, head_pose=hp_res, landmarks=lm_res)
                    latencies["gaze_ms"] = round((time.perf_counter() - t_sub) * 1000.0, 2)
                    c_gaze_yaw, c_gaze_pitch = gz_res.gaze_yaw, gz_res.gaze_pitch
                    c_gaze_dir = gz_res.direction
                    c_is_gaze_screen = gz_res.is_on_screen
                    cached_bio["gaze_res"] = (c_gaze_yaw, c_gaze_pitch, c_gaze_dir, c_is_gaze_screen)
                    cached_bio["last_gaze_frame"] = frame_idx
                else:
                    c_gaze_yaw, c_gaze_pitch, c_gaze_dir, c_is_gaze_screen = cached_bio["gaze_res"]
                    latencies["gaze_ms"] = 0.0

                # Anti-Spoofing (Subsampled every 4 frames per track, ~75% compute savings)
                if effective_simulate_liveness:
                    c_liveness, c_spoof_prob, c_bona_fide = 0.95, 0.05, True
                else:
                    need_pad = (
                        "pad_res" not in cached_bio
                        or (frame_idx - cached_bio.get("last_pad_frame", -999)) >= 4
                        or pose_jump
                    )
                    if need_pad:
                        t_sub = time.perf_counter()
                        pad_res = self.anti_spoof.predict(frame, tf.bbox)
                        latencies["anti_spoof_ms"] = round((time.perf_counter() - t_sub) * 1000.0, 2)
                        c_liveness = pad_res.liveness_score
                        c_spoof_prob = pad_res.spoof_score
                        c_bona_fide = pad_res.is_bona_fide
                        cached_bio["pad_res"] = (c_liveness, c_spoof_prob, c_bona_fide)
                        cached_bio["last_pad_frame"] = frame_idx
                    else:
                        c_liveness, c_spoof_prob, c_bona_fide = cached_bio["pad_res"]
                        latencies["anti_spoof_ms"] = 0.0

                cached_bio["head_yaw"] = c_yaw
                cached_bio["head_pitch"] = c_pitch
                self.candidate_biometrics_cache[cand_key] = cached_bio

                # Identity Verification & Association
                c_ver_status = "NOT_REQUESTED"
                c_similarity = 0.0
                c_is_verified = False
                c_cand_id = tf.student_id

                if best_det is not None and self.enrolled_templates:
                    cache_key = cand_key
                    cached_id = self.candidate_identity_cache.get(cache_key)
                    now_mono = time.monotonic()

                    # Displacement check from cached position (> 0.20 diag)
                    disp_trigger = False
                    if cached_id is not None and "last_bbox" in cached_id:
                        p_bbox = cached_id["last_bbox"]
                        pc_x = (p_bbox[0] + p_bbox[2]) / 2.0
                        pc_y = (p_bbox[1] + p_bbox[3]) / 2.0
                        c_cx = (fx1 + fx2) / 2.0
                        c_cy = (fy1 + fy2) / 2.0
                        if np.sqrt((c_cx - pc_x) ** 2 + (c_cy - pc_y) ** 2) / diag > 0.20:
                            disp_trigger = True

                    # Proximity ambiguity check: another candidate face close by (< 0.18 diag)
                    ambiguity_trigger = False
                    for other_tf in tracked_faces:
                        if other_tf.track_id != t_id:
                            ox1, oy1, ox2, oy2 = other_tf.bbox
                            ocx, ocy = (ox1 + ox2) / 2.0, (oy1 + oy2) / 2.0
                            fcx, fcy = (fx1 + fx2) / 2.0, (fy1 + fy2) / 2.0
                            if np.sqrt((fcx - ocx) ** 2 + (fcy - ocy) ** 2) / diag < 0.18:
                                ambiguity_trigger = True
                                break

                    # Track continuity / re-appearance check
                    track_continuity_trigger = (frame_idx - getattr(tf, "last_seen_frame", frame_idx) > 2)

                    # Monotonic time threshold (elapsed >= 3.5s)
                    elapsed_mono = (now_mono - cached_id.get("last_verified_mono", 0.0)) if cached_id else 999.0
                    time_trigger = (elapsed_mono >= self.max_identity_cache_age_seconds)

                    should_verify = (
                        cached_id is None
                        or time_trigger
                        or (target_cand_id and cached_id.get("target_cand_id") != target_cand_id)
                        or track_continuity_trigger
                        or (best_det is not None and best_det.score < 0.65)
                        or disp_trigger
                        or ambiguity_trigger
                    )

                    if not should_verify and cached_id is not None:
                        c_cand_id = cached_id["candidate_id"]
                        c_similarity = cached_id["similarity"]
                        c_ver_status = cached_id["status"]
                        c_is_verified = cached_id["is_verified"]
                    else:
                        t_sub = time.perf_counter()
                        aligned_c = align_face_112(frame, best_det.landmarks)
                        probe_c = self.verification.extract_embedding(aligned_c, input_color_format="BGR")
                        latencies["verification_ms"] = round((time.perf_counter() - t_sub) * 1000.0, 2)
                        
                        if len(tracked_faces) <= 1 and target_cand_id and target_cand_id in self.enrolled_templates:
                            # Single-examinee exam: directly verify face against expected student
                            sim_target = float(np.dot(probe_c, self.enrolled_templates[target_cand_id]))
                            c_similarity = max(0.0, sim_target)
                            c_cand_id = target_cand_id
                            if sim_target >= self.production_threshold:
                                c_ver_status = "MATCH"
                                c_is_verified = True
                            elif sim_target < self.mismatch_threshold:
                                c_ver_status = "MISMATCH"
                                c_is_verified = False
                            else:
                                c_ver_status = "UNCERTAIN"
                                c_is_verified = False
                        else:
                            # Multi-examinee hall or general identification:
                            # First check if this face matches the targeted student
                            if target_cand_id and target_cand_id in self.enrolled_templates:
                                sim_target = float(np.dot(probe_c, self.enrolled_templates[target_cand_id]))
                                if sim_target >= self.production_threshold:
                                    c_cand_id = target_cand_id
                                    c_similarity = sim_target
                                    c_ver_status = "MATCH"
                                    c_is_verified = True
                            
                            if not c_is_verified:
                                # Match against all enrolled candidates in the hall
                                best_sim = -1.0
                                best_eid = None
                                for eid, etemplate in self.enrolled_templates.items():
                                    sim_val = float(np.dot(probe_c, etemplate))
                                    if sim_val > best_sim:
                                        best_sim = sim_val
                                        best_eid = eid
                                c_similarity = max(0.0, best_sim)
                                if best_sim >= self.production_threshold:
                                    c_cand_id = best_eid
                                    c_ver_status = "MATCH"
                                    c_is_verified = True
                                elif best_sim < self.mismatch_threshold:
                                    c_cand_id = f"Unknown-{t_id}"
                                    c_ver_status = "MISMATCH"
                                    c_is_verified = False
                                else:
                                    c_cand_id = f"Uncertain-{t_id}"
                                    c_ver_status = "UNCERTAIN"
                                    c_is_verified = False

                        self.candidate_identity_cache[cache_key] = {
                            "candidate_id": c_cand_id,
                            "similarity": c_similarity,
                            "status": c_ver_status,
                            "is_verified": c_is_verified,
                            "last_verified_frame": frame_idx,
                            "last_verified_mono": now_mono,
                            "last_bbox": tf.bbox,
                            "target_cand_id": target_cand_id,
                        }
                elif target_cand_id and len(tracked_faces) == 1:
                    c_cand_id = target_cand_id

                # Candidate Writing Posture Classification
                c_is_writing = (c_pitch < -8.0 or c_gaze_dir in ("ANSWER_SHEET", "LOOKING_DOWN")) and has_cand_paper
                c_writing_score = writing_score if c_is_writing else (0.5 if c_is_writing else 0.0)

                # Events per candidate
                c_events: List[str] = []
                if c_is_writing:
                    c_events.append("WRITING_POSTURE")
                elif c_head_dir in ("LEFT", "RIGHT", "UP"):
                    c_events.append(f"HEAD_TURN_{c_head_dir}")

                if c_gaze_dir == "ANSWER_SHEET":
                    c_events.append("GAZE_ANSWER_SHEET")
                elif not c_is_gaze_screen and c_gaze_dir not in ("UNKNOWN", "ANSWER_SHEET", "LOOKING_DOWN"):
                    c_events.append(f"GAZE_AWAY_{c_gaze_dir}")

                if not c_bona_fide and c_spoof_prob > 0.70:
                    c_events.append("SPOOF_ATTACK_DETECTED")
                if c_ver_status == "MISMATCH":
                    c_events.append("IMPERSONATION_MISMATCH")
                elif c_ver_status == "UNCERTAIN":
                    c_events.append("BIOMETRIC_UNCERTAIN")
                if cand_phone:
                    c_events.append("CANDIDATE_PHONE_PROXIMITY")

                # Individual Temporal State Fusion
                c_signals = FrameSignals(
                    timestamp_ms=now_ms,
                    frame_idx=frame_idx,
                    is_fresh_observation=True,
                    observation_type="FRESH_INFERENCE",
                    observation_timestamp_ms=now_ms,
                    observation_age_seconds=0.0,
                    face_detected=True,
                    face_count=face_count,
                    student_id=c_cand_id,
                    verification_status=c_ver_status,
                    similarity=c_similarity,
                    head_yaw=c_yaw,
                    head_pitch=c_pitch,
                    head_roll=c_roll,
                    head_direction=c_head_dir,
                    gaze_direction=c_gaze_dir,
                    is_gaze_on_screen=c_is_gaze_screen,
                    paper_detected=has_cand_paper,
                    paper_confidence=paper_conf if has_cand_paper else 0.0,
                    is_writing_posture=c_is_writing,
                    writing_posture_score=c_writing_score,
                    person_count=obj_res.person_count,
                    phone_detected=cand_phone,
                    phone_count=1 if cand_phone else 0,
                    phone_max_conf=max(obj_res.phone_scores) if cand_phone and obj_res.phone_scores else 0.0,
                    is_bona_fide=c_bona_fide,
                    liveness_score=c_liveness,
                    spoof_score=c_spoof_prob,
                    gaze_yaw=c_gaze_yaw,
                    gaze_pitch=c_gaze_pitch,
                    registered_candidate_count=max(1, len(matched_candidates)),
                    authorized_invigilator_detected=invigilator_detected,
                    unknown_person_count=unknown_faces_count,
                    unexpected_proximity=unexpected_proximity,
                )

                cand_engine = self.candidate_temporal_engines.setdefault(cand_key, ExaminationTemporalFusionEngine())
                cand_temp_res = cand_engine.process_frame(
                    c_signals,
                    institution_id=institution_id,
                    group_session_id=group_session_id,
                )

                c_telemetry = CandidateTelemetry(
                    track_id=t_id,
                    candidate_id=c_cand_id,
                    face_bbox=tf.bbox,
                    verification_status=c_ver_status,
                    similarity_score=c_similarity,
                    is_verified=c_is_verified,
                    head_yaw=c_yaw,
                    head_pitch=c_pitch,
                    head_roll=c_roll,
                    head_direction=c_head_dir,
                    gaze_yaw=c_gaze_yaw,
                    gaze_pitch=c_gaze_pitch,
                    gaze_direction=c_gaze_dir,
                    is_gaze_on_screen=c_is_gaze_screen,
                    liveness_score=c_liveness,
                    spoof_probability=c_spoof_prob,
                    is_bona_fide=c_bona_fide,
                    is_writing_posture=c_is_writing,
                    writing_posture_score=c_writing_score,
                    has_answer_sheet=has_cand_paper,
                    desk_roi=desk_roi,
                    associated_phone=cand_phone,
                    behaviour_state=cand_temp_res.behavior_state,
                    suspicion_score=cand_temp_res.suspicion_score,
                    events=c_events,
                    last_analyzed_frame=frame_idx,
                    exam_telemetry_events=cand_temp_res.telemetry_events,
                    is_fresh_inference=True,
                    observation_type="FRESH_INFERENCE",
                    observation_timestamp_ms=now_ms,
                    observation_age_seconds=0.0,
                )
                self.candidate_last_telemetry[cand_key] = c_telemetry
                self.candidate_last_frame_analyzed[cand_key] = frame_idx

            else:
                # Unscheduled candidate in dense hall: interpolate position, retain biometrics & update temporal state
                prev_c = self.candidate_last_telemetry.get(cand_key)
                if prev_c is not None:
                    prev_ts = getattr(prev_c, "observation_timestamp_ms", 0.0) or (now_ms - 100.0)
                    obs_age = round((now_ms - prev_ts) / 1000.0, 3)
                    obs_type = "EXPIRED" if obs_age > 4.0 else "CACHED_OBSERVATION"
                    
                    c_signals = FrameSignals(
                        timestamp_ms=now_ms,
                        frame_idx=frame_idx,
                        is_fresh_observation=False,
                        observation_type=obs_type,
                        observation_timestamp_ms=prev_ts,
                        observation_age_seconds=obs_age,
                        face_detected=True,
                        face_count=face_count,
                        student_id=prev_c.candidate_id,
                        verification_status=prev_c.verification_status,
                        similarity=prev_c.similarity_score,
                        head_yaw=prev_c.head_yaw,
                        head_pitch=prev_c.head_pitch,
                        head_roll=prev_c.head_roll,
                        head_direction=prev_c.head_direction,
                        gaze_direction=prev_c.gaze_direction,
                        is_gaze_on_screen=prev_c.is_gaze_on_screen,
                        paper_detected=has_cand_paper,
                        paper_confidence=paper_conf if has_cand_paper else 0.0,
                        is_writing_posture=prev_c.is_writing_posture,
                        writing_posture_score=prev_c.writing_posture_score,
                        person_count=obj_res.person_count,
                        phone_detected=cand_phone,
                        phone_count=1 if cand_phone else 0,
                        phone_max_conf=max(obj_res.phone_scores) if cand_phone and obj_res.phone_scores else 0.0,
                        is_bona_fide=prev_c.is_bona_fide,
                        liveness_score=prev_c.liveness_score,
                        spoof_score=prev_c.spoof_probability,
                        gaze_yaw=prev_c.gaze_yaw,
                        gaze_pitch=prev_c.gaze_pitch,
                        registered_candidate_count=max(1, len(matched_candidates)),
                        authorized_invigilator_detected=invigilator_detected,
                        unknown_person_count=unknown_faces_count,
                        unexpected_proximity=unexpected_proximity,
                    )
                    cand_engine = self.candidate_temporal_engines.setdefault(cand_key, ExaminationTemporalFusionEngine())
                    cand_temp_res = cand_engine.process_frame(
                        c_signals,
                        institution_id=institution_id,
                        group_session_id=group_session_id,
                    )
                    c_telemetry = CandidateTelemetry(
                        track_id=t_id,
                        candidate_id=prev_c.candidate_id,
                        face_bbox=tf.bbox,
                        verification_status=prev_c.verification_status,
                        similarity_score=prev_c.similarity_score,
                        is_verified=prev_c.is_verified,
                        head_yaw=prev_c.head_yaw,
                        head_pitch=prev_c.head_pitch,
                        head_roll=prev_c.head_roll,
                        head_direction=prev_c.head_direction,
                        gaze_yaw=prev_c.gaze_yaw,
                        gaze_pitch=prev_c.gaze_pitch,
                        gaze_direction=prev_c.gaze_direction,
                        is_gaze_on_screen=prev_c.is_gaze_on_screen,
                        liveness_score=prev_c.liveness_score,
                        spoof_probability=prev_c.spoof_probability,
                        is_bona_fide=prev_c.is_bona_fide,
                        is_writing_posture=prev_c.is_writing_posture,
                        writing_posture_score=prev_c.writing_posture_score,
                        has_answer_sheet=has_cand_paper,
                        desk_roi=desk_roi,
                        associated_phone=cand_phone,
                        behaviour_state=cand_temp_res.behavior_state,
                        suspicion_score=cand_temp_res.suspicion_score,
                        events=prev_c.events,
                        last_analyzed_frame=prev_c.last_analyzed_frame,
                        exam_telemetry_events=cand_temp_res.telemetry_events,
                        is_fresh_inference=False,
                        observation_type=obs_type,
                        observation_timestamp_ms=prev_ts,
                        observation_age_seconds=obs_age,
                    )
                else:
                    c_telemetry = CandidateTelemetry(
                        track_id=t_id,
                        candidate_id=tf.student_id or f"Cand-{t_id}",
                        face_bbox=tf.bbox,
                        verification_status="NOT_REQUESTED",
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
                        liveness_score=0.5,
                        spoof_probability=0.5,
                        is_bona_fide=True,
                        is_writing_posture=False,
                        writing_posture_score=0.0,
                        has_answer_sheet=has_cand_paper,
                        desk_roi=desk_roi,
                        associated_phone=cand_phone,
                        behaviour_state="NORMAL_SCREEN_READING",
                        suspicion_score=0.0,
                        events=[],
                        last_analyzed_frame=0,
                        exam_telemetry_events=[],
                        is_fresh_inference=False,
                        observation_type="TRACKER_PREDICTED",
                        observation_timestamp_ms=now_ms,
                        observation_age_seconds=0.0,
                    )
                self.candidate_last_telemetry[cand_key] = c_telemetry

            candidate_telemetry_list.append(c_telemetry)

        # 7. Select Primary Examinee for Top-Level Telemetry
        primary_track = next((t for t in tracked_faces if t.is_primary), (tracked_faces[0] if tracked_faces else None))
        tracked_face_id = primary_track.track_id if primary_track else None

        # If student_id requested, find corresponding candidate telemetry
        primary_c = None
        if target_cand_id and candidate_telemetry_list:
            primary_c = next((c for c in candidate_telemetry_list if c.candidate_id == target_cand_id and c.is_verified), None)
            if primary_c is None:
                primary_c = next((c for c in candidate_telemetry_list if c.candidate_id == target_cand_id), None)
        if primary_c is None and candidate_telemetry_list:
            primary_c = next((c for c in candidate_telemetry_list if c.track_id == tracked_face_id), candidate_telemetry_list[0])

        if primary_c:
            primary_bbox = primary_c.face_bbox
            ver_status = primary_c.verification_status
            similarity = primary_c.similarity_score
            is_verified = primary_c.is_verified
            hp_yaw, hp_pitch, hp_roll = primary_c.head_yaw, primary_c.head_pitch, primary_c.head_roll
            head_dir = primary_c.head_direction
            gaze_yaw, gaze_pitch = primary_c.gaze_yaw, primary_c.gaze_pitch
            gaze_dir = primary_c.gaze_direction
            is_gaze_screen = primary_c.is_gaze_on_screen
            liveness_score = primary_c.liveness_score
            spoof_prob = primary_c.spoof_probability
            is_bona_fide = primary_c.is_bona_fide
            behaviour_state = primary_c.behaviour_state
            is_writing_posture = primary_c.is_writing_posture
            writing_score = primary_c.writing_posture_score
            suspicion_score = primary_c.suspicion_score
            telemetry_events = list(primary_c.exam_telemetry_events)
            events.extend(primary_c.events)
        else:
            primary_bbox = None
            ver_status = "FACE_UNAVAILABLE"
            similarity = 0.0
            is_verified = False
            hp_yaw, hp_pitch, hp_roll = 0.0, 0.0, 0.0
            head_dir = "UNKNOWN"
            gaze_yaw, gaze_pitch = 0.0, 0.0
            gaze_dir = "UNKNOWN"
            is_gaze_screen = False
            liveness_score, spoof_prob, is_bona_fide = 0.0, 0.0, False
            behaviour_state = "UNKNOWN_OBSERVATION"
            is_writing_posture = False
            writing_score = 0.0
            suspicion_score = 0.0
            telemetry_events = []

        # Top-level global temporal fusion pass for room-level anomalies (Scenario 6 / strangers / collusion)
        if self.temporal_engine:
            phone_max_conf = max(obj_res.phone_scores) if obj_res.phone_scores else 0.0
            frame_sig = FrameSignals(
                timestamp_ms=now_ms,
                frame_idx=frame_idx,
                face_detected=face_detected,
                face_count=face_count,
                student_id=student_id,
                verification_status=ver_status,
                similarity=similarity,
                head_yaw=hp_yaw,
                head_pitch=hp_pitch,
                head_roll=hp_roll,
                head_direction=head_dir,
                gaze_direction=gaze_dir,
                is_gaze_on_screen=is_gaze_screen,
                paper_detected=paper_detected,
                paper_confidence=paper_conf,
                is_writing_posture=is_writing_posture,
                writing_posture_score=writing_score,
                person_count=obj_res.person_count,
                phone_detected=phone_detected,
                phone_count=phone_count,
                phone_max_conf=phone_max_conf,
                is_bona_fide=is_bona_fide,
                liveness_score=liveness_score,
                spoof_score=spoof_prob,
                gaze_yaw=gaze_yaw,
                gaze_pitch=gaze_pitch,
                registered_candidate_count=max(1, len(matched_candidates)),
                authorized_invigilator_detected=invigilator_detected,
                unknown_person_count=unknown_faces_count,
                unexpected_proximity=unexpected_proximity,
            )

            temporal_res = self.temporal_engine.process_frame(
                frame_sig,
                institution_id=institution_id,
                group_session_id=group_session_id,
            )
            behaviour_state = temporal_res.behavior_state
            suspicion_score = temporal_res.suspicion_score
            telemetry_events = temporal_res.telemetry_events

        if multiple_faces:
            suspicion_score = max(suspicion_score, 75.0)
            if unexpected_proximity:
                behaviour_state = "COLLUSION_PROXIMITY_CONFIRMED"
            elif unknown_faces_count > 0:
                behaviour_state = "UNAUTHORIZED_PERSON_CONFIRMED"
        elif self.temporal_engine is None:
            # Fallback suspicion logic only when temporal engine is not active
            # CRITICAL RULE: Looking down or writing NEVER adds suspicion!
            if is_absent and not is_writing_posture and not paper_detected:
                suspicion_score += 60.0
            if (unknown_faces_count > 0 or unexpected_proximity) or (obj_res.additional_person_visible and len(matched_candidates) <= 1):
                suspicion_score += 50.0
            if ver_status == "MISMATCH":
                suspicion_score += 80.0
            elif ver_status == "UNCERTAIN":
                suspicion_score += 25.0
            if not is_bona_fide and spoof_prob > 0.70:
                suspicion_score += 70.0
            if phone_detected:
                suspicion_score += 75.0
            if gaze_dir in ("LOOKING_LEFT", "LOOKING_RIGHT"):
                suspicion_score += 15.0
            suspicion_score = float(np.clip(suspicion_score, 0.0, 100.0))

        # Add active behavior tag to events
        events.append(f"BEHAVIOR_{behaviour_state}")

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
            behaviour_state=behaviour_state,
            is_writing_posture=is_writing_posture,
            writing_posture_score=writing_score,
            paper_detected=paper_detected,
            paper_confidence=paper_conf,
            paper_bbox=paper_bbox,
            exam_telemetry_events=telemetry_events,
            tracked_face_id=tracked_face_id,
            candidate_telemetry=candidate_telemetry_list,
            active_execution_providers=self.get_execution_providers(),
        )
