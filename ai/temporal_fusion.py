"""
NeuroProctor AI — Examination-Aware Temporal Behaviour Fusion Layer.
Synthesizes multi-frame computer vision and biometric signals into coherent
examination behavior states and normalized telemetry events.

Core Examination Tenet:
University examinations involve students reading questions on the screen and looking
down to write on physical answer sheets. Downward head pitch, downward eye gaze,
and temporary facial occlusion while writing are NORMAL behaviors and must NEVER
be classified as cheating or suspicious activity.
"""

from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional, Tuple, Deque
from collections import deque
import time
import numpy as np

from .telemetry_contract import ExamObservationTelemetry, VALID_EVENT_TYPES, BENIGN_EXAM_BEHAVIORS


@dataclass
class FrameSignals:
    """Raw signals collected from individual models for one video frame."""
    timestamp_ms: float
    frame_idx: int
    face_detected: bool
    face_count: int
    student_id: Optional[str]
    verification_status: str             # "MATCH", "MISMATCH", "UNCERTAIN", "FACE_UNAVAILABLE", "NOT_REQUESTED"
    similarity: float
    head_yaw: float
    head_pitch: float
    head_roll: float
    head_direction: str                  # "FORWARD", "LEFT", "RIGHT", "UP", "DOWN", "TILTED"
    gaze_direction: str                  # "SCREEN", "ANSWER_SHEET", "LOOKING_DOWN", "LOOKING_LEFT", "LOOKING_RIGHT", "LOOKING_UP", "UNKNOWN"
    is_gaze_on_screen: bool
    paper_detected: bool
    paper_confidence: float
    is_writing_posture: bool
    writing_posture_score: float
    person_count: int
    phone_detected: bool
    phone_count: int
    phone_max_conf: float
    is_bona_fide: bool
    liveness_score: float
    spoof_score: float
    gaze_yaw: float = 0.0
    gaze_pitch: float = 0.0
    registered_candidate_count: int = 1
    authorized_invigilator_detected: bool = False
    unknown_person_count: int = 0
    unexpected_proximity: bool = False
    is_fresh_observation: bool = True
    observation_type: str = "FRESH_INFERENCE"  # "FRESH_INFERENCE", "CACHED_OBSERVATION", "TRACKER_PREDICTED", "MISSING", "EXPIRED"
    observation_timestamp_ms: float = 0.0
    observation_age_seconds: float = 0.0


@dataclass
class TemporalAnalysisResult:
    """Output of temporal observation analysis over sliding window."""
    behavior_state: str                  # e.g., "NORMAL_SCREEN_READING", "NORMAL_WRITING", "READING_WRITING_TRANSITION"
    suspicion_score: float               # [0.0, 100.0]
    telemetry_events: List[ExamObservationTelemetry]
    window_duration_seconds: float
    screen_attention_ratio: float        # Fraction of window spent looking at screen
    paper_attention_ratio: float         # Fraction of window spent looking at answer sheet
    offscreen_attention_ratio: float     # Fraction spent looking away (left/right)
    gaze_switches_count: int             # Number of alternating screen-paper transitions
    writing_posture_ratio: float
    paper_presence_ratio: float
    sustained_phone_detections: int
    sustained_multi_person: bool
    sustained_spoof: bool
    sustained_absence: bool
    summary: str


