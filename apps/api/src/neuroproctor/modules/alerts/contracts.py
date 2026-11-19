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
        data: dict[str, Any],
        institution_id: UUID,
        exam_id: UUID | None = None,
        group_session_id: UUID | None = None,
        attempt_id: UUID | None = None,
        student_id: UUID | None = None,
    ) -> UnifiedTelemetryEvent:
        """Create a UnifiedTelemetryEvent from a Phase 2 ProctoringUnifiedTelemetry dictionary."""
        resolved_student_id = student_id
        raw_student_id = data.get("student_id")
        if resolved_student_id is None and raw_student_id:
            try:
                resolved_student_id = UUID(str(raw_student_id))
            except (ValueError, TypeError):
                resolved_student_id = uuid4()
        if resolved_student_id is None:
            resolved_student_id = uuid4()

        events_list = data.get("events") or []
        if events_list and isinstance(events_list, list):
            primary_event = str(events_list[0])
        elif data.get("is_absent") or not data.get("face_detected", True):
            primary_event = "STUDENT_ABSENT"
        elif data.get("multiple_faces") or data.get("face_count", 1) > 1:
            primary_event = "MULTIPLE_FACES_DETECTED"
        elif data.get("phone_detected"):
            primary_event = "MOBILE_PHONE_DETECTED"
        elif data.get("spoof_probability", 0.0) >= 0.70:
            primary_event = "SPOOF_ATTACK_DETECTED"
        elif data.get("gaze_direction") and data.get("gaze_direction") != "SCREEN":
            primary_event = f"GAZE_AWAY_{data.get('gaze_direction')}"
        else:
            primary_event = "NORMAL"

        timestamp_ms = data.get("timestamp_ms")
        if timestamp_ms is not None:
            try:
                observed_at = datetime.fromtimestamp(float(timestamp_ms) / 1000.0, tz=UTC)
            except Exception:
                observed_at = now()
        else:
            observed_at = now()

        confidence = 0.85
        if data.get("similarity_score") is not None and data.get("similarity_score") > 0:
            confidence = min(max(float(data["similarity_score"]), 0.0), 1.0)
        elif data.get("liveness_score") is not None:
            confidence = min(max(float(data["liveness_score"]), 0.0), 1.0)
        elif data.get("suspicion_score") is not None:
            confidence = min(max(float(data["suspicion_score"]) / 100.0, 0.0), 1.0)

        signals = {k: v for k, v in data.items() if k not in ("events", "latencies_ms")}
        if "timestamp_ms" not in signals and timestamp_ms is not None:
            signals["timestamp_ms"] = timestamp_ms

        return cls(
            institution_id=institution_id,
            group_session_id=group_session_id,
            exam_id=exam_id,
            attempt_id=attempt_id,
            student_id=resolved_student_id,
            event_type=primary_event,
            observed_at=observed_at,
            confidence=confidence,
            signals=signals,
            model_name="neuroproctor-unified-facial-ai",
            model_version="2.0.0",
            requires_human_review=primary_event != "NORMAL",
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
