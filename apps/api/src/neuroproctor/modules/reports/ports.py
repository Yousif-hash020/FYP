"""Abstract ports and cross-domain contexts for reports and operational analytics."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.reports.contracts import ContinuityEventSummary


@dataclass(frozen=True)
class ExamReportContext:
    exam_id: UUID
    title: str
    time_window_start: datetime | None = None
    time_window_end: datetime | None = None
    total_enrolled: int = 0


@dataclass(frozen=True)
class AttemptReportContext:
    attempt_id: UUID
    exam_id: UUID
    student_id: UUID
    student_name: str
    status: str
    started_at: datetime | None
    ended_at: datetime | None
    duration_seconds: float | None


@dataclass(frozen=True)
class ExamIncidentsMetricsContext:
    total_attempts: int
    active_attempts: int
    completed_attempts: int
    ai_flags_count: int
    verified_anomalies_count: int
    dismissed_flags_count: int
    pending_review_count: int


@dataclass(frozen=True)
class IncidentItemContext:
    incident_id: UUID
    category: str
    status: str
    severity: str
    ai_confidence: float | None
    ai_uncertainty: float | None
    model_version: str | None
    created_at: datetime
    legal_hold: bool
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class IncidentAdjudicationContext:
    decision: str | None = None
    reviewer_id: UUID | None = None
    decision_rationale: str | None = None
    decided_at: datetime | None = None
    legal_hold: bool = False
    counterevidence_statement: str | None = None
    counterevidence_submitted_at: datetime | None = None
    counterevidence_has_attachment: bool = False
    counterevidence_file_name: str | None = None
    counterevidence_file_size: int | None = None
    appeal_id: UUID | None = None
    appeal_grounds: str | None = None
    appeal_status: str | None = None
    appeal_rationale: str | None = None
    appeal_decided_at: datetime | None = None


@dataclass(frozen=True)
class OperationalAnalyticsContext:
    total_ai_flags_generated: int
    total_human_reviews_completed: int
    dismissed_flags_count: int
    confirmed_anomalies_count: int
    mean_review_latency_seconds: float | None


class ExamReportsAccessPort(Protocol):
    async def get_exam_context(
        self, tx: AuthorizationTransaction, exam_id: UUID
    ) -> ExamReportContext | None: ...

    async def is_principal_assigned_to_exam(
        self, tx: AuthorizationTransaction, exam_id: UUID, principal_id: UUID
    ) -> bool: ...


class AttemptReportsAccessPort(Protocol):
    async def get_attempt_context(
        self, tx: AuthorizationTransaction, attempt_id: UUID
    ) -> AttemptReportContext | None: ...

    async def get_continuity_events(
        self, tx: AuthorizationTransaction, attempt_id: UUID
    ) -> list[ContinuityEventSummary]: ...


class IncidentReportsAccessPort(Protocol):
    async def get_exam_metrics(
        self, tx: AuthorizationTransaction, exam_id: UUID
    ) -> tuple[ExamIncidentsMetricsContext, list[UUID]]: ...

    async def get_attempt_incidents(
        self, tx: AuthorizationTransaction, attempt_id: UUID
    ) -> list[IncidentItemContext]: ...

    async def get_institution_analytics(
        self, tx: AuthorizationTransaction, start_time: datetime, end_time: datetime
    ) -> OperationalAnalyticsContext: ...


class AppealsReportsAccessPort(Protocol):
    async def get_incident_adjudications(
        self, tx: AuthorizationTransaction, incident_ids: list[UUID]
    ) -> dict[UUID, IncidentAdjudicationContext]: ...

    async def get_exam_appeals_metrics(
        self, tx: AuthorizationTransaction, incident_ids: list[UUID]
    ) -> tuple[int, int, int]: ...

    async def get_appeals_analytics(
        self, tx: AuthorizationTransaction, start_time: datetime, end_time: datetime
    ) -> tuple[int, int]: ...
