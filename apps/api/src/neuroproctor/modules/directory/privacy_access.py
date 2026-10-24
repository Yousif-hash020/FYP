from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from neuroproctor.modules.directory.models import PersonRow, SupportRow
from neuroproctor.modules.privacy.ports import DirectoryPrivacyPort


class SQLDirectoryPrivacyAccess(DirectoryPrivacyPort):
    def __init__(self, session_factory: Any = None) -> None:
        self.session_factory = session_factory

    async def get_person_summary(
        self, institution_id: UUID, person_id: UUID
    ) -> dict[str, Any] | None:
        if self.session_factory is None:
            return {"id": str(person_id), "status": "active", "reference": "STU-DEMO"}
        async with self.session_factory() as session:
            stmt = select(PersonRow).where(
                PersonRow.institution_id == institution_id, PersonRow.id == person_id
            )
            row = (await session.execute(stmt)).scalar_one_or_none()
            if not row:
                return None
            return {
                "id": str(row.id),
                "kind": row.kind,
                "display_name": row.display_name,
                "reference": row.reference,
                "status": row.status,
            }

    async def set_supervised_alternative(
        self, institution_id: UUID, person_id: UUID, enabled: bool
    ) -> None:
        if self.session_factory is None:
            return
        async with self.session_factory() as session, session.begin():
            stmt = select(SupportRow).where(
                SupportRow.institution_id == institution_id, SupportRow.person_id == person_id
            )
            row = (await session.execute(stmt)).scalar_one_or_none()
            if row:
                row.supervised_alternative = enabled
            else:
                session.add(
                    SupportRow(
                        person_id=person_id,
                        institution_id=institution_id,
                        requires_support=enabled,
                        supervised_alternative=enabled,
                        revision=1,
                    )
                )

    async def mark_person_erased(self, institution_id: UUID, person_id: UUID) -> None:
        if self.session_factory is None:
            return
        async with self.session_factory() as session, session.begin():
            await session.execute(
                update(PersonRow)
                .where(PersonRow.institution_id == institution_id, PersonRow.id == person_id)
                .values(display_name="Erased Candidate", status="archived")
            )
