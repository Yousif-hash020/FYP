"""Attempt domain access adapter for alert generation and scoping."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.alerts.ports import (
    AttemptAlertAccessPort,
    AttemptAlertAdmission,
)
from neuroproctor.modules.attempts.models import AttemptRow
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.identity.models import UserSession


class SQLAttemptAlertAccess(AttemptAlertAccessPort):
    """Verifies that an attempt exists and is accessible to staff or student."""

    async def authorize_attempt(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        attempt_id: UUID,
    ) -> AttemptAlertAdmission:
        del current
        row = await access.session.scalar(
            select(AttemptRow).where(
                AttemptRow.institution_id == access.principal.institution_id,
                AttemptRow.id == attempt_id,
            )
        )
        if row is None:
            raise ApiError("RESOURCE_NOT_FOUND", "Attempt not found", 404)

        is_staff = any(
            str(a.role) in {"invigilator", "reviewer", "exam_admin", "university_admin"}
            for a in access.assignments
        )

        if not is_staff and row.student_id != access.principal.id:
            raise ApiError("AUTHORIZATION_DENIED", "Access is not permitted", 403)

        return AttemptAlertAdmission(
            institution_id=row.institution_id,
            attempt_id=row.id,
            exam_id=row.exam_id,
            student_id=row.student_id,
            actor_id=access.principal.id,
            is_staff=is_staff,
        )
