"""Typed Pydantic contracts for reviewable incidents and cryptographic chain of custody."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


def now() -> datetime:
    return datetime.now(UTC)


IncidentType = Literal[
    "MULTIPLE_PERSONS",
    "PHONE_DETECTED",
    "PERSISTENT_ABSENCE",
    "SUSTAINED_GAZE_AWAY",
    "STREAM_INTERRUPTION",
    "MANUAL_PROCTOR_FLAG",
]

IncidentSeverity = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]

IncidentStatus = Literal[
    "DETECTED",
    "UNDER_REVIEW",
    "VERIFIED_ANOMALY",
    "DISMISSED",
    "ESCALATED",
]

ActionType = Literal[
    "CREATE",
    "ASSIGN",
    "STATUS_CHANGE",
    "ADD_NOTE",
    "APPLY_HOLD",
    "RELEASE_HOLD",
    "ESCALATE",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class IncidentActionView(StrictModel):
    """Immutable, cryptographically chained audit event in the incident chain of custody."""

    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID
    incident_id: UUID
    actor_id: UUID
    action_type: ActionType
    from_status: IncidentStatus | None = None
    to_status: IncidentStatus | None = None
    notes: str = Field(default="", max_length=2000)
    prev_hash: str = Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")
    event_sha256: str = Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")
    created_at: datetime = Field(default_factory=now)


class CreateIncidentRequest(StrictModel):
    """Request to create an incident record from a temporal signal or manual proctor observation."""

    incident_type: IncidentType
    severity: IncidentSeverity = "MEDIUM"
    title: str = Field(min_length=3, max_length=120)
    summary: str = Field(min_length=10, max_length=2000)
    start_pts: int | None = Field(default=None, ge=0)
    end_pts: int | None = Field(default=None, ge=0)
    temporal_signal_id: UUID | None = None
    evidence_data: dict[str, Any] = Field(default_factory=dict)


class AppendActionRequest(StrictModel):
    """Request to append an action to the incident chain of custody."""

    action_type: ActionType
    to_status: IncidentStatus | None = None
    notes: str = Field(min_length=1, max_length=2000)
    assigned_reviewer_id: UUID | None = None


class IncidentView(StrictModel):
    """Authoritative incident record with current review state and evidence bindings."""

    id: UUID
    institution_id: UUID
    attempt_id: UUID
    exam_id: UUID
    student_id: UUID
    incident_type: IncidentType
    severity: IncidentSeverity
    status: IncidentStatus
    legal_hold: bool
    title: str
    summary: str
    start_pts: int | None
    end_pts: int | None
    evidence_data: dict[str, Any]
    assigned_reviewer_id: UUID | None
    requires_human_review: bool = True
    created_at: datetime
    updated_at: datetime
    actions: tuple[IncidentActionView, ...] = ()


class IncidentQuery(StrictModel):
    """Filter criteria for querying incidents."""

    status: IncidentStatus | None = None
    severity: IncidentSeverity | None = None
    incident_type: IncidentType | None = None
    legal_hold: bool | None = None


class ChainVerificationResult(StrictModel):
    """Result of cryptographic verification of the incident chain-of-custody hash chain."""

    incident_id: UUID
    total_actions: int
    is_valid: bool
    genesis_hash: str
    head_hash: str
    broken_at_action_id: UUID | None = None
    details: str
