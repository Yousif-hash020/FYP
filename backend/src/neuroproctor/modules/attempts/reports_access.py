"""Attempt domain access adapter for reports and analytics."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select

from neuroproctor.modules.attempts.models import AttemptRow, EventRow
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.reports.contracts import ContinuityEventSummary
from neuroproctor.modules.reports.ports import AttemptReportContext, AttemptReportsAccessPort


class SQLAttemptReportsAccess(AttemptReportsAccessPort):
    """Provides attempt metadata and continuity history for reports."""

    async def get_attempt_context(
        self, tx: AuthorizationTransaction, attempt_id: UUID
    ) -> AttemptReportContext | None:
        attempt = await tx.session.scalar(
            select(AttemptRow).where(
                AttemptRow.institution_id == tx.principal.institution_id,
                AttemptRow.id == attempt_id,
            )
        )
        if attempt is None:
            return None

        duration: float | None = None
        if attempt.started_at is not None:
            end = attempt.ended_at or datetime.now(UTC)
            duration = max(0.0, (end - attempt.started_at).total_seconds())

        return AttemptReportContext(
            attempt_id=attempt.id,
            exam_id=attempt.exam_id,
            student_id=attempt.student_id,
            student_name=f"Candidate {attempt.student_id}",
            status=attempt.state,
            started_at=attempt.started_at,
            ended_at=attempt.ended_at,
            duration_seconds=duration,
        )

    async def get_continuity_events(
        self, tx: AuthorizationTransaction, attempt_id: UUID
    ) -> list[ContinuityEventSummary]:
        events = await tx.session.scalars(
            select(EventRow)
            .where(
                EventRow.institution_id == tx.principal.institution_id,
                EventRow.attempt_id == attempt_id,
            )
            .order_by(EventRow.created_at.asc())
        )
        results: list[ContinuityEventSummary] = []
        for e in events:
            if e.to_state in {
                "DISCONNECTED",
                "INTERRUPTED",
                "CHECK_IN",
                "ACTIVE",
                "ENDED",
                "SUBMITTED",
            }:
                results.append(
                    ContinuityEventSummary(
                        stream_id=str(attempt_id),
                        event_type=e.reason or e.to_state,
                        timestamp=e.created_at,
                        details={"from_state": e.from_state, "to_state": e.to_state},
                    )
                )
        return results
