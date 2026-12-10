"""Attempt domain access adapter for session intelligence and Q&A."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select

from neuroproctor.modules.attempts.models import AttemptRow, EventRow
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.intelligence.ports import (
    AttemptSessionAccessPort,
    AttemptSessionContext,
    ContinuityFact,
)


class SQLAttemptIntelligenceAccess(AttemptSessionAccessPort):
    """Provides attempt lifecycle facts and continuity events without model leakage."""

    async def get_attempt_context(
        self, tx: AuthorizationTransaction, attempt_id: UUID
    ) -> AttemptSessionContext | None:
        attempt = await tx.session.scalar(
            select(AttemptRow).where(
                AttemptRow.institution_id == tx.principal.institution_id,
                AttemptRow.id == attempt_id,
            )
        )
        if attempt is None:
            return None

        duration: float = 0.0
        if attempt.started_at is not None:
            end = attempt.ended_at or datetime.now(UTC)
            duration = max(0.0, (end - attempt.started_at).total_seconds())

        return AttemptSessionContext(
            attempt_id=attempt.id,
            exam_id=attempt.exam_id,
            student_id=attempt.student_id,
            student_name=f"Candidate {attempt.student_id}",
            attempt_status=attempt.state,
            started_at=attempt.started_at,
            ended_at=attempt.ended_at,
            duration_seconds=duration,
        )

    async def get_continuity_facts(
        self, tx: AuthorizationTransaction, attempt_id: UUID
    ) -> list[ContinuityFact]:
        events = list(
            await tx.session.scalars(
                select(EventRow)
                .where(
                    EventRow.institution_id == tx.principal.institution_id,
                    EventRow.attempt_id == attempt_id,
                )
                .order_by(EventRow.created_at.asc())
            )
        )
        facts: list[ContinuityFact] = []
        for e in events:
            if e.to_state in {
                "DISCONNECTED",
                "INTERRUPTED",
                "CHECK_IN",
                "ACTIVE",
                "ENDED",
                "SUBMITTED",
            }:
                facts.append(
                    ContinuityFact(
                        stream_id=str(attempt_id),
                        event_type=e.reason or e.to_state,
                        timestamp=e.created_at,
                        details={"from_state": e.from_state, "to_state": e.to_state},
                    )
                )
        return facts

    async def is_actor_authorized(
        self, tx: AuthorizationTransaction, attempt_id: UUID, principal_id: UUID
    ) -> tuple[bool, str]:
        is_admin = any(
            role in {"university_admin", "admin", "exam_admin"}
            for role in (str(getattr(tx.principal, "role", "")),)
        ) or any(
            getattr(a, "role", "") in {"university_admin", "admin", "exam_admin"}
            for a in getattr(tx, "assignments", [])
        )
        if is_admin:
            return True, "admin"

        attempt = await tx.session.scalar(
            select(AttemptRow).where(
                AttemptRow.institution_id == tx.principal.institution_id,
                AttemptRow.id == attempt_id,
            )
        )
        if attempt is None:
            return False, "unauthorized"

        if attempt.student_id == principal_id:
            return True, "student"

        is_proctor = any(
            role in {"proctor", "invigilator", "reviewer"}
            for role in (str(getattr(tx.principal, "role", "")),)
        ) or any(
            getattr(a, "role", "") in {"proctor", "invigilator", "reviewer"}
            for a in getattr(tx, "assignments", [])
        )
        if is_proctor:
            return True, "proctor"

        return False, "unauthorized"