class ExaminationTemporalFusionEngine:
    """
    Sliding-window temporal fusion engine for proctored handwritten examinations.
    """

    def __init__(
        self,
        window_size_frames: int = 45,            # Upper bound on frame count in window
        window_size_seconds: float = 4.0,         # Maximum time duration covered by observation window
        absence_threshold_seconds: float = 3.0,   # Face missing confirmation threshold
        offscreen_gaze_threshold_seconds: float = 2.5, # Looking away from screen & paper
        phone_confirm_frames: int = 3,            # Requires 3 confirmed frames in window
        multi_person_confirm_frames: int = 5,     # Requires 5 confirmed frames in window
        spoof_confirm_frames: int = 6,            # Requires 6 confirmed frames in window
        event_cooldown_seconds: float = 8.0,      # Cooldown between duplicate review alerts
    ):
        self.window_size_frames = window_size_frames
        self.window_size_seconds = window_size_seconds
        self.absence_threshold_seconds = absence_threshold_seconds
        self.offscreen_gaze_threshold_seconds = offscreen_gaze_threshold_seconds
        self.phone_confirm_frames = phone_confirm_frames
        self.multi_person_confirm_frames = multi_person_confirm_frames
        self.spoof_confirm_frames = spoof_confirm_frames
        self.event_cooldown_seconds = event_cooldown_seconds

        # Sliding window buffer
        self.buffer: Deque[FrameSignals] = deque(maxlen=window_size_frames)

        # Event cooldown trackers: event_type -> last_emission_timestamp_ms
        self.last_emissions: Dict[str, float] = {}

        # Continuous absence and off-screen timers
        self.absence_start_ms: Optional[float] = None
        self.offscreen_start_ms: Optional[float] = None

    def _is_cooling_down(self, event_type: str, now_ms: float) -> bool:
        last = self.last_emissions.get(event_type)
        if last is None:
            return False
        return (now_ms - last) < (self.event_cooldown_seconds * 1000.0)

    def _mark_emitted(self, event_type: str, now_ms: float) -> None:
        self.last_emissions[event_type] = now_ms

    def reset(self) -> None:
        """Resets the temporal observation buffer and timers."""
        self.buffer.clear()
        self.last_emissions.clear()
        self.absence_start_ms = None
        self.offscreen_start_ms = None

    def process_frame(
        self,
        signals: FrameSignals,
        institution_id: Optional[str] = None,
        group_session_id: Optional[str] = None,
    ) -> TemporalAnalysisResult:
        """
        Ingests frame signals and updates temporal behavior understanding.
        """
        now_ms = signals.timestamp_ms
        self.buffer.append(signals)

        # Time-based window pruning: keep frames within window_size_seconds
        if self.window_size_seconds > 0.0 and len(self.buffer) > 1:
            cutoff_ms = now_ms - (self.window_size_seconds * 1000.0)
            while len(self.buffer) > 1 and self.buffer[0].timestamp_ms < cutoff_ms:
                self.buffer.popleft()

        frames = list(self.buffer)
        n = len(frames)

        if n == 0:
            return TemporalAnalysisResult(
                behavior_state="UNKNOWN_OBSERVATION",
                suspicion_score=0.0,
                telemetry_events=[],
                window_duration_seconds=0.0,
                screen_attention_ratio=0.0,
                paper_attention_ratio=0.0,
                offscreen_attention_ratio=0.0,
                gaze_switches_count=0,
                writing_posture_ratio=0.0,
                paper_presence_ratio=0.0,
                sustained_phone_detections=0,
                sustained_multi_person=False,
                sustained_spoof=False,
                sustained_absence=False,
                summary="Observation buffer initialized.",
            )

        window_duration = max(0.05, (frames[-1].timestamp_ms - frames[0].timestamp_ms) / 1000.0)

        # 1. Ratios and Distributions
        screen_count = sum(1 for f in frames if f.gaze_direction == "SCREEN" or f.is_gaze_on_screen)
        paper_count = sum(1 for f in frames if f.gaze_direction in ("ANSWER_SHEET", "LOOKING_DOWN") or f.is_writing_posture)
        offscreen_count = sum(1 for f in frames if f.gaze_direction in ("LOOKING_LEFT", "LOOKING_RIGHT", "LOOKING_UP"))
        writing_posture_count = sum(1 for f in frames if f.is_writing_posture)
        paper_detected_count = sum(1 for f in frames if f.paper_detected)

        screen_ratio = screen_count / float(n)
        paper_ratio = paper_count / float(n)
        offscreen_ratio = offscreen_count / float(n)
        writing_ratio = writing_posture_count / float(n)
        paper_ratio_det = paper_detected_count / float(n)

        # 2. Count Gaze Switching (Alternating screen and paper attention)
        gaze_switches = 0
        last_target = None
        for f in frames:
            cur = "SCREEN" if (f.gaze_direction == "SCREEN" or f.is_gaze_on_screen) else (
                "PAPER" if (f.gaze_direction in ("ANSWER_SHEET", "LOOKING_DOWN") or f.is_writing_posture) else "OTHER"
            )
            if last_target is not None and cur != last_target and cur in ("SCREEN", "PAPER") and last_target in ("SCREEN", "PAPER"):
                gaze_switches += 1
            last_target = cur

        # 3. Absence & Occlusion Tracking
        current_face_detected = signals.face_detected
        if not current_face_detected:
            if self.absence_start_ms is None:
                self.absence_start_ms = now_ms
            absence_duration = (now_ms - self.absence_start_ms) / 1000.0
        else:
            self.absence_start_ms = None
            absence_duration = 0.0

        # Occlusion check: Was student writing, looking down, or had paper on desk recently before face lost?
        recent_writing = any(f.is_writing_posture or f.gaze_direction in ("ANSWER_SHEET", "LOOKING_DOWN") or f.paper_detected for f in frames[-10:])
        is_temporary_occlusion = (not current_face_detected and recent_writing and absence_duration < self.absence_threshold_seconds)
        is_sustained_absence = (not current_face_detected and absence_duration >= self.absence_threshold_seconds)

        # 4. Off-screen Gaze Timer
        if signals.gaze_direction in ("LOOKING_LEFT", "LOOKING_RIGHT", "LOOKING_UP"):
            if self.offscreen_start_ms is None:
                self.offscreen_start_ms = now_ms
            offscreen_duration = (now_ms - self.offscreen_start_ms) / 1000.0
        else:
            self.offscreen_start_ms = None
            offscreen_duration = 0.0

        is_sustained_offscreen = (offscreen_duration >= self.offscreen_gaze_threshold_seconds)

        # 5. Multi-Frame Confirmations for Alerts
        # Distinguish fresh observations to prevent cached/interpolated frames from amplifying false alerts
        phone_frames = [
            f for f in frames
            if f.phone_detected and f.phone_max_conf >= 0.35 and getattr(f, "is_fresh_observation", True)
        ]
        sustained_phone = (len(phone_frames) >= self.phone_confirm_frames)

        multi_person_frames = [f for f in frames if f.person_count > 1 or f.face_count > 1]
        unauthorized_multi_person_frames = [
            f for f in frames
            if (f.unknown_person_count > 0 or f.unexpected_proximity or (
                (f.person_count > 1 or f.face_count > 1)
                and f.registered_candidate_count <= 1
                and not f.authorized_invigilator_detected
            )) and getattr(f, "is_fresh_observation", True)
        ]
        sustained_unauthorized_person = (len(unauthorized_multi_person_frames) >= self.multi_person_confirm_frames)
        sustained_multi_person = sustained_unauthorized_person

        group_exam_benign_frames = [
            f for f in frames
            if (f.face_count > 1 or f.person_count > 1)
            and f.unknown_person_count == 0
            and not f.unexpected_proximity
            and (f.registered_candidate_count > 1 or f.authorized_invigilator_detected)
        ]
        is_benign_group_exam = len(group_exam_benign_frames) >= self.multi_person_confirm_frames

        spoof_frames = [
            f for f in frames
            if not f.is_bona_fide and f.spoof_score > 0.65 and getattr(f, "is_fresh_observation", True)
        ]
        sustained_spoof = (len(spoof_frames) >= self.spoof_confirm_frames)

        # 6. Primary Behavior Classification
        telemetry_events: List[ExamObservationTelemetry] = []
        suspicion_score = 0.0

        # Case A: Sustained Phone Presence (Severe Review Event)
        if sustained_phone:
            behavior_state = "PHONE_DETECTED_CONFIRMED"
            suspicion_score = 80.0
            if not self._is_cooling_down("phone_detected", now_ms):
                max_conf = max(f.phone_max_conf for f in phone_frames)
                event = ExamObservationTelemetry.create(
                    event_type="phone_detected",
                    confidence=float(max_conf),
                    signals={"phone_count": max(f.phone_count for f in phone_frames), "confirmed_frames": len(phone_frames)},
                    student_id=signals.student_id,
                    institution_id=institution_id,
                    group_session_id=group_session_id,
                    observation_window_seconds=window_duration,
                    requires_human_review=True,
                )
                telemetry_events.append(event)
                self._mark_emitted("phone_detected", now_ms)

        # Case B: Sustained Unauthorized Person / Collusion Proximity
        elif sustained_unauthorized_person:
            has_collusion = any(f.unexpected_proximity for f in unauthorized_multi_person_frames)
            behavior_state = "COLLUSION_PROXIMITY_CONFIRMED" if has_collusion else "UNAUTHORIZED_PERSON_CONFIRMED"
            suspicion_score = 75.0 if has_collusion else 65.0
            ev_type = "collusion_proximity" if has_collusion else "multiple_faces"
            if not self._is_cooling_down(ev_type, now_ms):
                event = ExamObservationTelemetry.create(
                    event_type=ev_type,
                    confidence=0.88,
                    signals={
                        "face_count": max(f.face_count for f in unauthorized_multi_person_frames),
                        "person_count": max(f.person_count for f in unauthorized_multi_person_frames),
                        "unknown_person_count": max(f.unknown_person_count for f in unauthorized_multi_person_frames),
                        "unexpected_proximity": has_collusion,
                    },
                    student_id=signals.student_id,
                    institution_id=institution_id,
                    group_session_id=group_session_id,
                    observation_window_seconds=window_duration,
                    requires_human_review=True,
                )
                telemetry_events.append(event)
                self._mark_emitted(ev_type, now_ms)

        # Case B2: Benign Group Examination Multi-Candidate View (No Cheating Alert)
        elif is_benign_group_exam:
            behavior_state = "GROUP_EXAM_SURVEILLANCE_BENIGN"
            suspicion_score = 0.0

        # Case C: Sustained Spoof Attempt
        elif sustained_spoof:
            behavior_state = "SPOOF_SUSPECTED_CONFIRMED"
            suspicion_score = 75.0
            if not self._is_cooling_down("possible_spoof", now_ms):
                avg_spoof = float(np.mean([f.spoof_score for f in spoof_frames]))
                event = ExamObservationTelemetry.create(
                    event_type="possible_spoof",
                    confidence=avg_spoof,
                    signals={"spoof_probability": avg_spoof, "confirmed_frames": len(spoof_frames)},
                    student_id=signals.student_id,
                    institution_id=institution_id,
                    group_session_id=group_session_id,
                    observation_window_seconds=window_duration,
                    requires_human_review=True,
                )
                telemetry_events.append(event)
                self._mark_emitted("possible_spoof", now_ms)

        # Case D: Sustained Absence
        elif is_sustained_absence:
            behavior_state = "FACE_MISSING_CONFIRMED"
            suspicion_score = 60.0
            if not self._is_cooling_down("face_missing", now_ms):
                event = ExamObservationTelemetry.create(
                    event_type="face_missing",
                    confidence=0.92,
                    signals={"absence_duration_seconds": round(absence_duration, 2)},
                    student_id=signals.student_id,
                    institution_id=institution_id,
                    group_session_id=group_session_id,
                    observation_window_seconds=round(absence_duration, 2),
                    requires_human_review=True,
                )
                telemetry_events.append(event)
                self._mark_emitted("face_missing", now_ms)

        # Case E: Sustained Off-screen Gaze (Away from both screen AND answer sheet)
        elif is_sustained_offscreen:
            behavior_state = "SUSTAINED_OFFSCREEN_GAZE_CONFIRMED"
            suspicion_score = 45.0
            if not self._is_cooling_down("sustained_offscreen_gaze", now_ms):
                event = ExamObservationTelemetry.create(
                    event_type="sustained_offscreen_gaze",
                    confidence=0.85,
                    signals={"offscreen_duration_seconds": round(offscreen_duration, 2), "gaze_direction": signals.gaze_direction},
                    student_id=signals.student_id,
                    institution_id=institution_id,
                    group_session_id=group_session_id,
                    observation_window_seconds=round(offscreen_duration, 2),
                    requires_human_review=True,
                )
                telemetry_events.append(event)
                self._mark_emitted("sustained_offscreen_gaze", now_ms)

        # Case F: Temporary Occlusion during writing (NORMAL EXAMINATION BEHAVIOR)
        elif is_temporary_occlusion:
            behavior_state = "TEMPORARY_OCCLUSION"
            suspicion_score = 0.0  # Zero suspicion!

        # Case G: Normal Writing Behavior (Looking down at paper/desk with writing posture)
        elif (
            paper_ratio >= 0.40
            or writing_ratio >= 0.40
            or signals.gaze_direction in ("ANSWER_SHEET", "LOOKING_DOWN")
            or ((paper_ratio_det >= 0.40 or signals.paper_detected) and (signals.gaze_pitch <= -5.0 or signals.head_pitch <= -5.0 or signals.is_writing_posture))
        ):
            behavior_state = "NORMAL_WRITING"
            suspicion_score = 0.0  # Zero suspicion!

            # Emit informational telemetry events (NO human review required)
            if signals.is_writing_posture and not self._is_cooling_down("writing_posture", now_ms):
                event = ExamObservationTelemetry.create(
                    event_type="writing_posture",
                    confidence=float(signals.writing_posture_score),
                    signals={"posture_score": signals.writing_posture_score, "head_pitch": signals.head_pitch},
                    student_id=signals.student_id,
                    institution_id=institution_id,
                    group_session_id=group_session_id,
                    observation_window_seconds=window_duration,
                    requires_human_review=False,
                )
                telemetry_events.append(event)
                self._mark_emitted("writing_posture", now_ms)

            if signals.paper_detected and not self._is_cooling_down("paper_detected", now_ms):
                event = ExamObservationTelemetry.create(
                    event_type="paper_detected",
                    confidence=float(signals.paper_confidence),
                    signals={"paper_confidence": signals.paper_confidence},
                    student_id=signals.student_id,
                    institution_id=institution_id,
                    group_session_id=group_session_id,
                    observation_window_seconds=window_duration,
                    requires_human_review=False,
                )
                telemetry_events.append(event)
                self._mark_emitted("paper_detected", now_ms)

        # Case H: Reading-Writing Gaze Switching (Normal examination behavior)
        elif gaze_switches >= 2:
            behavior_state = "READING_WRITING_TRANSITION"
            suspicion_score = 0.0  # Zero suspicion!

        # Case I: Screen Reading
        elif screen_ratio >= 0.50:
            behavior_state = "NORMAL_SCREEN_READING"
            suspicion_score = 0.0  # Zero suspicion!

        # Case J: Natural Head Movement / Posture Adjustment
        elif offscreen_duration < self.offscreen_gaze_threshold_seconds:
            behavior_state = "NATURAL_MOVEMENT"
            suspicion_score = 0.0  # Zero suspicion!

        else:
            behavior_state = "UNKNOWN_OBSERVATION"
            suspicion_score = 5.0
            if not self._is_cooling_down("uncertain_observation", now_ms):
                event = ExamObservationTelemetry.create(
                    event_type="uncertain_observation",
                    confidence=0.50,
                    signals={"screen_ratio": round(screen_ratio, 2), "paper_ratio": round(paper_ratio, 2)},
                    student_id=signals.student_id,
                    institution_id=institution_id,
                    group_session_id=group_session_id,
                    observation_window_seconds=window_duration,
                    requires_human_review=False,
                )
                telemetry_events.append(event)
                self._mark_emitted("uncertain_observation", now_ms)

        # Impersonation Check (Identity Mismatch adds suspicion independently)
        if signals.verification_status == "MISMATCH":
            suspicion_score = max(suspicion_score, 85.0)

        summary = (
            f"Behavior: {behavior_state} | Suspicion: {suspicion_score:.1f}/100 | "
            f"Screen: {screen_ratio*100:.0f}% | Paper: {paper_ratio*100:.0f}% | "
            f"Switches: {gaze_switches} | Window: {window_duration:.1f}s"
        )

        return TemporalAnalysisResult(
            behavior_state=behavior_state,
            suspicion_score=round(suspicion_score, 2),
            telemetry_events=telemetry_events,
            window_duration_seconds=round(window_duration, 2),
            screen_attention_ratio=round(screen_ratio, 3),
            paper_attention_ratio=round(paper_ratio, 3),
            offscreen_attention_ratio=round(offscreen_ratio, 3),
            gaze_switches_count=gaze_switches,
            writing_posture_ratio=round(writing_ratio, 3),
            paper_presence_ratio=round(paper_ratio_det, 3),
            sustained_phone_detections=len(phone_frames),
            sustained_multi_person=sustained_multi_person,
            sustained_spoof=sustained_spoof,
            sustained_absence=is_sustained_absence,
            summary=summary,
        )
