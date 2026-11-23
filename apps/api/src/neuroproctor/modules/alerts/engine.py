"""Intelligent Alert Engine for NeuroProctor Phase 3.

Processes standardized telemetry from Face AI and other sensors.
Enforces:
1. Normal behaviour protection (writing, paper detection, screen-to-paper gaze switching).
2. Temporal observation windows and multi-signal corroboration.
3. Severity classification (LOW, MEDIUM, HIGH, CRITICAL) reflecting real evidence.
4. Cooldown, deduplication, and repeated-event aggregation.
5. Human-review framing (never hardcodes claims of cheating).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from neuroproctor.modules.alerts.contracts import (
    AlertSeverity,
    UnifiedTelemetryEvent,
)


def now() -> datetime:
    return datetime.now(UTC)


@dataclass
class AlertRulesConfig:
    """Configurable thresholds and observation windows for the alert engine."""

    # Confidence thresholds
    phone_confidence_threshold: float = 0.65
    phone_high_confidence_threshold: float = 0.80
    multi_face_confidence_threshold: float = 0.60
    spoof_probability_threshold: float = 0.70
    liveness_score_threshold: float = 0.30

    # Temporal windows (seconds)
    min_face_absence_seconds: float = 4.0
    medium_face_absence_seconds: float = 12.0
    high_face_absence_seconds: float = 25.0
    sustained_gaze_away_seconds: float = 5.0
    gaze_switch_memory_seconds: float = 30.0
    cooldown_seconds: float = 20.0
    temporal_buffer_max_events: int = 50


@dataclass
class AlertDecision:
    """Output decision from the Intelligent Alert Engine for an ingested event."""

    should_alert: bool
    is_suppressed: bool = False
    suppression_reason: str | None = None
    alert_type: str | None = None
    severity: AlertSeverity | None = None
    title: str | None = None
    message: str | None = None
    confidence: float | None = None
    signals: dict[str, Any] = field(default_factory=dict)
    requires_action: bool = True
    is_corroborated: bool = False
    temporal_window_seconds: float = 0.0
    evidence_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class StudentTemporalState:
    """Temporal tracking state for a student during an active examination."""

    student_id: UUID
    recent_events: deque[dict[str, Any]] = field(default_factory=lambda: deque(maxlen=50))
    last_screen_gaze_time: float = 0.0
    last_desk_gaze_time: float = 0.0
    gaze_switches_count: int = 0
    absence_start_time: float | None = None
    consecutive_phone_frames: int = 0
    consecutive_multi_face_frames: int = 0
    last_alert_times: dict[str, float] = field(default_factory=dict)  # alert_type -> monotonic


class AlertEngine:
    """Intelligent Alert Decision Engine."""

    def __init__(self, config: AlertRulesConfig | None = None) -> None:
        self.config = config or AlertRulesConfig()
        # Mapping: student_id -> StudentTemporalState
        self._student_states: dict[UUID, StudentTemporalState] = {}

    def get_or_create_state(self, student_id: UUID | None) -> StudentTemporalState:
        key = student_id or UUID("00000000-0000-0000-0000-000000000000")
        if key not in self._student_states:
            self._student_states[key] = StudentTemporalState(student_id=key)
        return self._student_states[key]

    def reset_student_state(self, student_id: UUID) -> None:
        self._student_states.pop(student_id, None)

    def evaluate_event(
        self,
        event: UnifiedTelemetryEvent,
        current_time_monotonic: float | None = None,
    ) -> AlertDecision:
        """Evaluate an ingested telemetry event against proctoring rules, corroboration, and suppression."""
        signals = event.signals or {}
        if current_time_monotonic is not None:
            now_mono = float(current_time_monotonic)
        elif "timestamp_ms" in signals:
            now_mono = float(signals["timestamp_ms"]) / 1000.0
        elif event.observed_at is not None:
            now_mono = event.observed_at.timestamp()
        else:
            now_mono = datetime.now(UTC).timestamp()

        state = self.get_or_create_state(event.student_id)

        raw_event_type = event.event_type.upper().strip()
        confidence = float(event.confidence)

        # Normalize event types to Phase 3 taxonomy
        if raw_event_type in ("STUDENT_ABSENT", "FACE_ABSENT", "USER_ABSENT", "ABSENT"):
            event_type = "FACE_ABSENT"
        elif raw_event_type.startswith("MOBILE_PHONE_DETECTED") or raw_event_type in (
            "PHONE_DETECTED",
            "PHONE_DETECTED_CANDIDATE",
            "PHONE_DETECTED_HALL",
            "CELL_PHONE_DETECTED",
            "PHONE",
        ):
            event_type = "PHONE_DETECTED"
        elif raw_event_type in ("IDENTITY_MISMATCH", "FACE_MISMATCH", "BIOMETRIC_MISMATCH"):
            event_type = "IDENTITY_MISMATCH"
        elif raw_event_type in ("UNVERIFIED_FACE", "INCONCLUSIVE_FACE", "NOT_ENROLLED"):
            event_type = "UNVERIFIED_FACE"
        elif raw_event_type.startswith("MULTIPLE_FACES_DETECTED") or raw_event_type in (
            "MULTIPLE_FACES",
            "MULTIPLE_PERSONS_VISIBLE",
            "ADDITIONAL_PERSON",
        ):
            event_type = "MULTIPLE_FACES"
        elif raw_event_type in ("SPOOF_ATTACK_DETECTED", "SPOOF_ATTEMPT", "PRESENTATION_ATTACK"):
            event_type = "SPOOF_ATTEMPT"
        elif raw_event_type.startswith("GAZE_AWAY_") or raw_event_type.startswith("HEAD_TURN_") or raw_event_type in ("UNUSUAL_GAZE", "GAZE_DEVIATION"):
            event_type = "UNUSUAL_GAZE"
        else:
            event_type = raw_event_type

        # Extract normalized signals
        is_absent = signals.get("is_absent", False)
        face_detected = signals.get("face_detected", not is_absent and event_type != "FACE_ABSENT")
        face_count = signals.get("face_count", 0 if not face_detected else 1)
        multiple_faces = signals.get(
            "multiple_faces",
            face_count > 1 or event_type == "MULTIPLE_FACES" or raw_event_type.startswith("MULTIPLE_FACES_DETECTED"),
        )
        person_count = signals.get("person_count", 1)
        additional_person_visible = signals.get(
            "additional_person_visible",
            person_count > 1 or multiple_faces or raw_event_type == "MULTIPLE_PERSONS_VISIBLE",
        )

        phone_detected = signals.get(
            "phone_detected",
            event_type == "PHONE_DETECTED" or raw_event_type.startswith("MOBILE_PHONE_DETECTED"),
        )
        phone_count = signals.get("phone_count", 1 if phone_detected else 0)
        phone_confidence = float(signals.get("phone_confidence", confidence if phone_detected else 0.0))

        head_pitch = float(signals.get("head_pitch", 0.0))
        gaze_pitch = float(signals.get("gaze_pitch", 0.0))
        gaze_direction = str(signals.get("gaze_direction", "")).upper()
        if raw_event_type == "GAZE_AWAY_LOOKING_DOWN":
            gaze_direction = "LOOKING_DOWN"
        elif raw_event_type in ("GAZE_AWAY_UNKNOWN", "GAZE_UNKNOWN", "BIOMETRIC_UNCERTAIN", "EYE_BLINK"):
            gaze_direction = "UNKNOWN"

        is_gaze_on_screen = signals.get("is_gaze_on_screen", gaze_direction == "SCREEN")

        spoof_probability = float(
            signals.get(
                "spoof_probability",
                confidence if event_type == "SPOOF_ATTEMPT" else 0.0,
            )
        )
        liveness_score = float(signals.get("liveness_score", 1.0 - spoof_probability))

        paper_detected = signals.get("paper_detected", False)
        writing_surface_detected = signals.get("writing_surface_detected", False) or paper_detected
        is_writing = signals.get("is_writing", False) or paper_detected

        # Track history entry
        state.recent_events.append({
            "timestamp": now_mono,
            "event_type": event_type,
            "face_detected": face_detected,
            "phone_detected": phone_detected,
            "gaze_direction": gaze_direction,
            "head_pitch": head_pitch,
        })

        # ---------------------------------------------------------------------
        # 1. NORMAL BEHAVIOUR RULES (Strict False-Positive Mitigation)
        # ---------------------------------------------------------------------

        # Rule 1.1: Paper detection alone NEVER triggers an alert
        if event_type in ("PAPER_DETECTED", "DOCUMENT_DETECTED", "WRITING_SURFACE_DETECTED") and not phone_detected and not multiple_faces:
            return AlertDecision(
                should_alert=False,
                is_suppressed=True,
                suppression_reason="Normal exam behavior: Physical paper or desk writing surface detection alone is not suspicious.",
                signals=signals,
            )

        # Rule 1.2: Looking down alone is NOT suspicious (Normal physical answer sheet writing)
        is_looking_down = (
            gaze_direction in ("LOOKING_DOWN", "DOWN")
            or raw_event_type in ("GAZE_AWAY_LOOKING_DOWN", "LOOKING_DOWN", "WRITING")
            or head_pitch < -12.0
            or gaze_pitch < -10.0
            or is_writing
        )

        if is_looking_down and not phone_detected and not additional_person_visible and face_count <= 1:
            state.last_desk_gaze_time = now_mono
            if state.last_screen_gaze_time > 0 and (now_mono - state.last_screen_gaze_time) < self.config.gaze_switch_memory_seconds:
                state.gaze_switches_count += 1

            return AlertDecision(
                should_alert=False,
                is_suppressed=True,
                suppression_reason="Normal exam behavior: Looking down to write on physical answer sheet or read exam paper.",
                signals=signals,
            )

        # Rule 1.3: Normal screen-to-paper alternating gaze switching
        if is_gaze_on_screen:
            state.last_screen_gaze_time = now_mono
            # If student previously looked down recently, this is normal alternating gaze
            if (now_mono - state.last_desk_gaze_time) < self.config.gaze_switch_memory_seconds:
                state.gaze_switches_count += 1
                if event_type in ("UNUSUAL_GAZE", "GAZE_DEVIATION"):
                    return AlertDecision(
                        should_alert=False,
                        is_suppressed=True,
                        suppression_reason="Normal exam behavior: Natural alternating gaze between screen and desk.",
                        signals=signals,
                    )

        # Rule 1.4: Unknown/uncertain gaze or transient biometric variance (e.g. blink, glasses reflection)
        if gaze_direction in ("UNKNOWN", "UNCERTAIN") or raw_event_type in ("GAZE_AWAY_UNKNOWN", "BIOMETRIC_UNCERTAIN", "EYE_BLINK"):
            return AlertDecision(
                should_alert=False,
                is_suppressed=True,
                suppression_reason="Uncertain/transient biometric measurement (e.g. eye blink, reflection, or unverified gaze); not an alert condition.",
                signals=signals,
            )

        # ---------------------------------------------------------------------
        # 2. LOW-CONFIDENCE SINGLE-FRAME FILTERING
        # ---------------------------------------------------------------------
        # Low confidence single-frame detections must not become high-severity alerts.
        if phone_detected and phone_confidence < self.config.phone_confidence_threshold:
            state.consecutive_phone_frames = 0
            return AlertDecision(
                should_alert=False,
                is_suppressed=True,
                suppression_reason=f"Filtered low-confidence phone detection ({phone_confidence:.2f} < {self.config.phone_confidence_threshold:.2f}).",
                signals=signals,
            )

        # ---------------------------------------------------------------------
        # 3. MULTI-SIGNAL CORROBORATION & SPECIFIC OBSERVATION EVALUATIONS
        # ---------------------------------------------------------------------

        # --- A. PHONE / UNAUTHORIZED DEVICE DETECTION ---
        if phone_detected or event_type == "PHONE_DETECTED":
            state.consecutive_phone_frames += 1
            is_corroborated = False

            # Multi-signal corroboration: looking down towards desk/phone while phone is visible
            if is_looking_down:
                is_corroborated = True
                severity: AlertSeverity = "HIGH"
                title = "Corroborated device interaction observed"
                message = f"Corroborated observation: Student looking downward with mobile device detected in workspace; requires invigilator review (confidence: {phone_confidence:.2f})."
            elif is_gaze_on_screen and not is_looking_down:
                # Standalone phone resting on desk while candidate actively looks at screen (passive phone presence)
                severity = "MEDIUM"
                title = "Potential unauthorized device on desk"
                message = f"Potential mobile device observed on desk surface (passive presence, candidate looking at screen; observation for invigilator review, does not establish misconduct; confidence: {phone_confidence:.2f})."
                is_corroborated = False
            elif phone_confidence >= self.config.phone_high_confidence_threshold or state.consecutive_phone_frames >= 2:
                is_corroborated = True
                severity = "HIGH"
                title = "Unauthorized device observed"
                message = f"Persistent unauthorized mobile device observed in examination workspace (confidence: {phone_confidence:.2f})."
            else:
                severity = "MEDIUM"
                title = "Unauthorized device observed"
                message = f"Potential mobile device observed requiring human review (confidence: {phone_confidence:.2f})."

            return self._build_alert(
                state=state,
                alert_type="PHONE_DETECTED",
                severity=severity,
                title=title,
                message=message,
                confidence=phone_confidence or confidence,
                signals=signals,
                is_corroborated=is_corroborated,
                now_mono=now_mono,
                evidence_ref=event.evidence_ref,
            )

        # --- B. MULTIPLE FACES / ADDITIONAL PERSON DETECTED ---
        if multiple_faces or additional_person_visible or event_type in ("MULTIPLE_FACES", "ADDITIONAL_PERSON"):
            state.consecutive_multi_face_frames += 1

            # Group examination check: If all detected faces are registered candidates or authorized invigilators, suppress!
            if (
                signals.get("all_registered_candidates", False)
                or signals.get("group_exam_registered", False)
                or (
                    signals.get("registered_candidate_count", 0) > 1
                    and signals.get("unknown_person_count", 0) == 0
                    and not signals.get("unexpected_proximity", False)
                )
                or (
                    signals.get("authorized_invigilator_present", False)
                    and signals.get("unknown_person_count", 0) == 0
                    and not signals.get("unexpected_proximity", False)
                )
            ):
                return AlertDecision(
                    should_alert=False,
                    is_suppressed=True,
                    suppression_reason="Registered candidates / authorized invigilator in group examination view — benign multi-candidate environment.",
                    signals=signals,
                )

            # Low-confidence single-frame filtering for multiple faces
            if confidence < self.config.multi_face_confidence_threshold and state.consecutive_multi_face_frames < 2:
                return AlertDecision(
                    should_alert=False,
                    is_suppressed=True,
                    suppression_reason=f"Filtered low-confidence multiple face/person detection ({confidence:.2f} < {self.config.multi_face_confidence_threshold:.2f}).",
                    signals=signals,
                )

            is_corroborated = (face_count > 1 and person_count > 1) or state.consecutive_multi_face_frames >= 2

            if is_corroborated and confidence >= 0.75:
                severity = "CRITICAL" if person_count > 2 or phone_detected else "HIGH"
                message = f"Corroborated observation: Multiple persons ({face_count} faces, {person_count} persons) observed in candidate workspace."
            elif confidence >= self.config.multi_face_confidence_threshold:
                severity = "HIGH"
                message = f"Multiple individuals detected in examination view (confidence: {confidence:.2f})."
            else:
                severity = "MEDIUM"
                message = f"Transient observation of possible second person (confidence: {confidence:.2f})."

            return self._build_alert(
                state=state,
                alert_type="MULTIPLE_FACES",
                severity=severity,
                title="Multiple persons detected",
                message=message,
                confidence=confidence,
                signals=signals,
                is_corroborated=is_corroborated,
                now_mono=now_mono,
                evidence_ref=event.evidence_ref,
            )

        # --- C. PRESENTATION ATTACK / POSSIBLE SPOOFING ---
        if spoof_probability >= self.config.spoof_probability_threshold or event_type == "SPOOF_ATTEMPT":
            is_corroborated = spoof_probability >= 0.85 and liveness_score <= self.config.liveness_score_threshold
            severity = "CRITICAL" if is_corroborated else "HIGH"
            message = (
                f"Presentation attack indicator: Electronic screen, photograph, or synthetic media suspected "
                f"(spoof probability: {spoof_probability:.2f}, liveness: {liveness_score:.2f})."
            )

            return self._build_alert(
                state=state,
                alert_type="SPOOF_ATTEMPT",
                severity=severity,
                title="Possible presentation attack detected",
                message=message,
                confidence=spoof_probability,
                signals=signals,
                is_corroborated=is_corroborated,
                now_mono=now_mono,
                evidence_ref=event.evidence_ref,
            )

        # --- D. CANDIDATE FACE ABSENCE (Temporal Duration Guard) ---
        if not face_detected or event_type == "FACE_ABSENT" or is_absent:
            # Normal writing protection during face absence:
            # If candidate torso is visible (person_count > 0) and candidate was writing or bent downward recently
            torso_visible = person_count > 0 or signals.get("candidate_present", False)
            was_writing_recently = is_writing or paper_detected or is_looking_down or (
                state.last_desk_gaze_time > 0 and (now_mono - state.last_desk_gaze_time) < 15.0
            )
            if torso_visible and was_writing_recently:
                return AlertDecision(
                    should_alert=False,
                    is_suppressed=True,
                    suppression_reason="Normal exam behavior: Candidate torso visible at desk; face temporarily occluded while writing on paper.",
                    signals=signals,
                )

            if state.absence_start_time is None:
                state.absence_start_time = now_mono

            absence_duration = now_mono - state.absence_start_time
            # Ignore brief glance / normal movement below minimum absence threshold
            if absence_duration < self.config.min_face_absence_seconds:
                return AlertDecision(
                    should_alert=False,
                    is_suppressed=True,
                    suppression_reason=f"Transient candidate absence ({absence_duration:.1f}s < {self.config.min_face_absence_seconds}s threshold).",
                    signals=signals,
                )

            if absence_duration >= self.config.high_face_absence_seconds:
                severity = "HIGH"
                message = f"Candidate absent from examination camera view for sustained period ({absence_duration:.1f}s)."
            elif absence_duration >= self.config.medium_face_absence_seconds:
                severity = "MEDIUM"
                message = f"Candidate absent from examination camera view ({absence_duration:.1f}s)."
            else:
                severity = "LOW"
                message = f"Brief candidate absence from camera view ({absence_duration:.1f}s)."

            return self._build_alert(
                state=state,
                alert_type="FACE_ABSENT",
                severity=severity,
                title="Candidate face absent",
                message=message,
                confidence=confidence,
                signals=signals,
                is_corroborated=absence_duration >= self.config.medium_face_absence_seconds,
                now_mono=now_mono,
                temporal_window_seconds=absence_duration,
                evidence_ref=event.evidence_ref,
            )
        else:
            state.absence_start_time = None

        # --- E. SUSTAINED UNUSUAL GAZE (Excludes Normal Writing & Paper Switch) ---
        if event_type in ("UNUSUAL_GAZE", "GAZE_DEVIATION") or gaze_direction in ("LOOKING_LEFT", "LOOKING_RIGHT", "LOOKING_UP"):
            # Check sustained window from recent events
            gaze_window_events = [
                e for e in state.recent_events
                if (now_mono - e["timestamp"]) <= self.config.sustained_gaze_away_seconds
            ]
            sustained_away = len(gaze_window_events) >= 3 and all(
                e["gaze_direction"] in ("LOOKING_LEFT", "LOOKING_RIGHT", "LOOKING_UP")
                for e in gaze_window_events
            )

            if sustained_away or event.observation_window_seconds >= self.config.sustained_gaze_away_seconds:
                severity = "MEDIUM"
                message = f"Candidate exhibiting sustained gaze away from examination workspace ({gaze_direction})."
                return self._build_alert(
                    state=state,
                    alert_type="UNUSUAL_GAZE",
                    severity=severity,
                    title="Sustained unusual gaze observed",
                    message=message,
                    confidence=confidence,
                    signals=signals,
                    is_corroborated=False,
                    now_mono=now_mono,
                    temporal_window_seconds=max(event.observation_window_seconds, self.config.sustained_gaze_away_seconds),
                    evidence_ref=event.evidence_ref,
                )
            else:
                return AlertDecision(
                    should_alert=False,
                    is_suppressed=True,
                    suppression_reason="Transient gaze deviation without sustained duration or corroborating risk signals.",
                    signals=signals,
                )

        # --- F. IDENTITY MISMATCH & UNVERIFIED BIOMETRICS (NP-BUG-16) ---
        if event_type == "IDENTITY_MISMATCH":
            severity = signals.get("severity") or "HIGH"
            title = signals.get("title") or "Identity Mismatch Detected"
            message = signals.get("message") or f"Candidate facial features do not match enrolled identity profile (confidence: {confidence:.2f})."
            return self._build_alert(
                state=state,
                alert_type="IDENTITY_MISMATCH",
                severity=severity,
                title=title,
                message=message,
                confidence=confidence,
                signals=signals,
                is_corroborated=True,
                now_mono=now_mono,
                evidence_ref=event.evidence_ref,
            )
        elif event_type == "UNVERIFIED_FACE":
            severity = signals.get("severity") or "MEDIUM"
            title = signals.get("title") or "Unverified Candidate Face"
            message = signals.get("message") or f"Candidate face verification is inconclusive or pending proctor review (confidence: {confidence:.2f})."
            return self._build_alert(
                state=state,
                alert_type="UNVERIFIED_FACE",
                severity=severity,
                title=title,
                message=message,
                confidence=confidence,
                signals=signals,
                is_corroborated=False,
                now_mono=now_mono,
                evidence_ref=event.evidence_ref,
            )

        # Default fallback: general suspicious observation if event_type explicitly requests review
        if event.requires_human_review and event_type not in ("NORMAL", "OK", "HEARTBEAT"):
            return self._build_alert(
                state=state,
                alert_type=event_type,
                severity="LOW",
                title=f"Observation: {event_type.replace('_', ' ').title()}",
                message=f"System flagged an observation for human review: {event_type}.",
                confidence=confidence,
                signals=signals,
                is_corroborated=False,
                now_mono=now_mono,
                evidence_ref=event.evidence_ref,
            )

        return AlertDecision(should_alert=False, signals=signals)

    def _build_alert(
        self,
        state: StudentTemporalState,
        alert_type: str,
        severity: AlertSeverity,
        title: str,
        message: str,
        confidence: float,
        signals: dict[str, Any],
        is_corroborated: bool,
        now_mono: float,
        temporal_window_seconds: float = 0.0,
        evidence_ref: str | dict[str, Any] | None = None,
    ) -> AlertDecision:
        # Check cooldown to deduplicate / aggregate
        last_time = state.last_alert_times.get(alert_type, 0.0)
        in_cooldown = (now_mono - last_time) < self.config.cooldown_seconds

        state.last_alert_times[alert_type] = now_mono

        metadata: dict[str, Any] = {
            "is_corroborated": is_corroborated,
            "confidence": round(confidence, 4),
            "evidence_ref": evidence_ref,
            "in_cooldown": in_cooldown,
        }

        return AlertDecision(
            should_alert=True,
            is_suppressed=False,
            alert_type=alert_type,
            severity=severity,
            title=title,
            message=message,
            confidence=confidence,
            signals=signals,
            requires_action=True,
            is_corroborated=is_corroborated,
            temporal_window_seconds=temporal_window_seconds,
            evidence_metadata=metadata,
        )
