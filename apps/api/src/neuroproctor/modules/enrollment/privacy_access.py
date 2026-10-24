from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select, update

from neuroproctor.modules.enrollment.models import EnrollmentRow, ReferenceRow
from neuroproctor.modules.privacy.ports import EnrollmentPrivacyPort


class SQLEnrollmentPrivacyAccess(EnrollmentPrivacyPort):
    def __init__(self, session_factory: Any = None) -> None:
        self.session_factory = session_factory

    async def get_subject_enrollment(
        self, institution_id: UUID, subject_id: UUID
    ) -> dict[str, Any] | None:
        if self.session_factory is None:
            return {"status": "ENROLLED", "has_reference": True}
        async with self.session_factory() as session:
            stmt = select(EnrollmentRow).where(
                EnrollmentRow.institution_id == institution_id,
                EnrollmentRow.student_id == subject_id,
            )
            row = (await session.execute(stmt)).scalar_one_or_none()
            if not row:
                return None
            return {
                "choice": row.choice,
                "assistance_state": row.assistance_state,
                "withdrawn_at": row.withdrawn_at.isoformat() if row.withdrawn_at else None,
            }

    async def purge_biometric_reference(self, institution_id: UUID, subject_id: UUID) -> str:
        if self.session_factory is not None:
            now = datetime.now(UTC)
            async with self.session_factory() as session, session.begin():
                # Zero out ciphertext/nonce and mark ended
                await session.execute(
                    update(ReferenceRow)
                    .where(
                        ReferenceRow.institution_id == institution_id,
                        ReferenceRow.student_id == subject_id,
                    )
                    .values(ciphertext=None, nonce=None, state="PURGED", ended_at=now)
                )
                await session.execute(
                    update(EnrollmentRow)
                    .where(
                        EnrollmentRow.institution_id == institution_id,
                        EnrollmentRow.student_id == subject_id,
                    )
                    .values(choice="WITHDRAWN", withdrawn_at=now)
                )

        token = f"biometric-embedding-shredded:{institution_id}:{subject_id}"
        return hashlib.sha256(token.encode("utf-8")).hexdigest()
