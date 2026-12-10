"""Typed contracts for human review decisions, student counterevidence, and appeals."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


def now() -> datetime:
    return datetime.now(UTC)


ReviewDecisionType = Literal["DISMISS", "FOLLOW_UP_REQUIRED", "CONFIRM_ANOMALY", "ESCALATE"]
BenignCategory = Literal[
    "LIGHTING_ARTIFACT",
    "PERMITTED_MOVEMENT",
    "TECHNICAL_GLITCH",
    "EXTERNAL_NOISE",
    "EQUIPMENT_RECALIBRATION",
    "OTHER_BENIGN",
]
AppealStatus = Literal["SUBMITTED", "IN_REVIEW", "UPHELD", "OVERTURNED", "MODIFIED"]
AppealRelief = Literal["DISMISSAL", "RETEST", "PENALTY_WAIVER"]
SupervisoryVerdict = Literal["UPHELD", "OVERTURNED", "MODIFIED"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ReviewDecisionView(StrictModel):
    """Authoritative review decision issued by an assigned human reviewer."""

    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID
    incident_id: UUID
    reviewer_id: UUID
    decision: ReviewDecisionType
    rationale: str = Field(min_length=10, max_length=2000)
    benign_category: BenignCategory | None = None
    policy_version: int = 1
    findings: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=now)


class CreateDecisionRequest(StrictModel):
    """Request by an assigned reviewer to adjudicate an incident."""

    decision: ReviewDecisionType
    rationale: str = Field(min_length=10, max_length=2000)
    benign_category: BenignCategory | None = None
    policy_version: int = 1
    findings: dict[str, Any] = Field(default_factory=dict)


class ClaimIncidentRequest(StrictModel):
    """Request by a reviewer to claim an unassigned incident in the review queue."""

    reviewer_notes: str | None = Field(default=None, max_length=500)


class StudentCounterevidenceView(StrictModel):
    """Student-submitted explanation and counterevidence attachments."""

    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID
    incident_id: UUID
    student_id: UUID
    statement: str = Field(min_length=10, max_length=3000)
    attachments: list[dict[str, Any]] = Field(default_factory=list)
    submitted_at: datetime = Field(default_factory=now)


class SubmitCounterevidenceRequest(StrictModel):
    """Request by a student to submit a clarifying statement or counterevidence."""

    statement: str = Field(min_length=10, max_length=3000)
    attachments: list[dict[str, Any]] = Field(default_factory=list)


class IncidentAppealView(StrictModel):
    """Formal appeal against a confirmed infraction or escalation."""

    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID
    incident_id: UUID
    student_id: UUID
    reason: str = Field(min_length=10, max_length=3000)
    requested_relief: AppealRelief
    status: AppealStatus = "SUBMITTED"
    supervisory_reviewer_id: UUID | None = None
    supervisory_verdict: SupervisoryVerdict | None = None
    supervisory_rationale: str | None = None
    supervisory_decided_at: datetime | None = None
    created_at: datetime = Field(default_factory=now)
    updated_at: datetime = Field(default_factory=now)


class SubmitAppealRequest(StrictModel):
    """Request by a student to file a formal appeal."""

    reason: str = Field(min_length=10, max_length=3000)
    requested_relief: AppealRelief = "DISMISSAL"


class AdjudicateAppealRequest(StrictModel):
    """Independent supervisory adjudication of an existing appeal."""

    verdict: SupervisoryVerdict
    rationale: str = Field(min_length=10, max_length=2000)
