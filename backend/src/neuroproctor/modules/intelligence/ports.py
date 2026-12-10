"""Abstract ports and domain contexts for evidence-grounded session intelligence."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from neuroproctor.modules.authorization.repository import AuthorizationTransaction


@dataclass(frozen=True)
class ContinuityFact:
    stream_id: str
    event_type: str
    timestamp: datetime
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class IncidentFact:
    incident_id: UUID
    category: str
    severity: str
    status: str
    confidence: float | None
    timestamp: datetime
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class DecisionFact:
    incident_id: UUID
    reviewer_id: UUID
    decision: str
    rationale: str
    decided_at: datetime
    legal_hold: bool


@dataclass(frozen=True)
class CounterevidenceFact:
    incident_id: UUID
    statement: str
    submitted_at: datetime
    has_attachment: bool


@dataclass(frozen=True)
class AppealFact:
    incident_id: UUID
    appeal_id: UUID
    status: str
    grounds: str
    supervisory_rationale: str | None
    decided_at: datetime | None


@dataclass(frozen=True)
class AttemptSessionContext:
    attempt_id: UUID
    exam_id: UUID
    student_id: UUID
    student_name: str
    attempt_status: str
    started_at: datetime | None
    ended_at: datetime | None
    duration_seconds: float


class AttemptSessionAccessPort(Protocol):
    """Provides attempt lifecycle, duration, and continuity events."""

    async def get_attempt_context(
        self, tx: AuthorizationTransaction, attempt_id: UUID
    ) -> AttemptSessionContext | None: ...

    async def get_continuity_facts(
        self, tx: AuthorizationTransaction, attempt_id: UUID
    ) -> list[ContinuityFact]: ...

    async def is_actor_authorized(
        self, tx: AuthorizationTransaction, attempt_id: UUID, principal_id: UUID
    ) -> tuple[bool, str]: ...


class IncidentSessionAccessPort(Protocol):
    """Provides observed proctoring incident records for an attempt."""

    async def get_incident_facts(
        self, tx: AuthorizationTransaction, attempt_id: UUID
    ) -> list[IncidentFact]: ...


class AppealsSessionAccessPort(Protocol):
    """Provides human review adjudications, counterevidence, and appeals."""

    async def get_decision_facts(
        self, tx: AuthorizationTransaction, incident_ids: list[UUID]
    ) -> list[DecisionFact]: ...

    async def get_counterevidence_facts(
        self, tx: AuthorizationTransaction, incident_ids: list[UUID]
    ) -> list[CounterevidenceFact]: ...

    async def get_appeal_facts(
        self, tx: AuthorizationTransaction, incident_ids: list[UUID]
    ) -> list[AppealFact]: ...
