"""Exam domain access adapter for human review and appeals staff authorization."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.appeals.ports import ReviewStaffAdmissionPort, StaffReviewAdmission
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.exams.models import ExamRow, InvigilatorRow
from neuroproctor.modules.identity.models import UserSession


class SQLExamAppealsAccess(ReviewStaffAdmissionPort):
    """Verifies that an actor has reviewer, supervisor, or administrative rights for the exam."""

    async def authorize_staff(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        exam_id: UUID,
    ) -> StaffReviewAdmission:
        del current
        exam = await access.session.scalar(
            select(ExamRow).where(
                ExamRow.institution_id == access.principal.institution_id,
                ExamRow.id == exam_id,
            )
        )
        if exam is None:
            raise ApiError("RESOURCE_NOT_FOUND", "Exam not found", 404)

        is_admin = any(
            str(a.role) in {"university_admin", "exam_admin"}
            for a in access.assignments
        )

        assigned = await access.session.scalar(
            select(InvigilatorRow.principal_id).where(
                InvigilatorRow.institution_id == access.principal.institution_id,
                InvigilatorRow.exam_id == exam_id,
                InvigilatorRow.principal_id == access.principal.id,
            )
        )
        is_assigned = assigned is not None
        is_reviewer = is_admin or is_assigned or any(
            str(a.role) in {"reviewer", "invigilator"}
            for a in access.assignments
        )
        is_supervisor = is_admin or any(
            str(a.role) in {"university_admin", "exam_admin"}
            for a in access.assignments
        )

        return StaffReviewAdmission(
            institution_id=exam.institution_id,
            actor_id=access.principal.id,
            is_reviewer=is_reviewer,
            is_supervisor=is_supervisor,
            is_admin=is_admin,
        )
