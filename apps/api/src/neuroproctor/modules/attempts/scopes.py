from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from neuroproctor.modules.attempts.models import AttemptRow
from neuroproctor.modules.authorization.scopes import ScopeResolver


class SQLAttemptScopeResolver:
    def __init__(self, exams: ScopeResolver):
        self.exams = exams

    async def available(
        self, session: AsyncSession, institution_id: UUID, scope_type: str, scope_id: UUID
    ) -> bool:
        if scope_type == "exam":
            return await self.exams.available(session, institution_id, scope_type, scope_id)
        if scope_type != "attempt":
            return False
        eid = await session.scalar(
            select(AttemptRow.exam_id).where(
                AttemptRow.institution_id == institution_id,
                AttemptRow.id == scope_id,
                AttemptRow.state.not_in(["SUBMITTED", "ENDED"]),
            )
        )
        return eid is not None and await self.exams.available(session, institution_id, "exam", eid)
