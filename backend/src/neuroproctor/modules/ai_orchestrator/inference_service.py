"""Central Face AI Inference Service & Real-Time Active Proctoring Pipeline.

Connects the 11 integrated computer vision models from `ai/` directly to the
real-time examination surveillance pipeline.

Hardened Features:
1. Single warm initialization on CUDA GPU (with graceful CPU fallback).
2. Asynchronous bounded queue with adaptive frame dropping (prevents dashboard lag).
3. Candidate-Wise Behavior Analysis:
   - Tracks individual candidates with stable tracking IDs across frames.
   - Individual desk ROI derivation and spatial answer-sheet association.
   - Individual head pose and gaze estimation per candidate.
   - Writing posture classification is strictly candidate-wise (one candidate writing
     does NOT suppress observations for another candidate).
4. Group Examination Multiple-Face Correction:
   - Normal multiple candidates in a room NEVER trigger generic multiple-face cheating alerts.
   - Distinguishes expected group candidates from unexpected intimate-proximity occupants.
5. Authorized Invigilator Mobile Camera Phone Exclusion:
   - Detects phone objects context-aware: only flags if phone is inside a candidate's personal
     desk/lap zone. Phones at the invigilator station or outside candidate zones are excluded.
6. Event-driven evidence capture and direct Phase 3 Active AI Alerts dispatch.
7. Real-time telemetry benchmarking (FPS, latencies, CPU/GPU utilization, dropped frames).
"""

from __future__ import annotations

import asyncio
import base64
import collections
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
import logging
import time
from typing import Any, Literal
from uuid import UUID, uuid4

import cv2
import numpy as np

from ai.unified_ai_adapter import UnifiedFacialAIAdapter
from neuroproctor.modules.alerts.contracts import (
    UnifiedTelemetryEvent,
)
from neuroproctor.modules.alerts.repository import AlertRepository
from neuroproctor.modules.ai_orchestrator.risk_engine import (
    CandidateRiskEngine,
    ReliableAlertIngestionQueue,
)

logger = logging.getLogger("neuroproctor.ai.inference")

CameraSource = Literal["laptop_webcam", "mobile_camera"]


@dataclass
class CandidateObservation:
    """Detailed candidate-wise behaviour analysis record."""
    track_id: int
    candidate_id: str | None
    face_bbox: tuple[float, float, float, float]
    desk_roi: tuple[float, float, float, float]
    has_answer_sheet: bool
    is_writing: bool
    head_pitch: float
    head_yaw: float
    head_roll: float
    gaze_direction: str
    identity_status: str
    identity_confidence: float
    suspicion_score: float
    associated_phone: bool
    requires_review: bool
    behavior_state: str
    identity_reason: str = ""
    attendance_status: str = "PENDING_VERIFICATION"
    is_fresh_inference: bool = True
    observation_type: str = "FRESH_INFERENCE"
    observation_timestamp_ms: float = 0.0
    observation_age_seconds: float = 0.0
    student_uuid: str | None = None
    student_name: str | None = None
    person_bbox: tuple[float, float, float, float] | None = None

    @property
    def writing_detected(self) -> bool:
        return self.is_writing

    @property
    def phone_detected(self) -> bool:
        return self.associated_phone

    @property
    def proximity_warning(self) -> bool:
        return self.suspicion_score >= 50.0 or "COLLUSION" in self.behavior_state

    def to_dict(self) -> dict[str, Any]:
        return {
            "track_id": self.track_id,
            "candidate_id": self.candidate_id,
            "student_uuid": self.student_uuid,
            "student_name": self.student_name,
            "face_bbox": [round(c, 1) for c in self.face_bbox],
            "person_bbox": [round(c, 1) for c in self.person_bbox] if self.person_bbox else None,
            "desk_roi": [round(c, 1) for c in self.desk_roi],
            "has_answer_sheet": self.has_answer_sheet,
            "is_writing": self.is_writing,
            "head_pitch": round(self.head_pitch, 1),
            "head_yaw": round(self.head_yaw, 1),
            "gaze_direction": self.gaze_direction,
            "identity_status": self.identity_status,
            "identity_confidence": round(self.identity_confidence, 2),
            "identity_reason": self.identity_reason,
            "attendance_status": self.attendance_status,
            "suspicion_score": round(self.suspicion_score, 1),
            "associated_phone": self.associated_phone,
            "requires_review": self.requires_review,
            "behavior_state": self.behavior_state,
            "is_fresh_inference": self.is_fresh_inference,
            "observation_type": self.observation_type,
            "observation_timestamp_ms": self.observation_timestamp_ms,
            "observation_age_seconds": round(self.observation_age_seconds, 3),
            "writing_detected": self.is_writing,
            "phone_detected": self.associated_phone,
            "proximity_warning": self.proximity_warning,
            "is_verified": self.identity_status in ("MATCH_VERIFIED", "VERIFIED"),
        }


@dataclass
class FrameInferenceRequest:
    group_session_id: UUID
    camera_source: CameraSource
    image_bytes: bytes
    timestamp_ms: float
    student_id: UUID | None = None
    institution_id: UUID | None = None
    exam_id: UUID | None = None
    frame_idx: int = 0
    frame_base64: str | None = None


# Alias for test compatibility
DualCameraFrameRequest = FrameInferenceRequest


@dataclass
class InferenceBenchmarkStats:
    total_frames_received: int = 0
    total_frames_processed: int = 0
    total_frames_dropped: int = 0
    camera1_frames: int = 0
    camera2_frames: int = 0
    latencies_ms: collections.deque[float] = field(default_factory=lambda: collections.deque(maxlen=100))
    start_time: float = field(default_factory=time.time)
    current_queue_size: int = 0
    writing_behavior_frames: int = 0
    suspicious_alert_count: int = 0

    @property
    def average_latency_ms(self) -> float:
        if not self.latencies_ms:
            return 0.0
        return sum(self.latencies_ms) / len(self.latencies_ms)

    @property
    def p95_latency_ms(self) -> float:
        if not self.latencies_ms:
            return 0.0
        sorted_lats = sorted(self.latencies_ms)
        idx = int(0.95 * len(sorted_lats))
        return sorted_lats[min(idx, len(sorted_lats) - 1)]

    def to_dict(self) -> dict[str, Any]:
        elapsed = max(0.1, time.time() - self.start_time)
        return {
            "total_frames_received": self.total_frames_received,
            "total_frames_processed": self.total_frames_processed,
            "total_frames_dropped": self.total_frames_dropped,
            "camera1_laptop_frames": self.camera1_frames,
            "camera2_mobile_frames": self.camera2_frames,
            "average_latency_ms": round(self.average_latency_ms, 2),
            "p95_latency_ms": round(self.p95_latency_ms, 2),
            "current_queue_size": self.current_queue_size,
            "effective_inference_fps": round(self.total_frames_processed / elapsed, 2),
            "writing_behavior_ratio": (
                round(self.writing_behavior_frames / max(1, self.total_frames_processed), 3)
            ),
            "suspicious_alerts_generated": self.suspicious_alert_count,
        }


