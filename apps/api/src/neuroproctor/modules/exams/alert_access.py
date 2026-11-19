"""Exam domain access adapter for assigned invigilator alert subscriptions."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.alerts.ports import (
    ExamAlertAccessPort,
    ExamInvigilatorAdmission,
)
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.exams.models import ExamRow, InvigilatorRow
from neuroproctor.modules.identity.models import UserSession


class SQLExamAlertAccess(ExamAlertAccessPort):
    (
        """Verifies that an invigilator is assigned to the """
        """exam or has institutional administrative rights."""
    )

    async def authorize_exam(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        exam_id: UUID,
    ) -> ExamInvigilatorAdmission:
        del current
        # 1. Verify exam exists and belongs to tenant
        exam = await access.session.scalar(
            select(ExamRow).where(
                ExamRow.institution_id == access.principal.institution_id,
                ExamRow.id == exam_id,
            )
        )
        if exam is None:
            raise ApiError("RESOURCE_NOT_FOUND", "Exam not found", 404)

        # 2. Check administrative roles
        is_admin = any(
            str(a.role) in {"exam_admin", "university_admin"} for a in access.assignments
        )

        # 3. Check invigilator assignment
        assigned = await access.session.scalar(
            select(InvigilatorRow.principal_id).where(
                InvigilatorRow.institution_id == access.principal.institution_id,
                InvigilatorRow.exam_id == exam_id,
                InvigilatorRow.principal_id == access.principal.id,
            )
        )
        is_assigned = assigned is not None

        if not is_admin and not is_assigned:
            raise ApiError(
                "AUTHORIZATION_DENIED",
                "Access to exam alerts is restricted to assigned invigilators",
                403,
            )

        return ExamInvigilatorAdmission(
            institution_id=access.principal.institution_id,
            exam_id=exam_id,
            actor_id=access.principal.id,
            is_assigned=is_assigned,
            is_admin=is_admin,
        )
