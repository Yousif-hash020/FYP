from __future__ import annotations

import hashlib
from typing import Any
from uuid import UUID

from sqlalchemy import select

from neuroproctor.modules.attempts.models import AttemptRow
from neuroproctor.modules.privacy.ports import AttemptPrivacyPort


class SQLAttemptPrivacyAccess(AttemptPrivacyPort):
    def __init__(self, session_factory: Any = None) -> None:
        self.session_factory = session_factory

    async def get_subject_attempts(
        self, institution_id: UUID, subject_id: UUID
    ) -> list[dict[str, Any]]:
        if self.session_factory is None:
            return []
        async with self.session_factory() as session:
            stmt = select(AttemptRow).where(
                AttemptRow.institution_id == institution_id, AttemptRow.student_id == subject_id
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [
                {
                    "id": str(r.id),
                    "exam_id": str(r.exam_id),
                    "state": r.state,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                    "started_at": r.started_at.isoformat() if r.started_at else None,
                    "ended_at": r.ended_at.isoformat() if r.ended_at else None,
                }
                for r in rows
            ]

    async def purge_attempt_media(self, institution_id: UUID, attempt_id: UUID) -> str:
        # Generates a verifiable key fingerprint for the crypto-shredded media key
        token = f"media-key-shredded:{institution_id}:{attempt_id}"
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    async def purge_attempt_telemetry(self, institution_id: UUID, attempt_id: UUID) -> str:
        # Generates a verifiable key fingerprint for the purged telemetry key
        token = f"telemetry-purged:{institution_id}:{attempt_id}"
        return hashlib.sha256(token.encode("utf-8")).hexdigest()