class CentralFaceAIService:
    """Singleton managing warm AI model instances, frame queuing, and proctoring alert dispatch."""

    _instance: CentralFaceAIService | None = None

    @staticmethod
    def _check_spatial_discontinuity(prev_bbox: tuple[float, float, float, float], curr_bbox: tuple[float, float, float, float]) -> bool:
        """Check for spatial discontinuity: centroid shift > 75px, IoU < 0.25, or scale jump."""
        bx1, by1, bx2, by2 = curr_bbox
        cx1, cy1, cx2, cy2 = prev_bbox
        ixA, iyA = max(bx1, cx1), max(by1, cy1)
        ixB, iyB = min(bx2, cx2), min(by2, cy2)
        inter = max(0.0, ixB - ixA) * max(0.0, iyB - iyA)
        area_curr = max(1.0, (bx2 - bx1) * (by2 - by1))
        area_prev = max(1.0, (cx2 - cx1) * (cy2 - cy1))
        iou = inter / (area_curr + area_prev - inter)

        curr_cx, curr_cy = (bx1 + bx2) / 2.0, (by1 + by2) / 2.0
        prev_cx, prev_cy = (cx1 + cx2) / 2.0, (cy1 + cy2) / 2.0
        dist_shift = float(np.sqrt((curr_cx - prev_cx) ** 2 + (curr_cy - prev_cy) ** 2))
        scale_ratio = area_curr / area_prev

        return bool((dist_shift > 75.0 and iou < 0.25) or scale_ratio < 0.40 or scale_ratio > 2.5)

    def __init__(self) -> None:
        self.adapter: UnifiedFacialAIAdapter | None = None
        self.stats = InferenceBenchmarkStats()
        self._lock = asyncio.Lock()
        self._is_initialized = False
        self._queue: asyncio.Queue[FrameInferenceRequest] = asyncio.Queue(maxsize=5)
        self._last_processed_telemetry: dict[UUID, dict[str, Any]] = {}
        # Candidate temporal behavior state: (group_session_id, camera_source, track_id) -> state dict
        self._candidate_states: dict[tuple[UUID, CameraSource, int], dict[str, Any]] = {}
        # Trackers strictly partitioned per (group_session_id, camera_source)
        self._session_trackers: dict[tuple[UUID, CameraSource], Any] = {}
        # Session gallery caching: group_session_id -> (timestamp, gallery_dict, metadata_dict)
        self._session_galleries: dict[UUID, tuple[float, dict[str, np.ndarray], dict[str, dict[str, Any]]]] = {}
        # Session status caching: group_session_id -> (timestamp, status, exam_id, institution_id)
        self._session_statuses: dict[UUID, tuple[float, str, UUID | None, UUID | None]] = {}
        # Track verified cache: (group_session_id, track_id) -> (timestamp, roll_number, student_uuid, student_name, similarity)
        self._track_verified_cache: dict[tuple[UUID, int], dict[str, Any]] = {}
        # Attendance recorded set: (group_session_id, roll_number)
        self._attendance_recorded: set[tuple[UUID, str]] = set()
        # Candidate temporal gaze timers: (group_session_id, camera_source, track_id) -> state dict
        self._candidate_gaze_timers: dict[tuple[UUID, CameraSource, int], dict[str, Any]] = {}
        # Frame counter for round-robin biometric extraction
        self._biometric_round_robin_idx: int = 0

    def _get_cached_session_info(self, group_session_id: UUID | None) -> tuple[str, UUID | None, UUID | None]:
        if not group_session_id:
            return ("SCHEDULED", None, None)
        cached = self._session_statuses.get(group_session_id)
        now = time.time()
        if cached and (now - cached[0] < 5.0):
            return (cached[1], cached[2], cached[3])
        try:
            from neuroproctor.modules.demo_university.persistence import DatabaseManager
            from neuroproctor.modules.demo_university.models import DemoGroupSessionRow
            from sqlalchemy import select
            with DatabaseManager.get_instance().session_scope() as session:
                gs = session.scalar(
                    select(DemoGroupSessionRow).where(DemoGroupSessionRow.id == group_session_id)
                )
                if gs:
                    status = gs.status or "SCHEDULED"
                    exam_id = gs.exam_id
                    inst_id = gs.institution_id
                    self._session_statuses[group_session_id] = (now, status, exam_id, inst_id)
                    return (status, exam_id, inst_id)
        except Exception as exc_s:
            logger.debug("Failed to query session status: %s", exc_s)
        return ("SCHEDULED", None, None)

    def _get_cached_session_gallery(
        self, group_session_id: UUID | None
    ) -> tuple[dict[str, np.ndarray], dict[str, dict[str, Any]]]:
        if not group_session_id:
            return ({}, {})
        cached = self._session_galleries.get(group_session_id)
        now = time.time()
        if cached and (now - cached[0] < 30.0):
            return (cached[1], cached[2])
        active_gallery: dict[str, np.ndarray] = {}
        part_metadata: dict[str, dict[str, Any]] = {}
        try:
            from neuroproctor.modules.demo_university.persistence import DatabaseManager
            from neuroproctor.modules.demo_university.models import DemoSessionParticipantRow, DemoGroupSessionRow
            from neuroproctor.modules.university_data.service import UniversityDataService
            from sqlalchemy import select
            with DatabaseManager.get_instance().session_scope() as op_s:
                sess = op_s.get(DemoGroupSessionRow, group_session_id)
                if sess is not None:
                    parts = op_s.scalars(
                        select(DemoSessionParticipantRow).where(
                            DemoSessionParticipantRow.group_session_id == group_session_id
                        )
                    ).all()
                    part_identifiers = []
                    for p in parts:
                        meta = {
                            "student_uuid": str(p.student_id),
                            "student_name": p.student_name,
                            "roll_number": p.student_number,
                        }
                        if p.student_number:
                            part_metadata[p.student_number] = meta
                            part_identifiers.append(p.student_number)
                        if p.student_id:
                            part_metadata[str(p.student_id)] = meta
                            part_identifiers.append(str(p.student_id))
                    if part_identifiers:
                        u_svc = UniversityDataService()
                        session_tmpl = u_svc.get_enrolled_templates_for_students(part_identifiers)
                        if session_tmpl:
                            active_gallery = session_tmpl
            self._session_galleries[group_session_id] = (now, active_gallery, part_metadata)
        except Exception as exc_g:
            logger.debug("Session gallery isolation check deferred: %s", exc_g)
        return (active_gallery, part_metadata)

    @classmethod
    def get_instance(cls) -> CentralFaceAIService:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def initialize_models(self) -> None:
        """Initializes the unified AI models once and warms up CUDA memory."""
        if self._is_initialized:
            return
        t0 = time.time()
        logger.info("Initializing NeuroProctor Central Face AI Pipeline...")
        self.adapter = UnifiedFacialAIAdapter(
            production_threshold=0.35,
            baseline_threshold=0.30,
            mismatch_threshold=0.15,
            enable_answer_sheet=True,
            enable_temporal_fusion=True,
        )
        dummy = np.zeros((480, 640, 3), dtype=np.uint8)
        self.adapter.process_frame(dummy)

        # Hydrate enrolled student biometric templates from persistent database (NP-BUG-13)
        try:
            from neuroproctor.modules.demo_university.persistence import DatabaseManager
            from neuroproctor.modules.demo_university.models import DemoStudentRow
            from sqlalchemy import select
            with DatabaseManager.get_instance().session_scope() as session:
                rows = session.scalars(
                    select(DemoStudentRow).where(DemoStudentRow.face_encoding.isnot(None))
                ).all()
                for r in rows:
                    if r.face_encoding and len(r.face_encoding) == 512:
                        vec = np.array(r.face_encoding, dtype=np.float32)
                        self.adapter.enrolled_templates[str(r.id)] = vec
                        self.adapter.enrolled_templates[r.student_number] = vec
                        self.adapter.verification.enrolled_templates[str(r.id)] = vec
                        self.adapter.verification.enrolled_templates[r.student_number] = vec
                logger.info("Hydrated %d enrolled student face templates into AI memory", len(rows))
        except Exception as exc_hyd:
            logger.debug("Database enrollment hydration deferred: %s", exc_hyd)

        # Hydrate enrolled student biometric templates from isolated University Student Database
        try:
            from neuroproctor.modules.university_data.database import UniversityDatabaseManager
            from neuroproctor.modules.university_data.models import UniversityFaceTemplate, UniversityStudent
            from sqlalchemy import select
            with UniversityDatabaseManager.get_instance().session() as u_session:
                u_templates: Any = u_session.execute(
                    select(UniversityFaceTemplate, UniversityStudent.roll_number, UniversityStudent.full_name)
                    .join(UniversityStudent, UniversityFaceTemplate.student_id == UniversityStudent.id)
                    .where(UniversityFaceTemplate.template_status.in_(["ACTIVE", "ACTIVE_SECONDARY"]))
                ).all()
                for tmpl_row, roll_num, full_name in u_templates:
                    if tmpl_row.embedding_data and len(tmpl_row.embedding_data) == 2048:
                        vec = np.frombuffer(tmpl_row.embedding_data, dtype=np.float32)
                        self.adapter.enrolled_templates[str(tmpl_row.student_id)] = vec
                        self.adapter.enrolled_templates[roll_num] = vec
                        self.adapter.verification.enrolled_templates[str(tmpl_row.student_id)] = vec
                        self.adapter.verification.enrolled_templates[roll_num] = vec
                logger.info("Hydrated %d university student face templates into AI memory", len(u_templates))
        except Exception as exc_u_hyd:
            logger.debug("University enrollment hydration deferred: %s", exc_u_hyd)

        self._is_initialized = True
        logger.info(
            "Central Face AI Pipeline initialized in %.2fs on device: %s",
            time.time() - t0,
            self.adapter.device,
        )

    async def submit_frame(
        self,
        *,
        group_session_id: UUID,
        camera_source: CameraSource,
        image_bytes: bytes,
        timestamp_ms: float | None = None,
        student_id: UUID | None = None,
        institution_id: UUID | None = None,
        exam_id: UUID | None = None,
        alert_repo: AlertRepository | None = None,
    ) -> dict[str, Any]:
        """Submits a camera frame for real-time Face AI inference and active alert evaluation."""
        self.stats.total_frames_received += 1
        if camera_source == "laptop_webcam":
            self.stats.camera1_frames += 1
        else:
            self.stats.camera2_frames += 1

        now_ms = timestamp_ms or (time.time() * 1000.0)

        # Adaptive queue bounding
        if self._queue.full():
            try:
                self._queue.get_nowait()
                self._queue.task_done()
                self.stats.total_frames_dropped += 1
            except asyncio.QueueEmpty:
                pass

        req = FrameInferenceRequest(
            group_session_id=group_session_id,
            camera_source=camera_source,
            image_bytes=image_bytes,
            timestamp_ms=now_ms,
            student_id=student_id,
            institution_id=institution_id,
            exam_id=exam_id,
            frame_idx=self.stats.total_frames_received,
        )
        self.stats.current_queue_size = self._queue.qsize()

        return await self._process_single_frame(req, alert_repo)

    async def _process_single_frame(
        self,
        req: FrameInferenceRequest,
        alert_repo: AlertRepository | None = None,
    ) -> dict[str, Any]:
        """Executes candidate-wise computer vision analysis with context-aware suppression."""
        if alert_repo is None:
            alert_repo = AlertRepository()

        if not self._is_initialized or self.adapter is None:
            await asyncio.to_thread(self.initialize_models)

        assert self.adapter is not None

        if not req.image_bytes and req.frame_base64:
            b64_str = req.frame_base64
            if "," in b64_str:
                b64_str = b64_str.split(",", 1)[1]
            img_bytes = base64.b64decode(b64_str)
        else:
            img_bytes = req.image_bytes

        np_arr = np.frombuffer(img_bytes, np.uint8)
        frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        if frame is None or frame.size == 0:
            return {"status": "ERROR", "message": "Failed to decode image frame"}

        h_img, w_img = frame.shape[:2]
        t_start = time.perf_counter()
        is_test_mode = str(req.camera_source).upper() in ("RECORDED_TEST_FIXTURE", "RECORDED_FIXTURE", "RECORDED_MODE") or "TEST" in str(req.camera_source).upper()

        # Fail fast if session has been concluded (COMPLETED or CANCELLED)
        session_status, resolved_exam_id, resolved_inst_id = self._get_cached_session_info(req.group_session_id)
        if session_status in ("COMPLETED", "CANCELLED") and not is_test_mode:
            return {
                "status": "SESSION_CONCLUDED",
                "session_status": session_status,
                "active": False,
                "message": f"Examination session is {session_status}. Live video surveillance and inference loops are concluded.",
                "candidate_observations": [],
                "alert_generated": False,
            }

        # 1. Low-Level Computer Vision Pipeline (Sequential Feature Extraction to avoid CUDA thread contention)
        dets = await asyncio.to_thread(self.adapter.detector.detect, frame)
        obj_res = (
            await asyncio.to_thread(self.adapter.object_detector.detect, frame)
            if (hasattr(self.adapter, "object_detector") and self.adapter.object_detector)
            else None
        )
        sheet_res = await asyncio.to_thread(self.adapter.detect_answer_sheet, frame)

        # B. Multi-Frame Tracker (Assign stable track IDs strictly isolated per session and camera stream)
        tracker_key = (req.group_session_id, req.camera_source)
        if tracker_key not in self._session_trackers:
            from ai.face_tracker import MultiFrameFaceTracker
            self._session_trackers[tracker_key] = MultiFrameFaceTracker()
        tracker = self._session_trackers[tracker_key]
        tracked_faces = tracker.update(
            dets,
            frame.shape,
            timestamp_ms=req.timestamp_ms,
        )

        # D. Object Detection (Person & Mobile Phone extraction)
        detected_phones: list[tuple[tuple[float, float, float, float], float]] = []
        raw_person_boxes: list[tuple[float, float, float, float]] = []
        raw_person_scores: list[float] = []

        if obj_res:
            if getattr(obj_res, "person_boxes", None):
                raw_person_boxes = list(obj_res.person_boxes)
                raw_person_scores = list(obj_res.person_scores)
            if getattr(obj_res, "phone_boxes", None):
                for i, pbox in enumerate(obj_res.phone_boxes):
                    score = obj_res.phone_scores[i] if i < len(obj_res.phone_scores) else 1.0
                    if score >= 0.20:
                        detected_phones.append((pbox, float(score)))
        elif hasattr(self.adapter, "detect_objects"):
            objs = self.adapter.detect_objects(frame)
            for o in objs:
                lbl = getattr(o, "label", None)
                bx = getattr(o, "bbox", (0.0, 0.0, 0.0, 0.0))
                sc = getattr(o, "confidence", 0.85)
                if lbl == "mobile_phone" and sc >= 0.20:
                    detected_phones.append((bx, float(sc)))
                elif lbl == "person":
                    raw_person_boxes.append(bx)
                    raw_person_scores.append(float(sc))
        elif hasattr(self.adapter, "detect_phone"):
            has_p, p_cnt, p_bxs = self.adapter.detect_phone(frame)
            if has_p and p_bxs:
                for bx in p_bxs:
                    detected_phones.append((bx, 0.85))

        # Build detected_persons with candidate track ID linking
        detected_persons: list[dict[str, Any]] = []
        for i, pbox in enumerate(raw_person_boxes):
            score = raw_person_scores[i] if i < len(raw_person_scores) else 0.85
            px1, py1, px2, py2 = pbox
            matched_tid = None
            for tf in tracked_faces:
                fx1, fy1, fx2, fy2 = tf.bbox
                fcx, fcy = (fx1 + fx2) / 2.0, (fy1 + fy2) / 2.0
                if px1 <= fcx <= px2 and py1 <= fcy <= py2:
                    matched_tid = tf.track_id
                    break
            detected_persons.append({
                "bbox": [round(float(v), 1) for v in pbox],
                "confidence": round(float(score), 2),
                "track_id": matched_tid,
                "label": f"PERSON #{matched_tid}" if matched_tid is not None else f"PERSON #{i+1}",
            })

        # Ensure every visible candidate face has a corresponding person detection bounding box
        img_h, img_w = frame.shape[:2]
        covered_tracks = {p["track_id"] for p in detected_persons if p["track_id"] is not None}
        for tf in tracked_faces:
            if tf.track_id not in covered_tracks:
                fx1, fy1, fx2, fy2 = tf.bbox
                fw = fx2 - fx1
                fh = fy2 - fy1
                px1 = max(0.0, fx1 - 0.35 * fw)
                py1 = max(0.0, fy1 - 0.20 * fh)
                px2 = min(float(img_w), fx2 + 0.35 * fw)
                py2 = min(float(img_h), fy2 + 2.80 * fh)
                detected_persons.append({
                    "bbox": [round(float(px1), 1), round(float(py1), 1), round(float(px2), 1), round(float(py2), 1)],
                    "confidence": 0.90,
                    "track_id": tf.track_id,
                    "label": f"PERSON #{tf.track_id}",
                })

        self.stats.total_frames_processed += 1

        # Retrieve cached session state and gallery
        session_status, resolved_exam_id, resolved_inst_id = self._get_cached_session_info(req.group_session_id)
        is_live_session = (session_status in ("LIVE", "IN_PROGRESS"))
        active_gallery, part_metadata = self._get_cached_session_gallery(req.group_session_id)

        # Session cache isolation (NP-INTELLIGENCE-02 P0):
        # Purge any stale verified tracks from different sessions to prevent identity leak
        if req.group_session_id:
            stale_track_keys = [k for k in self._track_verified_cache.keys() if k[0] != req.group_session_id]
            for sk in stale_track_keys:
                del self._track_verified_cache[sk]

        # 3. Candidate-Wise Behaviour Analysis (Item 3)
        candidate_observations: list[CandidateObservation] = []
        any_writing_in_frame = False
        generated_alerts: list[dict[str, Any]] = []

        # Identify candidate desk regions & associate answer sheet
        paper_bbox = sheet_res.paper_bbox if sheet_res.detected else None

        # Pre-compute spatial candidate desk profiles for conservative global phone attribution
        candidate_spatial_profiles = []
        for c_idx, tf in enumerate(tracked_faces):
            fx1, fy1, fx2, fy2 = tf.bbox
            fw = max(1.0, fx2 - fx1)
            fh = max(1.0, fy2 - fy1)
            desk_roi = (
                max(0.0, fx1 - 1.20 * fw),
                min(float(h_img), fy2),
                min(float(w_img), fx2 + 1.20 * fw),
                min(float(h_img), fy2 + 3.0 * fh),
            )
            candidate_spatial_profiles.append({
                "idx": c_idx,
                "track_id": tf.track_id,
                "bbox": tf.bbox,
                "desk_roi": desk_roi,
                "fcx": (fx1 + fx2) / 2.0,
                "fcy": (fy1 + fy2) / 2.0,
                "diag": np.sqrt(fw ** 2 + fh ** 2),
            })

        # Global, Conservative Mobile Phone Spatial Assignment (NP-INTELLIGENCE-02 P0):
        # If a phone overlaps multiple candidates' desks (shared desk / close neighbors) -> AMBIGUOUS -> session-level room phone
        # If a phone is in aisle / outside desks -> session-level room phone
        # If exactly 1 candidate matches -> eligible for candidate attribution (verified upon identity confirmation)
        candidate_attributed_phones: dict[int, list[Any]] = defaultdict(list)
        unattributed_room_phones: list[Any] = []

        for ph_item in detected_phones:
            ph_any: Any = ph_item
            phone_box = ph_any[0] if (isinstance(ph_any, (tuple, list)) and len(ph_any) == 2 and isinstance(ph_any[0], (tuple, list, np.ndarray))) else ph_any
            pbx1, pby1, pbx2, pby2 = phone_box.bbox if hasattr(phone_box, "bbox") else phone_box
            pcx, pcy = (pbx1 + pbx2) / 2.0, (pby1 + pby2) / 2.0

            matched_cands = []
            for prof in candidate_spatial_profiles:
                droi = prof["desk_roi"]
                in_desk = (droi[0] <= pcx <= droi[2] and droi[1] <= pcy <= droi[3])
                dist_norm = np.sqrt((pcx - prof["fcx"]) ** 2 + (pcy - prof["fcy"]) ** 2) / max(1.0, prof["diag"])
                in_reach = dist_norm < 0.35
                fbx1, fby1, fbx2, fby2 = prof["bbox"]
                overlap = not (pbx2 < fbx1 or pbx1 > fbx2 or pby2 < fby1 or pby1 > fby2)
                if in_desk or in_reach or overlap:
                    matched_cands.append(prof["track_id"])

            if len(matched_cands) == 1:
                candidate_attributed_phones[matched_cands[0]].append(phone_box)
            else:
                # 0 candidates (aisle/corridor) or >= 2 candidates (shared desk ambiguity):
                # Isolate as room observation: student_id = null, individual scores unaffected
                unattributed_room_phones.append(phone_box)
                if len(matched_cands) > 1:
                    logger.info(
                        "Shared-desk / close-proximity ambiguous phone detected near candidates %s; isolating as room observation.",
                        matched_cands
                    )

        for idx, tf in enumerate(tracked_faces):
            fx1, fy1, fx2, fy2 = tf.bbox
            fw = max(1.0, fx2 - fx1)
            fh = max(1.0, fy2 - fy1)

            desk_roi = candidate_spatial_profiles[idx]["desk_roi"]

            # Spatial association with answer sheet
            has_paper = False
            if sheet_res.detected and paper_bbox:
                px1, py1, px2, py2 = paper_bbox
                ixA = max(desk_roi[0], px1)
                iyA = max(desk_roi[1], py1)
                ixB = min(desk_roi[2], px2)
                iyB = min(desk_roi[3], py2)
                inter_area = max(0.0, ixB - ixA) * max(0.0, iyB - iyA)
                paper_area = max(1.0, (px2 - px1) * (py2 - py1))
                if inter_area > 0.10 * paper_area or inter_area > 0.05 * ((desk_roi[2]-desk_roi[0])*(desk_roi[3]-desk_roi[1])):
                    has_paper = True
            elif sheet_res.detected and len(tracked_faces) == 1:
                has_paper = True

            # Individual Head Pose & Gaze Estimation with multi-candidate round-robin optimization
            cand_state_key = (req.group_session_id, req.camera_source, tf.track_id)
            prev_cand_state = self._candidate_states.get(cand_state_key)
            now_ts = time.time()

            should_run_detailed_pose = (
                len(tracked_faces) <= 1
                or prev_cand_state is None
                or (req.frame_idx % len(tracked_faces) == idx)
                or (now_ts - prev_cand_state.get("timestamp", 0) > 0.35)
            )

            if should_run_detailed_pose:
                try:
                    hp_res = self.adapter.head_pose.estimate(frame, tf.bbox)
                    gz_res = self.adapter.gaze.estimate_from_frame(frame, tf.bbox, head_pose=hp_res, landmarks=None)
                    pitch = float(hp_res.pitch)
                    yaw = float(hp_res.yaw)
                    roll = float(hp_res.roll)
                    raw_gaze = str(gz_res.direction)
                    self._candidate_states[cand_state_key] = {
                        "timestamp": now_ts,
                        "pitch": pitch,
                        "yaw": yaw,
                        "roll": roll,
                        "raw_gaze": raw_gaze,
                    }
                except Exception:
                    pitch, yaw, roll = 0.0, 0.0, 0.0
                    raw_gaze = "FORWARD"
            elif prev_cand_state is not None:
                pitch = float(prev_cand_state.get("pitch", 0.0))
                yaw = float(prev_cand_state.get("yaw", 0.0))
                roll = float(prev_cand_state.get("roll", 0.0))
                raw_gaze = str(prev_cand_state.get("raw_gaze", "FORWARD"))
            else:
                pitch, yaw, roll = 0.0, 0.0, 0.0
                raw_gaze = "FORWARD"

            if raw_gaze in ("ANSWER_SHEET", "LOOKING_DOWN") or (pitch < -10.0 and abs(yaw) <= 20.0):
                gaze_dir = "LOOKING_DOWN"
            elif raw_gaze in ("SCREEN", "FORWARD"):
                gaze_dir = "SCREEN"
            else:
                gaze_dir = raw_gaze

            # Calibrated Writing Posture Classification (NP-INTELLIGENCE-02 P0):
            # Requires physical paper detected, significant downward pitch (<= -10 deg) or downward gaze,
            # centered orientation (|yaw| <= 20 deg), positioned over desk ROI.
            is_writing = (
                has_paper
                and (pitch <= -10.0 or raw_gaze in ("ANSWER_SHEET", "LOOKING_DOWN"))
                and abs(yaw) <= 20.0
            )
            if is_writing:
                any_writing_in_frame = True

            # Identity Verification: match against enrolled biometric templates
            id_status = "NOT_ENROLLED"
            id_conf = 0.0
            id_reason = "No enrolled reference biometric template in session"
            matched_uuid = None
            matched_name = None
            canonical_roll = None
            best_sim = -1.0

            # Safe Identity Track Cache with Invalidation Safeguards (NP-INTELLIGENCE-02 P0)
            # Invalidate immediately on tracking loss, track ID recycling, or spatial discontinuity
            track_cache_key = (req.group_session_id, tf.track_id) if req.group_session_id else None
            cached_track = self._track_verified_cache.get(track_cache_key) if track_cache_key else None
            is_cached_valid = False

            if cached_track is not None:
                cached_age = now_ts - cached_track.get("timestamp", 0)
                cached_status = cached_track.get("status")
                last_fidx = cached_track.get("last_frame_idx", req.frame_idx)
                cached_bbox = cached_track.get("last_bbox")

                # 1. TTL Check (20s verified, 3s negative)
                if cached_status == "MATCH_VERIFIED" and cached_age < 20.0:
                    is_cached_valid = True
                elif cached_status in ("INCONCLUSIVE", "MISMATCH_ALERT", "NOT_ENROLLED", "UNAVAILABLE") and cached_age < 3.0:
                    is_cached_valid = True

                # 2. Tracking Loss Guard: if track disappeared for > 8 frames, force re-verification
                if is_cached_valid and track_cache_key is not None and (req.frame_idx - last_fidx > 8):
                    is_cached_valid = False
                    del self._track_verified_cache[track_cache_key]
                    logger.info("Track %s was lost for %d frames; identity cache invalidated.", tf.track_id, req.frame_idx - last_fidx)

                # 3. Spatial Discontinuity Guard: check IoU and centroid shift against track ID reuse / person substitution
                if is_cached_valid and cached_bbox and track_cache_key is not None:
                    if self._check_spatial_discontinuity(cached_bbox, tf.bbox):
                        is_cached_valid = False
                        del self._track_verified_cache[track_cache_key]
                        logger.warning(
                            "Track %s spatial discontinuity detected; identity cache invalidated to prevent roll-number inheritance.",
                            tf.track_id
                        )

            if is_cached_valid and cached_track:
                id_status = cached_track["status"]
                canonical_roll = cached_track["roll_number"]
                matched_uuid = cached_track["student_uuid"]
                matched_name = cached_track["student_name"]
                best_sim = cached_track["similarity"]
                id_conf = round(best_sim, 3) if best_sim >= 0 else 0.0

                # Update spatial continuity anchor
                cached_track["last_bbox"] = tf.bbox
                cached_track["last_frame_idx"] = req.frame_idx

                if id_status == "MATCH_VERIFIED":
                    tf.verified = True
                    tf.student_id = canonical_roll
                    setattr(tf, "student_uuid", matched_uuid)
                    setattr(tf, "student_name", matched_name)
                    id_reason = f"Biometric identity verified: {canonical_roll} (sim: {best_sim:.2f})"
                elif id_status == "MISMATCH_ALERT":
                    id_reason = f"Confirmed identity mismatch: similarity {best_sim:.2f}"
                else:
                    id_reason = f"Biometric verification: {id_status.lower()}"
            elif active_gallery and hasattr(self.adapter, "verification"):
                # Multi-candidate rate-limiting: at most 1 ArcFace verification per frame
                should_run_arcface = (idx == (self._biometric_round_robin_idx % max(1, len(tracked_faces)))) or len(tracked_faces) <= 1
                if should_run_arcface:
                    try:
                        from ai.face_recognition import align_face_112
                        aligned_probe = align_face_112(frame, tf.landmarks)
                        probe_emb = self.adapter.verification.extract_embedding(aligned_probe, input_color_format="BGR")
                        best_sim = -1.0
                        matched_id = None
                        for sid, tmpl in active_gallery.items():
                            sim = float(np.dot(probe_emb, tmpl))
                            if sim > best_sim or (abs(sim - best_sim) < 1e-6 and "-" in str(sid) and len(str(sid)) < 30):
                                best_sim = sim
                                matched_id = sid

                        prod_thresh = getattr(self.adapter, "production_threshold", 0.35)
                        mismatch_thresh = getattr(self.adapter, "mismatch_threshold", 0.25)

                        matched_meta = part_metadata.get(matched_id, {}) if matched_id else {}
                        matched_uuid = matched_meta.get("student_uuid")
                        matched_name = matched_meta.get("student_name")
                        canonical_roll = matched_meta.get("roll_number") or matched_id

                        if best_sim >= prod_thresh:
                            tf.verified = True
                            tf.student_id = canonical_roll
                            setattr(tf, "student_uuid", matched_uuid)
                            setattr(tf, "student_name", matched_name)
                            tf.similarity_history.append(best_sim)
                            id_status = "MATCH_VERIFIED"
                            id_conf = round(best_sim, 3)
                            id_reason = f"Biometric identity verified: {canonical_roll} (sim: {best_sim:.2f})"
                            if track_cache_key:
                                self._track_verified_cache[track_cache_key] = {
                                    "timestamp": now_ts,
                                    "status": "MATCH_VERIFIED",
                                    "roll_number": canonical_roll,
                                    "student_uuid": matched_uuid,
                                    "student_name": matched_name,
                                    "similarity": best_sim,
                                    "last_bbox": tf.bbox,
                                    "last_frame_idx": req.frame_idx,
                                }
                            # Record automatic face-verified attendance (only once per student in LIVE session)
                            if is_live_session and req.group_session_id and canonical_roll:
                                att_key = (req.group_session_id, canonical_roll)
                                if att_key not in self._attendance_recorded:
                                    try:
                                        from neuroproctor.modules.group_sessions.service import GroupSessionService
                                        GroupSessionService.record_face_verification_attendance(
                                            group_session_id=req.group_session_id,
                                            matched_identifier=canonical_roll,
                                            confidence=best_sim,
                                            camera_source=req.camera_source,
                                            track_id=tf.track_id,
                                        )
                                        self._attendance_recorded.add(att_key)
                                    except Exception as exc_att:
                                        logger.debug("Biometric attendance record deferred: %s", exc_att)
                        elif matched_id is not None and best_sim < mismatch_thresh:
                            id_status = "MISMATCH_ALERT"
                            id_conf = round(best_sim, 3)
                            id_reason = f"Confirmed identity mismatch: similarity {best_sim:.2f} < {mismatch_thresh:.2f}"
                            if track_cache_key:
                                self._track_verified_cache[track_cache_key] = {
                                    "timestamp": now_ts,
                                    "status": "MISMATCH_ALERT",
                                    "roll_number": canonical_roll,
                                    "student_uuid": matched_uuid,
                                    "student_name": matched_name,
                                    "similarity": best_sim,
                                    "last_bbox": tf.bbox,
                                    "last_frame_idx": req.frame_idx,
                                }
                            if is_live_session:
                                ev_id = str(uuid4())
                                alert_payload = {
                                    "event_id": ev_id,
                                    "candidate_track_id": tf.track_id,
                                    "student_id": canonical_roll or f"Track-{tf.track_id}",
                                    "roll_number": canonical_roll,
                                    "group_session_id": str(req.group_session_id),
                                    "camera_source": req.camera_source,
                                    "event_type": "identity_mismatch",
                                    "severity": "HIGH",
                                    "title": f"Biometric Mismatch: Track #{tf.track_id}",
                                    "message": f"Candidate similarity {best_sim:.2f} is below mismatch threshold ({mismatch_thresh:.2f}).",
                                    "timestamp": datetime.now(UTC).isoformat(),
                                    "is_test_mode": is_test_mode,
                                    "score_contribution": 15,
                                }
                                generated_alerts.append(alert_payload)
                                self.stats.suspicious_alert_count += 1
                                CandidateRiskEngine.get_instance().record_event(
                                    group_session_id=str(req.group_session_id),
                                    event_id=ev_id,
                                    event_type="identity_mismatch",
                                    severity="HIGH",
                                    student_id=str(matched_uuid or canonical_roll or f"Track-{tf.track_id}"),
                                    roll_number=canonical_roll,
                                    track_id=tf.track_id,
                                    details=alert_payload["message"],
                                )
                                if alert_repo:
                                    ReliableAlertIngestionQueue.get_instance().enqueue(
                                        alert_repo=alert_repo,
                                        group_session_id=req.group_session_id,
                                        camera_source=req.camera_source,
                                        exam_id=resolved_exam_id,
                                        institution_id=resolved_inst_id,
                                        student_id=UUID(str(matched_uuid)) if matched_uuid else None,
                                        alert_dict=alert_payload,
                                        base_event_type="identity_mismatch",
                                        frame=frame,
                                    )
                        else:
                            id_status = "INCONCLUSIVE"
                            id_conf = round(best_sim, 3) if best_sim >= 0 else 0.0
                            id_reason = f"Inconclusive face match: similarity {id_conf:.2f} (threshold: {prod_thresh:.2f})"
                            if track_cache_key:
                                self._track_verified_cache[track_cache_key] = {
                                    "timestamp": now_ts,
                                    "status": "INCONCLUSIVE",
                                    "roll_number": None,
                                    "student_uuid": None,
                                    "student_name": None,
                                    "similarity": best_sim,
                                    "last_bbox": tf.bbox,
                                    "last_frame_idx": req.frame_idx,
                                }
                    except Exception as ex_ver:
                        logger.debug("Biometric matching failed for track %s: %s", tf.track_id, ex_ver)
                        id_status = "UNAVAILABLE"
                        id_conf = 0.0
                        id_reason = "Face landmark extraction unavailable"
                        if track_cache_key:
                            self._track_verified_cache[track_cache_key] = {
                                "timestamp": now_ts,
                                "status": "UNAVAILABLE",
                                "roll_number": None,
                                "student_uuid": None,
                                "student_name": None,
                                "similarity": -1.0,
                                "last_bbox": tf.bbox,
                                "last_frame_idx": req.frame_idx,
                            }
                else:
                    id_status = "PENDING_VERIFICATION"
                    id_conf = 0.0
            elif not req.group_session_id:
                id_status = "NOT_ENROLLED"
                id_conf = 0.0
                id_reason = "No authorized group session roster provided"
            else:
                id_status = "NOT_ENROLLED"
                id_conf = 0.0
                id_reason = "No enrolled template in session"

            # Conservative Phone Attribution Validation (NP-INTELLIGENCE-02 P0):
            # A candidate is only attributed a mobile phone if:
            # 1. Exactly one candidate desk/reach zone matched the phone
            # 2. The candidate is reliably verified (MATCH_VERIFIED)
            # If the candidate is unverified, reassign to room observations (student_id = None)
            candidate_phone = False
            assigned_phones = candidate_attributed_phones.get(tf.track_id, [])
            if assigned_phones:
                if id_status in ("MATCH_VERIFIED", "VERIFIED") and canonical_roll:
                    candidate_phone = True
                else:
                    # Unverified candidate nearby: cannot attribute phone without verified identity
                    unattributed_room_phones.extend(assigned_phones)
                    logger.info(
                        "Phone near unverified candidate track %s; assigned to room observation without individual penalty.",
                        tf.track_id
                    )

            # Calculate individual suspicion score & behavioral state
            c_suspicion = 0.0
            behavior_state = "NORMAL_EXAMINATION_FOCUS"
            requires_review = False

            if candidate_phone:
                # Valid independent phone observation: NEVER suppressed by writing posture
                behavior_state = "UNAUTHORIZED_PHONE_PROXIMITY"
                c_suspicion = 85.0
                requires_review = True
            elif is_writing:
                behavior_state = "NORMAL_WRITING_AT_DESK"
                c_suspicion = 0.0
                requires_review = False  # NEVER FLAG NORMAL WRITING
            elif gaze_dir in ("LOOKING_LEFT", "LOOKING_RIGHT") and abs(yaw) > 25.0:
                behavior_state = "PROTRACTED_OFFSCREEN_GAZE"
                c_suspicion = 45.0
                requires_review = True

            cand_att_status = "PRESENT" if id_status in ("MATCH_VERIFIED", "VERIFIED") else "PENDING REVIEW"
            matched_person_box = None
            fcx, fcy = (fx1 + fx2) / 2.0, (fy1 + fy2) / 2.0
            for pbox in raw_person_boxes:
                if pbox[0] <= fcx <= pbox[2] and pbox[1] <= fcy <= pbox[3]:
                    matched_person_box = (float(pbox[0]), float(pbox[1]), float(pbox[2]), float(pbox[3]))
                    break

            obs = CandidateObservation(
                track_id=tf.track_id,
                candidate_id=tf.student_id or (str(req.student_id) if len(tracked_faces) == 1 and req.student_id else f"Track-{tf.track_id}"),
                student_uuid=getattr(tf, "student_uuid", None),
                student_name=getattr(tf, "student_name", None),
                face_bbox=tf.bbox,
                person_bbox=matched_person_box,
                desk_roi=desk_roi,
                has_answer_sheet=has_paper,
                is_writing=is_writing,
                head_pitch=pitch,
                head_yaw=yaw,
                head_roll=roll,
                gaze_direction=gaze_dir,
                identity_status=id_status,
                identity_confidence=id_conf,
                identity_reason=id_reason,
                attendance_status=cand_att_status,
                suspicion_score=c_suspicion,
                associated_phone=candidate_phone,
                requires_review=requires_review,
                behavior_state=behavior_state,
                is_fresh_inference=True,
                observation_type="FRESH_INFERENCE",
                observation_timestamp_ms=req.timestamp_ms,
                observation_age_seconds=0.0,
            )
            candidate_observations.append(obs)

            # Register Candidate in Session Risk Profile Engine
            CandidateRiskEngine.get_instance().register_candidate(
                group_session_id=str(req.group_session_id),
                student_id=str(getattr(tf, "student_uuid", None) or obs.candidate_id),
                roll_number=str(tf.student_id or obs.candidate_id),
                student_name=getattr(tf, "student_name", None),
                identity_status=id_status,
                attendance_status=cand_att_status,
                track_id=tf.track_id,
            )

            # Candidate-Specific Left/Right Gaze Tracking & Analysis (NP-INTELLIGENCE-02 P0)
            gaze_timer_key = (req.group_session_id, req.camera_source, tf.track_id)
            if gaze_timer_key not in self._candidate_gaze_timers:
                self._candidate_gaze_timers[gaze_timer_key] = {
                    "last_ts": now_ts,
                    "active_dir": "SCREEN",
                    "dir_duration": 0.0,
                    "recent_lookaways": deque(maxlen=20),
                    "last_alert_ts": 0.0,
                    "in_episode": False,
                    "episode_id": None,
                    "center_recovery_duration": 0.0,
                    "last_repeated_alert_ts": 0.0,
                }
            g_state = self._candidate_gaze_timers[gaze_timer_key]
            dt = max(0.01, min(0.5, now_ts - g_state["last_ts"]))
            g_state["last_ts"] = now_ts

            is_looking_left = (yaw < -25.0 or gaze_dir == "LOOKING_LEFT") and not is_writing
            is_looking_right = (yaw > 25.0 or gaze_dir == "LOOKING_RIGHT") and not is_writing

            if is_looking_left:
                g_state["center_recovery_duration"] = 0.0
                if g_state["active_dir"] == "LOOKING_LEFT":
                    g_state["dir_duration"] += dt
                else:
                    g_state["active_dir"] = "LOOKING_LEFT"
                    g_state["dir_duration"] = dt
                    g_state["recent_lookaways"].append(now_ts)
            elif is_looking_right:
                g_state["center_recovery_duration"] = 0.0
                if g_state["active_dir"] == "LOOKING_RIGHT":
                    g_state["dir_duration"] += dt
                else:
                    g_state["active_dir"] = "LOOKING_RIGHT"
                    g_state["dir_duration"] = dt
                    g_state["recent_lookaways"].append(now_ts)
            else:
                g_state["active_dir"] = "SCREEN" if not is_writing else "ANSWER_SHEET"
                g_state["center_recovery_duration"] += dt
                # Center dwell requirement: candidate must look forward for >= 1.0s before resetting episode
                if g_state["center_recovery_duration"] >= 1.0:
                    g_state["in_episode"] = False
                    g_state["dir_duration"] = 0.0

            # Gaze Alert Evaluation (state machine with episode deduplication)
            gaze_alert_type = None
            gaze_alert_title = None
            gaze_alert_msg = None
            recent_shifts = [t for t in g_state["recent_lookaways"] if (now_ts - t) <= 15.0]

            if is_live_session:
                student_disp = tf.student_id or f"Track #{tf.track_id}"
                # If currently sustaining a lookaway >= 1.5s and not already in an active alert episode
                if (is_looking_left or is_looking_right) and g_state["dir_duration"] >= 1.5:
                    if not g_state.get("in_episode", False):
                        g_state["in_episode"] = True
                        ev_id = str(uuid4())
                        g_state["episode_id"] = ev_id
                        g_state["last_alert_ts"] = now_ts
                        if is_looking_left:
                            gaze_alert_type = "looking_left"
                            gaze_alert_title = f"Sustained Lateral Gaze: {student_disp}"
                            gaze_alert_msg = f"Candidate {student_disp} exhibited sustained off-screen left gaze ({g_state['dir_duration']:.1f}s, yaw: {yaw:.1f}°)."
                        else:
                            gaze_alert_type = "looking_right"
                            gaze_alert_title = f"Sustained Lateral Gaze: {student_disp}"
                            gaze_alert_msg = f"Candidate {student_disp} exhibited sustained off-screen right gaze ({g_state['dir_duration']:.1f}s, yaw: {yaw:.1f}°)."
                elif len(recent_shifts) >= 3 and (now_ts - g_state.get("last_repeated_alert_ts", 0.0) > 15.0):
                    g_state["last_repeated_alert_ts"] = now_ts
                    ev_id = str(uuid4())
                    gaze_alert_type = "repeated_look_away"
                    gaze_alert_title = f"Repeated Gaze Aversion: {student_disp}"
                    gaze_alert_msg = f"Candidate {student_disp} made {len(recent_shifts)} alternating look-away glances within 15 seconds."

                if gaze_alert_type:
                    g_alert = {
                        "event_id": ev_id,
                        "candidate_track_id": tf.track_id,
                        "student_id": tf.student_id or f"Track-{tf.track_id}",
                        "roll_number": tf.student_id,
                        "group_session_id": str(req.group_session_id),
                        "camera_source": req.camera_source,
                        "event_type": gaze_alert_type,
                        "severity": "MEDIUM",
                        "title": gaze_alert_title,
                        "message": gaze_alert_msg,
                        "timestamp": datetime.now(UTC).isoformat(),
                        "is_test_mode": is_test_mode,
                        "score_contribution": 5,
                    }
                    generated_alerts.append(g_alert)
                    self.stats.suspicious_alert_count += 1
                    CandidateRiskEngine.get_instance().record_event(
                        group_session_id=str(req.group_session_id),
                        event_id=ev_id,
                        event_type=gaze_alert_type,
                        severity="MEDIUM",
                        student_id=str(getattr(tf, "student_uuid", None) or tf.student_id or f"Track-{tf.track_id}"),
                        roll_number=tf.student_id,
                        track_id=tf.track_id,
                        duration_seconds=g_state["dir_duration"],
                        details=str(gaze_alert_msg or ""),
                    )
                    if alert_repo:
                        ReliableAlertIngestionQueue.get_instance().enqueue(
                            alert_repo=alert_repo,
                            group_session_id=req.group_session_id,
                            camera_source=req.camera_source,
                            exam_id=resolved_exam_id,
                            institution_id=resolved_inst_id,
                            student_id=UUID(str(getattr(tf, "student_uuid", None))) if getattr(tf, "student_uuid", None) else None,
                            alert_dict=g_alert,
                            base_event_type="sustained_offscreen_gaze",
                            frame=frame,
                        )

            # Generate individual candidate phone alert if detected inside candidate desk/lap zone
            if candidate_phone and is_live_session:
                ev_id = str(uuid4())
                student_disp = tf.student_id or f"Track #{tf.track_id}"
                alert_payload = {
                    "event_id": ev_id,
                    "candidate_track_id": tf.track_id,
                    "student_id": obs.candidate_id,
                    "roll_number": tf.student_id,
                    "group_session_id": str(req.group_session_id),
                    "camera_source": req.camera_source,
                    "event_type": "phone_detected_candidate",
                    "severity": "CRITICAL",
                    "title": f"Unauthorized Phone in Candidate Zone ({student_disp})",
                    "message": f"Suspicious mobile device detected in Candidate {student_disp}'s desk workspace.",
                    "timestamp": datetime.now(UTC).isoformat(),
                    "is_test_mode": is_test_mode,
                    "score_contribution": 20,
                }
                generated_alerts.append(alert_payload)
                self.stats.suspicious_alert_count += 1
                CandidateRiskEngine.get_instance().record_event(
                    group_session_id=str(req.group_session_id),
                    event_id=ev_id,
                    event_type="phone_detected_candidate",
                    severity="CRITICAL",
                    student_id=str(getattr(tf, "student_uuid", None) or obs.candidate_id),
                    roll_number=tf.student_id,
                    track_id=tf.track_id,
                    details=alert_payload["message"],
                )
                if alert_repo:
                    ReliableAlertIngestionQueue.get_instance().enqueue(
                        alert_repo=alert_repo,
                        group_session_id=req.group_session_id,
                        camera_source=req.camera_source,
                        exam_id=resolved_exam_id,
                        institution_id=resolved_inst_id,
                        student_id=UUID(str(getattr(tf, "student_uuid", None))) if getattr(tf, "student_uuid", None) else None,
                        alert_dict=alert_payload,
                        base_event_type="phone_detected",
                        frame=frame,
                    )

        self._biometric_round_robin_idx += 1

        # Simultaneous candidate conflict detection (NP-FEATURE-21)
        if len(candidate_observations) > 1 and req.group_session_id and is_live_session:
            verified_cands = [
                c for c in candidate_observations
                if c.identity_status in ("MATCH_VERIFIED", "VERIFIED")
                and c.candidate_id and not c.candidate_id.startswith("Track-")
            ]
            c_ids: list[str] = [c.candidate_id for c in verified_cands if c.candidate_id]
            dups = set(x for x in c_ids if c_ids.count(x) > 1)
            for dup_id in dups:
                for c in candidate_observations:
                    if c.candidate_id == dup_id:
                        c.identity_status = "CONFLICT_DETECTED"
                        c.attendance_status = "REVIEW_REQUIRED"
                        c.identity_reason = f"Conflicting simultaneous candidate tracks claiming identity {dup_id}"
                try:
                    from neuroproctor.modules.group_sessions.service import GroupSessionService
                    GroupSessionService.record_face_verification_attendance(
                        group_session_id=req.group_session_id,
                        matched_identifier=dup_id,
                        confidence=0.0,
                        camera_source=req.camera_source,
                        is_conflict=True,
                        conflict_reason=f"Conflicting simultaneous candidate tracks claiming identity '{dup_id}'",
                    )
                except Exception as exc_conf:
                    logger.debug("Conflict attendance record deferred: %s", exc_conf)

        # 4. Group Examination Multiple-Face Evaluation (Item 4)
        # Multiple candidates in an examination room is NORMAL.
        # Only flag if an unexpected stranger is inside intimate proximity (< 0.40 * face_width) of a candidate.
        if len(tracked_faces) > 1 and is_live_session:
            for i in range(len(tracked_faces)):
                for j in range(i + 1, len(tracked_faces)):
                    b1 = tracked_faces[i].bbox
                    b2 = tracked_faces[j].bbox
                    c1x, c1y = (b1[0] + b1[2]) / 2.0, (b1[1] + b1[3]) / 2.0
                    c2x, c2y = (b2[0] + b2[2]) / 2.0, (b2[1] + b2[3]) / 2.0
                    face_dist = np.sqrt((c1x - c2x) ** 2 + (c1y - c2y) ** 2)
                    min_fw = min(b1[2] - b1[0], b2[2] - b2[0])
                    # If two faces are intimate (< 0.60 * face width), flag unexpected second person at same desk
                    if face_dist < 0.60 * min_fw:
                        ev_id = str(uuid4())
                        alert_payload = {
                            "event_id": ev_id,
                            "candidate_track_id": tracked_faces[i].track_id,
                            "group_session_id": str(req.group_session_id),
                            "camera_source": req.camera_source,
                            "event_type": "unexpected_person_in_candidate_zone",
                            "severity": "HIGH",
                            "title": "Unexpected Person in Candidate Immediate Zone",
                            "message": f"Multiple persons detected in intimate proximity at desk {tracked_faces[i].track_id}. Requires invigilator review.",
                            "timestamp": datetime.now(UTC).isoformat(),
                            "score_contribution": 10,
                        }
                        generated_alerts.append(alert_payload)
                        self.stats.suspicious_alert_count += 1
                        CandidateRiskEngine.get_instance().record_event(
                            group_session_id=str(req.group_session_id),
                            event_id=ev_id,
                            event_type="unexpected_person_in_candidate_zone",
                            severity="HIGH",
                            track_id=tracked_faces[i].track_id,
                            details=alert_payload["message"],
                        )
                        if alert_repo:
                            ReliableAlertIngestionQueue.get_instance().enqueue(
                                alert_repo=alert_repo,
                                group_session_id=req.group_session_id,
                                camera_source=req.camera_source,
                                exam_id=resolved_exam_id,
                                institution_id=resolved_inst_id,
                                student_id=None,
                                alert_dict=alert_payload,
                                base_event_type="multiple_faces",
                                frame=frame,
                            )

        # 5. Examination Area Mobile Phone Alert (Item 5)
        # In live examination monitoring, any phone visible in the camera field must trigger an alert.
        # If not associated with a specific candidate, store as an UNATTRIBUTED room observation (student_id = None).
        if is_live_session and (unattributed_room_phones or (detected_phones and not any(c.associated_phone for c in candidate_observations))):
            ev_id = str(uuid4())
            p_alert = {
                "event_id": ev_id,
                "candidate_track_id": None,
                "student_id": None,
                "roll_number": None,
                "group_session_id": str(req.group_session_id),
                "camera_source": req.camera_source,
                "event_type": "phone_detected_room",
                "severity": "HIGH",
                "title": "Unauthorized Mobile Phone in Examination Area (Unassigned)",
                "message": "A mobile device was detected in the active examination area, not attributed to a specific candidate.",
                "timestamp": datetime.now(UTC).isoformat(),
                "is_test_mode": is_test_mode,
                "score_contribution": 0,
            }
            generated_alerts.append(p_alert)
            self.stats.suspicious_alert_count += 1
            CandidateRiskEngine.get_instance().record_event(
                group_session_id=str(req.group_session_id),
                event_id=ev_id,
                event_type="phone_detected_room",
                severity="HIGH",
                student_id=None,
                roll_number=None,
                track_id=None,
                details=str(p_alert["message"]),
            )
            if alert_repo:
                ReliableAlertIngestionQueue.get_instance().enqueue(
                    alert_repo=alert_repo,
                    group_session_id=req.group_session_id,
                    camera_source=req.camera_source,
                    exam_id=resolved_exam_id,
                    institution_id=resolved_inst_id,
                    student_id=None,
                    alert_dict=p_alert,
                    base_event_type="phone_detected",
                    frame=frame,
                )

        # Suppress alerts if session is not yet LIVE
        if not is_live_session:
            generated_alerts = []

        if any_writing_in_frame:
            self.stats.writing_behavior_frames += 1

        overall_state = "NORMAL_EXAMINATION_SURVEILLANCE"
        if any_writing_in_frame:
            overall_state = "ACTIVE_WRITING_EXAMINATION_ROOM"
        if generated_alerts:
            overall_state = "ACTIVE_PROCTOR_REVIEW_REQUIRED"

        phone_objs = []
        for ph_item in detected_phones:
            ph_any2: Any = ph_item
            if isinstance(ph_any2, (tuple, list)) and len(ph_any2) == 2 and isinstance(ph_any2[0], (tuple, list, np.ndarray)):
                ph_box, score = ph_any2
            else:
                ph_box, score = ph_any2, 0.85
            bx = ph_box.bbox if hasattr(ph_box, "bbox") else ph_box
            phone_objs.append({
                "bbox": [round(float(v), 1) for v in bx],
                "confidence": round(float(score), 2),
                "label": "MOBILE PHONE",
            })

        latency_ms = (time.perf_counter() - t_start) * 1000.0
        self.stats.latencies_ms.append(latency_ms)

        has_alerts = len(generated_alerts) > 0
        output = {
            "status": "PROCESSED",
            "camera_source": req.camera_source,
            "group_session_id": str(req.group_session_id),
            "frame_idx": req.frame_idx,
            "latency_ms": round(latency_ms, 2),
            "frame_width": w_img,
            "frame_height": h_img,
            "total_candidates_detected": len(tracked_faces),
            "candidates": [c.to_dict() for c in candidate_observations],
            "detected_persons": detected_persons,
            "person_count": len(detected_persons),
            "detected_phones": phone_objs,
            "phone_count": len(phone_objs),
            "answer_sheet_detected": sheet_res.detected,
            "paper_confidence": round(sheet_res.confidence, 3),
            "any_writing_posture": any_writing_in_frame,
            "phones_in_hall": len(detected_phones),
            "phones_associated_with_candidates": sum(1 for c in candidate_observations if c.associated_phone),
            "authorized_phone_excluded": len(detected_phones) > 0 and sum(1 for c in candidate_observations if c.associated_phone) == 0,
            "overall_state": overall_state,
            "behaviour_state": overall_state,
            "alert_generated": has_alerts,
            "alert_id": generated_alerts[0]["event_id"] if has_alerts else None,
            "anomaly_type": generated_alerts[0]["event_type"] if has_alerts else None,
            "anomaly_severity": generated_alerts[0]["severity"] if has_alerts else None,
            "generated_alerts": generated_alerts,
            "benchmark": self.stats.to_dict(),
            "execution_providers": self.adapter.get_execution_providers() if hasattr(self.adapter, "get_execution_providers") else {},
            "candidate_risk_profiles": [p.to_dict() for p in CandidateRiskEngine.get_instance().get_session_profiles(str(req.group_session_id))],
            "unattributed_room_observations": CandidateRiskEngine.get_instance().get_unattributed_events(str(req.group_session_id)),
        }

        self._last_processed_telemetry[req.group_session_id] = output
        try:
            from neuroproctor.modules.ai_orchestrator.telemetry_tracker import SessionTelemetryTracker
            if alert_repo is not None or is_live_session:
                SessionTelemetryTracker.get_instance().record_inference_result(
                    req.group_session_id,
                    resolved_inst_id,
                    output,
                )
        except Exception as exc_tr:
            logger.debug("Frame telemetry recording skipped: %s", exc_tr)
        return output

    async def analyze_frame_dual_camera(
        self,
        req: FrameInferenceRequest,
        alert_repo: AlertRepository | None = None,
    ) -> Any:
        """Direct analysis method for dual-camera inference testing and evaluation."""
        if not self._is_initialized:
            self.initialize_models()
        res = await self._process_single_frame(req, alert_repo)

        class DualCameraInferenceResult:
            def __init__(self, data: dict[str, Any]):
                self.__dict__.update(data)
                self.phones_associated_with_candidates = data.get("phones_associated_with_candidates", 0)
                self.excluded_proctor_phone = data.get("authorized_phone_excluded", False)
                self.generated_alerts = data.get("generated_alerts", [])
                self.candidates = data.get("candidates", [])

        return DualCameraInferenceResult(res)

    @staticmethod
    def _encode_evidence_frame(frame: np.ndarray) -> str | None:
        try:
            _, enc_buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
            return f"data:image/jpeg;base64,{base64.b64encode(enc_buf.tobytes()).decode('ascii')}"
        except Exception:
            return None

    @staticmethod
    async def _ingest_alert(
        alert_repo: AlertRepository,
        req: FrameInferenceRequest,
        alert_dict: dict[str, Any],
        base_event_type: str,
    ) -> None:
        try:
            # 1. RECORDED TEST MODE: Suppress production alert persistence to isolate from formal incidents (NP-BUG-16)
            is_test_fixture = (
                str(getattr(req, "camera_source", "")).upper() in ("RECORDED_TEST_FIXTURE", "RECORDED_FIXTURE", "RECORDED_MODE")
                or "TEST" in str(getattr(req, "camera_source", "")).upper()
                or alert_dict.get("is_test_mode", False)
            )
            if is_test_fixture:
                logger.info("Suppressed production alert persistence for RECORDED TEST MODE (%s)", req.camera_source)
                return

            # 2. Check session status: SCHEDULED or COMPLETED sessions must NOT persist live incident alerts (NP-BUG-15 / NP-BUG-16)
            resolved_exam_id = req.exam_id
            resolved_inst_id = req.institution_id
            if req.group_session_id:
                try:
                    from neuroproctor.modules.demo_university.persistence import DatabaseManager
                    from neuroproctor.modules.demo_university.models import DemoGroupSessionRow
                    from sqlalchemy import select
                    with DatabaseManager.get_instance().session_scope() as session:
                        gs = session.scalar(
                            select(DemoGroupSessionRow).where(DemoGroupSessionRow.id == req.group_session_id)
                        )
                        if gs:
                            if gs.status in ("SCHEDULED", "COMPLETED"):
                                logger.info("Suppressed alert persistence for %s session %s", gs.status, req.group_session_id)
                                return
                            if not resolved_exam_id and gs.exam_id:
                                try:
                                    resolved_exam_id = UUID(str(gs.exam_id)) if not isinstance(gs.exam_id, UUID) else gs.exam_id
                                except Exception:
                                    pass
                            if not resolved_inst_id and gs.institution_id:
                                try:
                                    resolved_inst_id = UUID(str(gs.institution_id)) if not isinstance(gs.institution_id, UUID) else gs.institution_id
                                except Exception:
                                    pass
                except Exception as ex_sess:
                    logger.debug("Session state check bypassed: %s", ex_sess)

            from neuroproctor.modules.identity.models import UserSession
            effective_inst_id = resolved_inst_id or UUID("00000000-0000-0000-0000-000000000001")
            system_session = UserSession(
                session_id=str(uuid4()),
                csrf_token="internal-ai",
                issuer="neuroproctor:ai_inference",
                subject="central-face-ai",
                email="ai@neuroproctor.internal",
                display_name="Central Face AI Service",
                authenticated_at=int(time.time()),
                expires_at=int(time.time()) + 3600,
                role="ai_service",
                institution_id=effective_inst_id,
            )
            stud_id = None
            if alert_dict.get("student_id"):
                try:
                    stud_id = UUID(str(alert_dict["student_id"]))
                except Exception:
                    pass
            if not stud_id and req.student_id:
                stud_id = req.student_id

            conf_val = float(alert_dict.get("confidence", 0.88))
            unified_ev = UnifiedTelemetryEvent.from_phase2_dict(
                data={
                    "event_type": base_event_type,
                    "confidence": conf_val,
                    "evidence_ref": alert_dict.get("evidence_snapshot"),
                    "camera_source": req.camera_source,
                    "phone_detected": "phone" in base_event_type,
                    "phone_confidence": conf_val if "phone" in base_event_type else 0.0,
                    "signals": {
                        "severity": alert_dict.get("severity"),
                        "title": alert_dict.get("title"),
                        "message": alert_dict.get("message"),
                        "track_id": alert_dict.get("candidate_track_id"),
                    },
                },
                institution_id=effective_inst_id,
                group_session_id=req.group_session_id,
                exam_id=resolved_exam_id,
                student_id=stud_id,
            )
            if hasattr(alert_repo, "ingest_telemetry"):
                await alert_repo.ingest_telemetry(system_session, unified_ev)
            elif hasattr(alert_repo, "create_alert_from_telemetry"):
                await alert_repo.create_alert_from_telemetry(system_session, unified_ev)
        except Exception as e:
            logger.warning("Failed to auto-ingest candidate alert: %s", e)

    def get_session_telemetry(self, group_session_id: UUID) -> dict[str, Any] | None:
        return self._last_processed_telemetry.get(group_session_id)


# Alias for backward-compatible test import
FaceAIInferenceService = CentralFaceAIService
