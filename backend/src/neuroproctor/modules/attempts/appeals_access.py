"""Attempt domain access adapter for student counterevidence and appeal submissions."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.appeals.ports import StudentAppealAdmission, StudentAppealAdmissionPort
from neuroproctor.modules.attempts.models import AttemptRow
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.identity.models import UserSession


class SQLAttemptAppealsAccess(StudentAppealAdmissionPort):
    """Verifies student ownership of the attempt for counterevidence and appeal actions."""

    async def authorize_student(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        attempt_id: UUID,
    ) -> StudentAppealAdmission:
        del current
        row = await access.session.scalar(
            select(AttemptRow).where(
                AttemptRow.institution_id == access.principal.institution_id,
                AttemptRow.id == attempt_id,
            )
        )
        if row is None:
            raise ApiError("RESOURCE_NOT_FOUND", "Attempt not found", 404)

        is_admin = any(
            str(a.role) in {"university_admin", "exam_admin"} for a in access.assignments
        )
        is_student = row.student_id == access.principal.id

        if not is_student and not is_admin:
            raise ApiError(
                "AUTHORIZATION_DENIED", "Access is restricted to the exam candidate", 403
            )

        return StudentAppealAdmission(
            institution_id=row.institution_id,
            actor_id=access.principal.id,
            student_id=row.student_id,
            is_student=is_student,
            is_admin=is_admin,
        )
