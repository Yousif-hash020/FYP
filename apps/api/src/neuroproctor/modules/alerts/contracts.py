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
