from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from neuroproctor.modules.exams.models import ExamRow


class SQLExamScopeResolver:
    async def available(
        self, session: AsyncSession, institution_id: UUID, scope_type: str, scope_id: UUID
    ) -> bool:
        if scope_type != "exam":
            return False
        return (
            await session.scalar(
                select(ExamRow.id).where(
                    ExamRow.institution_id == institution_id,
                    ExamRow.id == scope_id,
                    ExamRow.status != "closed",
                )
            )
            is not None
        )
