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
                "paper_detected": self.paper_detected,
                "paper_confidence": self.paper_confidence,
                "paper_bbox": self.paper_bbox,
            },
            "faces": [{
                "bbox": self.primary_bbox,
                "student_id": self.student_id,
                "similarity": self.similarity_score,
                "verified": self.is_verified,
                "status": self.verification_status,
                "liveness": self.liveness_score,
                "is_bona_fide": self.is_bona_fide,
                "tracked_id": self.tracked_face_id,
            }] if self.face_detected else [],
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
        self.detector = FaceDetector(str(det_weights), conf_threshold=0.45, device="cpu")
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

        # Multi-Frame Face Tracker
        self.face_tracker = MultiFrameFaceTracker()

        # Answer Sheet Detector
        self.answer_sheet_detector = CompositeAnswerSheetDetector() if enable_answer_sheet else None

        # Temporal Behavior Fusion Engine
        self.temporal_engine = ExaminationTemporalFusionEngine() if enable_temporal_fusion else None

        # Enrolled student templates cache: student_id -> (512,) float32
        self.enrolled_templates: Dict[str, np.ndarray] = {}
        print("[UnifiedAI] All AI models and examination fusion layers initialized successfully.")

    def reset_temporal_state(self) -> None:
        """Resets temporal tracker and fusion buffers for a new exam session."""
        self.face_tracker = MultiFrameFaceTracker()
        if self.temporal_engine:
            self.temporal_engine.reset()
        if self.object_detector:
            self.object_detector.reset_temporal()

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
            )

        # 1. Face Detection
        t0 = time.perf_counter()
        dets = self.detector.detect(frame)
        latencies["face_detection_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)

        face_count = len(dets)
        face_detected = (face_count > 0)
        is_absent = (face_count == 0)

        # Multi-Face & Multi-Candidate Classification in Examination View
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

        # Only flag unauthorized multiple faces when unknown person is present or desk collusion
        multiple_faces = (unknown_faces_count > 0 or unexpected_proximity)
        if face_count > 1 and unknown_faces_count == 0 and not unexpected_proximity:
            events.append("GROUP_EXAM_REGISTERED_CANDIDATES")
        elif unexpected_proximity:
            events.append("COLLUSION_PROXIMITY_DETECTED")
        elif unknown_faces_count > 0:
            events.append("UNAUTHORIZED_PERSON_DETECTED")

        primary_face = None
        if face_detected:
            if student_id and student_id in self.enrolled_templates and len(dets) > 1:
                target_emb = self.enrolled_templates[student_id]
                best_match_idx = 0
                best_match_sim = -1.0
                for d_idx, d_face in enumerate(dets):
                    aligned_d = align_face_112(frame, d_face.landmarks)
                    d_emb = self.verification.extract_embedding(aligned_d, input_color_format="BGR")
                    sim_val = float(np.dot(d_emb, target_emb))
                    if sim_val > best_match_sim:
                        best_match_sim = sim_val
                        best_match_idx = d_idx
                primary_face = dets[best_match_idx]
            else:
                primary_face = dets[0]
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
        is_writing_posture = False
        hp_res = None

        if primary_face:
            t0 = time.perf_counter()
            hp_res = self.head_pose.estimate(frame, primary_face.bbox)
            latencies["head_pose_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)

            hp_yaw, hp_pitch, hp_roll = hp_res.yaw, hp_res.pitch, hp_res.roll
            head_dir = hp_res.direction
            is_writing_posture = hp_res.is_writing_posture

            if is_writing_posture:
                events.append("WRITING_POSTURE")
            elif head_dir in ("LEFT", "RIGHT", "UP"):
                events.append(f"HEAD_TURN_{head_dir}")

        # 5. Eye Gaze Estimation (Examination Aware)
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

            if gaze_dir == "ANSWER_SHEET":
                events.append("GAZE_ANSWER_SHEET")
            elif not is_gaze_screen and gaze_dir not in ("UNKNOWN", "ANSWER_SHEET", "LOOKING_DOWN"):
                events.append(f"GAZE_AWAY_{gaze_dir}")

        # 6. Presentation Attack Detection (Liveness)
        liveness_score = 0.5
        spoof_prob = 0.5
        is_bona_fide = True

        effective_simulate_liveness = self.simulate_liveness if simulate_liveness is None else simulate_liveness

        if effective_simulate_liveness:
            liveness_score = 0.95
            spoof_prob = 0.05
            is_bona_fide = True
        elif primary_face:
            t0 = time.perf_counter()
            pad_res = self.anti_spoof.predict(frame, primary_face.bbox)
            latencies["anti_spoof_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)

            liveness_score = pad_res.liveness_score
            spoof_prob = pad_res.spoof_score
            is_bona_fide = pad_res.is_bona_fide

            if not is_bona_fide and pad_res.decision == "SPOOF_SUSPECTED":
                events.append("SPOOF_ATTACK_DETECTED")

        # 7. Object Detection (Person & Phone)
        t0 = time.perf_counter()
        obj_res = self.object_detector.detect(frame)
        latencies["object_detection_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)

        phone_detected = obj_res.mobile_phone_visible
        phone_count = obj_res.phone_count
        phone_boxes = list(obj_res.phone_boxes)

        if obj_res.additional_person_visible:
            events.append("MULTIPLE_PERSONS_VISIBLE")

        # 8. Answer Sheet & Desk Workspace Detection
        paper_detected = False
        paper_conf = 0.0
        paper_bbox = None
        writing_score = 0.0

        if self.answer_sheet_detector:
            t0 = time.perf_counter()
            sheet_res = self.answer_sheet_detector.detect(
                frame,
                face_bbox=primary_bbox,
                head_pitch=hp_pitch,
                gaze_direction=gaze_dir,
            )
            latencies["answer_sheet_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)

            paper_detected = sheet_res.detected
            paper_conf = sheet_res.confidence
            paper_bbox = sheet_res.paper_bbox
            writing_score = sheet_res.writing_posture_score
            if sheet_res.is_writing_posture:
                is_writing_posture = True

        # False-positive reduction: Suppress phone detections that match the detected answer sheet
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

        # 9. Multi-Frame Face Tracking
        tracked_faces = self.face_tracker.update(
            dets,
            frame.shape,
            timestamp_ms=now_ms,
            is_writing_posture=is_writing_posture
        )
        primary_track = next((t for t in tracked_faces if t.is_primary), None)
        tracked_face_id = primary_track.track_id if primary_track else None

        # 10. Temporal Behaviour Fusion (Examination Aware)
        behaviour_state = "NORMAL_SCREEN_READING"
        suspicion_score = 0.0
        telemetry_events: List[ExamObservationTelemetry] = []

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
        else:
            # Fallback suspicion logic without temporal engine
            # CRITICAL RULE: Looking down or writing NEVER adds suspicion!
            if is_absent:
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
        )
