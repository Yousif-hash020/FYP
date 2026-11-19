"""Typed contracts for assigned-invigilator real-time alerts, lifecycle transitions, and telemetry ingestion."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


def now() -> datetime:
    return datetime.now(UTC)


AlertSeverity = Literal["INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"]
AlertStatus = Literal[
    "NEW",
    "UNACKNOWLEDGED",
    "ACKNOWLEDGED",
    "UNDER_REVIEW",
    "RESOLVED",
    "DISMISSED",
]
AlertSource = Literal["AI", "MANUAL"]
AlertType = Literal[
    # Automatic Face AI / Sensor alert types
    "PHONE_DETECTED",
    "MULTIPLE_FACES",
    "FACE_ABSENT",
    "SPOOF_ATTEMPT",
    "UNUSUAL_GAZE",
    "UNVERIFIED_IDENTITY",
    "SUSPICIOUS_OBSERVATION",
    "TEMPORAL_SIGNAL",
    "INCIDENT_FLAG",
    "CONTINUITY_GAP",
    # Manual Invigilator alert types
    "UNUSUAL_BEHAVIOUR",
    "SUSPICIOUS_ACTIVITY",
    "CAMERA_OBSTRUCTION",
    "TECHNICAL_ISSUE",
    "EXAMINATION_CONCERN",
    "MANUAL_PROCTOR_DISPATCH",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class AlertAuditLogEntry(StrictModel):
    """Immutable audit entry recording a state change or proctor review action."""

    id: UUID = Field(default_factory=uuid4)
    alert_id: UUID
    previous_status: str | None = None
    new_status: str
    actor_id: UUID | None = None
    actor_name: str | None = None
    actor_role: str | None = None
    notes: str | None = None
    created_at: datetime = Field(default_factory=now)


class AlertEvidence(StrictModel):
    """Secure, access-controlled evidence reference attached to an alert."""

    id: UUID = Field(default_factory=uuid4)
    alert_id: UUID
    evidence_type: str = "FRAME"  # FRAME, VIDEO_CLIP, METADATA
    storage_ref: str
    media_url: str | None = None
    confidence: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    captured_at: datetime = Field(default_factory=now)


class InvigilatorAlert(StrictModel):
    """Durable, recoverable proctoring alert dispatched to authorized personnel."""

    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID
    exam_id: UUID
    attempt_id: UUID
    student_id: UUID
    group_session_id: UUID | None = None
    student_name: str | None = None
    student_number: str | None = None

    severity: AlertSeverity
    alert_type: str
    source: AlertSource = "AI"
    title: str = Field(min_length=3, max_length=120)
    message: str = Field(min_length=3, max_length=2000)
    source_id: UUID | None = None
    confidence: float | None = None

    payload: dict[str, Any] = Field(default_factory=dict)
    evidence_data: dict[str, Any] | None = None
    occurrence_count: int = 1
    last_occurred_at: datetime | None = None

    status: AlertStatus = "NEW"
    requires_action: bool = True

    created_at: datetime = Field(default_factory=now)
    acknowledged_at: datetime | None = None
    acknowledged_by: UUID | None = None

    review_started_at: datetime | None = None
    reviewed_by: UUID | None = None

    resolved_at: datetime | None = None
    resolved_by: UUID | None = None
    resolution_notes: str | None = None
    dismissal_reason: str | None = None

    history: list[AlertAuditLogEntry] = Field(default_factory=list)
    evidence_refs: list[AlertEvidence] = Field(default_factory=list)


class CreateAlertRequest(StrictModel):
    """Backward-compatible request to generate and broadcast a new real-time alert for an attempt."""

    attempt_id: UUID
    alert_type: str = "TEMPORAL_SIGNAL"
    severity: AlertSeverity = "MEDIUM"
    title: str = Field(min_length=3, max_length=120)
    message: str = Field(min_length=3, max_length=2000)
    source_id: UUID | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    requires_action: bool = True


class CreateManualAlertRequest(StrictModel):
    """Request by an authorized assigned invigilator to manually raise an alert."""

    group_session_id: UUID | None = None
    exam_id: UUID | None = None
    attempt_id: UUID | None = None
    student_id: UUID
    severity: AlertSeverity = "MEDIUM"
    alert_type: str = "SUSPICIOUS_ACTIVITY"
    title: str = Field(min_length=3, max_length=120)
    message: str = Field(min_length=3, max_length=2000)
    evidence_ref: str | None = None
    notes: str | None = Field(default=None, max_length=1000)
    requires_action: bool = True


class AcknowledgeAlertRequest(StrictModel):
    """Request by an assigned invigilator to acknowledge or dismiss an active alert."""

    dismiss: bool = False
    notes: str | None = Field(default=None, max_length=1000)


class StartReviewRequest(StrictModel):
    """Request to initiate formal investigation on an alert."""

    notes: str | None = Field(default=None, max_length=1000)


class ResolveAlertRequest(StrictModel):
    """Request to mark an alert investigation as resolved with documented findings."""

    resolution_reason: str = Field(min_length=3, max_length=500)
    notes: str | None = Field(default=None, max_length=1000)


class DismissAlertRequest(StrictModel):
    """Request to dismiss an alert as benign, false-positive, or non-actionable."""

    dismissal_reason: str = Field(min_length=3, max_length=500)
    notes: str | None = Field(default=None, max_length=1000)


class AddReviewNoteRequest(StrictModel):
    """Add intermediate notes during ongoing alert review."""

    notes: str = Field(min_length=1, max_length=1000)


class EscalateAlertRequest(StrictModel):
    """Escalate alert severity based on newly reviewed evidence."""

    severity: AlertSeverity
    reason: str = Field(min_length=3, max_length=500)


class UnifiedTelemetryEvent(StrictModel):
    """Standardized event ingested from the Face AI pipeline."""

    event_id: str = Field(default_factory=lambda: str(uuid4()))
    institution_id: UUID
    group_session_id: UUID | None = None
    exam_id: UUID | None = None
    attempt_id: UUID | None = None
    student_id: UUID
    event_type: str
    observed_at: datetime = Field(default_factory=now)
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)
    signals: dict[str, Any] = Field(default_factory=dict)
    observation_window_seconds: float = Field(default=0.0, ge=0.0)
    model_name: str = "neuroproctor-face-ai"
    model_version: str = "1.0.0"
    evidence_ref: str | dict[str, Any] | None = None
    requires_human_review: bool = True

    @classmethod
    def from_phase2_dict(
        cls,
        data: dict[str, Any] | Any,
        institution_id: UUID,
        exam_id: UUID | None = None,
        group_session_id: UUID | None = None,
        attempt_id: UUID | None = None,
        student_id: UUID | None = None,
    ) -> UnifiedTelemetryEvent:
        """Create a UnifiedTelemetryEvent from a Phase 2 ProctoringUnifiedTelemetry or ExamObservationTelemetry payload."""
        if hasattr(data, "to_dict"):
            raw_data = data.to_dict()
        elif hasattr(data, "__dataclass_fields__"):
            from dataclasses import asdict
            raw_data = asdict(data)
        elif isinstance(data, dict):
            raw_data = dict(data)
        else:
            try:
                raw_data = dict(data)
            except Exception:
                raw_data = {}

        resolved_student_id = student_id
        raw_student_id = raw_data.get("student_id")
        if resolved_student_id is None and raw_student_id:
            try:
                resolved_student_id = UUID(str(raw_student_id))
            except (ValueError, TypeError):
                resolved_student_id = uuid4()
        if resolved_student_id is None:
            resolved_student_id = uuid4()

        raw_event_type = raw_data.get("event_type")
        events_list = raw_data.get("events") or []

        if raw_event_type:
            event_norm = str(raw_event_type).strip().lower()
            if event_norm == "writing_posture":
                primary_event = "WRITING_SURFACE_DETECTED"
            elif event_norm == "paper_detected":
                primary_event = "PAPER_DETECTED"
            elif event_norm == "looking_down":
                primary_event = "GAZE_AWAY_LOOKING_DOWN"
            elif event_norm == "phone_detected":
                primary_event = "PHONE_DETECTED"
            elif event_norm in ("multiple_faces", "multiple_persons"):
                primary_event = "MULTIPLE_FACES"
            elif event_norm in ("face_missing", "student_absent"):
                primary_event = "FACE_ABSENT"
            elif event_norm in ("possible_spoof", "spoof_attack"):
                primary_event = "SPOOF_ATTEMPT"
            elif event_norm in ("sustained_offscreen_gaze", "unusual_gaze"):
                primary_event = "UNUSUAL_GAZE"
            elif event_norm == "uncertain_observation":
                primary_event = "GAZE_AWAY_UNKNOWN"
            else:
                primary_event = str(raw_event_type).upper()
        elif events_list and isinstance(events_list, list):
            primary_event = str(events_list[0])
        elif raw_data.get("is_absent") or not raw_data.get("face_detected", True):
            primary_event = "STUDENT_ABSENT"
        elif raw_data.get("multiple_faces") or raw_data.get("face_count", 1) > 1:
            primary_event = "MULTIPLE_FACES_DETECTED"
        elif raw_data.get("phone_detected"):
            primary_event = "MOBILE_PHONE_DETECTED"
        elif raw_data.get("spoof_probability", 0.0) >= 0.70:
            primary_event = "SPOOF_ATTACK_DETECTED"
        elif raw_data.get("gaze_direction") and raw_data.get("gaze_direction") != "SCREEN":
            primary_event = f"GAZE_AWAY_{raw_data.get('gaze_direction')}"
        else:
            primary_event = "NORMAL"

        observed_at = None
        raw_observed = raw_data.get("observed_at") or raw_data.get("timestamp_ms") or raw_data.get("timestamp")
        if isinstance(raw_observed, (int, float)):
            ts = float(raw_observed)
            if ts > 1e11:  # epoch milliseconds
                ts /= 1000.0
            try:
                observed_at = datetime.fromtimestamp(ts, tz=UTC)
            except Exception:
                observed_at = now()
        elif isinstance(raw_observed, datetime):
            observed_at = raw_observed if raw_observed.tzinfo else raw_observed.replace(tzinfo=UTC)
        elif isinstance(raw_observed, str):
            try:
                observed_at = datetime.fromisoformat(raw_observed.replace("Z", "+00:00"))
            except Exception:
                observed_at = now()
        else:
            observed_at = now()

        confidence = 0.85
        if raw_data.get("confidence") is not None:
            confidence = min(max(float(raw_data["confidence"]), 0.0), 1.0)
        elif raw_data.get("similarity_score") is not None and raw_data.get("similarity_score") > 0:
            confidence = min(max(float(raw_data["similarity_score"]), 0.0), 1.0)
        elif raw_data.get("liveness_score") is not None:
            confidence = min(max(float(raw_data["liveness_score"]), 0.0), 1.0)
        elif raw_data.get("suspicion_score") is not None:
            confidence = min(max(float(raw_data["suspicion_score"]) / 100.0, 0.0), 1.0)

        # Merge signals and explicitly map required domain fields
        raw_signals = dict(raw_data.get("signals") or {})
        obs_id = str(raw_data.get("observation_id") or raw_data.get("event_id") or uuid4())
        resolved_session_id = str(group_session_id or raw_data.get("session_id") or raw_data.get("group_session_id") or "")
        posture_state = raw_signals.get("posture_state") or raw_signals.get("behaviour_state") or raw_data.get("behaviour_state")
        is_writing = bool(
            raw_signals.get("is_writing")
            or raw_signals.get("is_writing_posture")
            or raw_data.get("is_writing_posture")
            or primary_event in ("WRITING_SURFACE_DETECTED", "writing_posture")
        )
        paper_detected = bool(
            raw_signals.get("paper_detected")
            or raw_data.get("paper_detected")
            or primary_event in ("PAPER_DETECTED", "paper_detected")
        )
        face_detected = bool(
            raw_signals.get(
                "face_detected",
                raw_data.get("face_detected", primary_event != "FACE_ABSENT" and not raw_data.get("is_absent", False)),
            )
        )
        face_confidence = float(
            raw_signals.get("face_confidence")
            or raw_data.get("similarity_score")
            or confidence
        )
        head_pitch = float(raw_signals.get("head_pitch", raw_data.get("head_pitch", 0.0)))
        head_yaw = float(raw_signals.get("head_yaw", raw_data.get("head_yaw", 0.0)))
        gaze_pitch = float(raw_signals.get("gaze_pitch", raw_data.get("gaze_pitch", 0.0)))
        gaze_yaw = float(raw_signals.get("gaze_yaw", raw_data.get("gaze_yaw", 0.0)))
        flags = raw_signals.get("flags") or raw_data.get("events") or []
        anomaly_score = float(raw_signals.get("anomaly_score") or raw_data.get("suspicion_score") or 0.0)
        evidence_ref = raw_data.get("evidence_ref") or raw_signals.get("evidence_ref")

        mapped_signals: dict[str, Any] = {
            "observation_id": obs_id,
            "session_id": resolved_session_id,
            "student_id": str(resolved_student_id),
            "institution_id": str(institution_id),
            "group_session_id": str(group_session_id) if group_session_id else None,
            "timestamp": observed_at.isoformat(),
            "event_type": primary_event,
            "posture_state": posture_state,
            "is_writing": is_writing,
            "paper_detected": paper_detected,
            "face_detected": face_detected,
            "face_confidence": face_confidence,
            "head_pitch": head_pitch,
            "head_yaw": head_yaw,
            "gaze_pitch": gaze_pitch,
            "gaze_yaw": gaze_yaw,
            "flags": flags,
            "anomaly_score": anomaly_score,
            "confidence": confidence,
            "evidence_ref": evidence_ref,
        }

        # Include other signal keys from raw_data and raw_signals
        for k, v in raw_data.items():
            if k not in ("events", "latencies_ms") and k not in mapped_signals:
                mapped_signals[k] = v
        for k, v in raw_signals.items():
            if k not in mapped_signals:
                mapped_signals[k] = v

        if raw_data.get("requires_human_review") is not None:
            requires_human_review = bool(raw_data["requires_human_review"])
        else:
            requires_human_review = primary_event not in (
                "NORMAL",
                "WRITING_SURFACE_DETECTED",
                "PAPER_DETECTED",
                "GAZE_AWAY_LOOKING_DOWN",
                "GAZE_AWAY_UNKNOWN",
            )

        return cls(
            event_id=obs_id,
            institution_id=institution_id,
            group_session_id=group_session_id,
            exam_id=exam_id,
            attempt_id=attempt_id,
            student_id=resolved_student_id,
            event_type=primary_event,
            observed_at=observed_at,
            confidence=confidence,
            signals=mapped_signals,
            model_name=str(raw_data.get("model_name") or "neuroproctor-unified-facial-ai"),
            model_version=str(raw_data.get("model_version") or "2.0.0"),
            evidence_ref=evidence_ref,
            requires_human_review=requires_human_review,
        )

    @classmethod
    def from_exam_observation(
        cls,
        telemetry: Any,
        institution_id: UUID,
        exam_id: UUID | None = None,
        group_session_id: UUID | None = None,
        attempt_id: UUID | None = None,
        student_id: UUID | None = None,
    ) -> UnifiedTelemetryEvent:
        """Create a UnifiedTelemetryEvent directly from an ExamObservationTelemetry instance or dictionary."""
        return cls.from_phase2_dict(
            data=telemetry,
            institution_id=institution_id,
            exam_id=exam_id,
            group_session_id=group_session_id,
            attempt_id=attempt_id,
            student_id=student_id,
        )


class AlertQuery(StrictModel):
    """Filter criteria for querying alert history, status, or catching up on missed events."""

    group_session_id: UUID | None = None
    exam_id: UUID | None = None
    attempt_id: UUID | None = None
    student_id: UUID | None = None
    status: AlertStatus | None = None
    severity: AlertSeverity | None = None
    source: AlertSource | None = None
    alert_type: str | None = None
    since: datetime | None = None
    limit: int = Field(default=50, ge=1, le=200)


class AlertStats(StrictModel):
    """Aggregated alert metrics for an institution, exam, or group session."""

    total_alerts: int = 0
    new_alerts: int = 0
    acknowledged_alerts: int = 0
    under_review_alerts: int = 0
    resolved_alerts: int = 0
    dismissed_alerts: int = 0
    critical_severity_count: int = 0
    high_severity_count: int = 0
    medium_severity_count: int = 0
    low_severity_count: int = 0
    ai_source_count: int = 0
    manual_source_count: int = 0


class AlertDeliveryEvent(StrictModel):
    """Structured server-sent event envelope for authenticated streaming."""

    event_id: str
    event_type: str = "alert"
    alert: InvigilatorAlert
