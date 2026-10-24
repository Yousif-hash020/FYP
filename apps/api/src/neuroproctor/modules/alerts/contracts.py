"""Typed contracts for assigned-invigilator real-time alerts and delivery queues."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


def now() -> datetime:
    return datetime.now(UTC)


AlertSeverity = Literal["INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"]
AlertStatus = Literal["UNACKNOWLEDGED", "ACKNOWLEDGED", "DISMISSED"]
AlertType = Literal[
    "TEMPORAL_SIGNAL",
    "INCIDENT_FLAG",
    "CONTINUITY_GAP",
    "MANUAL_PROCTOR_DISPATCH",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class InvigilatorAlert(StrictModel):
    """Durable, recoverable proctoring alert dispatched to assigned invigilators."""

    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID
    exam_id: UUID
    attempt_id: UUID
    student_id: UUID
    severity: AlertSeverity
    alert_type: AlertType
    title: str = Field(min_length=3, max_length=120)
    message: str = Field(min_length=3, max_length=2000)
    source_id: UUID | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    status: AlertStatus = "UNACKNOWLEDGED"
    requires_action: bool = True
    created_at: datetime = Field(default_factory=now)
    acknowledged_at: datetime | None = None
    acknowledged_by: UUID | None = None


class CreateAlertRequest(StrictModel):
    """Request to generate and broadcast a new real-time alert for an attempt."""

    attempt_id: UUID
    alert_type: AlertType
    severity: AlertSeverity = "MEDIUM"
    title: str = Field(min_length=3, max_length=120)
    message: str = Field(min_length=3, max_length=2000)
    source_id: UUID | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    requires_action: bool = True


class AcknowledgeAlertRequest(StrictModel):
    """Request by an assigned invigilator to acknowledge or dismiss an active alert."""

    dismiss: bool = False
    notes: str | None = Field(default=None, max_length=500)


class AlertQuery(StrictModel):
    """Filter criteria for querying alert history or catching up on missed events."""

    status: AlertStatus | None = None
    severity: AlertSeverity | None = None
    alert_type: AlertType | None = None
    since: datetime | None = None
    limit: int = Field(default=50, ge=1, le=200)


class AlertDeliveryEvent(StrictModel):
    """Structured server-sent event envelope for authenticated streaming."""

    event_id: str
    event_type: str = "alert"
    alert: InvigilatorAlert
