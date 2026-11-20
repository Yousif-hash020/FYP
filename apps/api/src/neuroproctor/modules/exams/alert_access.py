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
        is_admin = any(
            str(a.role) in {"exam_admin", "university_admin"} for a in access.assignments
        )

        try:
            # 1. Verify exam exists and belongs to tenant in primary PostgreSQL
            exam = await access.session.scalar(
                select(ExamRow).where(
                    ExamRow.institution_id == access.principal.institution_id,
                    ExamRow.id == exam_id,
                )
            )
            if exam is not None:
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
        except ApiError:
            raise
        except Exception:
            from neuroproctor.common.database import is_production_mode
            if is_production_mode():
                raise

        # 2. Resilient SQLite development fallback via DatabaseManager
        from neuroproctor.modules.demo_university.persistence import DatabaseManager
        from neuroproctor.modules.demo_university.models import DemoExamRow, DemoGroupSessionRow

        with DatabaseManager.get_instance().session_scope() as session:
            target_tenant = (
                access.principal.institution_id
                if isinstance(access.principal.institution_id, UUID)
                else UUID(str(access.principal.institution_id))
            )
            target_exam = exam_id if isinstance(exam_id, UUID) else UUID(str(exam_id))
            demo_exam = session.get(DemoExamRow, target_exam)
            if demo_exam is None:
                raise ApiError("RESOURCE_NOT_FOUND", "Exam not found", 404)
            if demo_exam.institution_id != target_tenant:
                raise ApiError(
                    "AUTHORIZATION_DENIED",
                    "Exam does not belong to authorized institution",
                    403,
                )

            assigned = (
                session.scalar(
                    select(DemoGroupSessionRow.id).where(
                        DemoGroupSessionRow.institution_id == target_tenant,
                        DemoGroupSessionRow.exam_id == target_exam,
                        DemoGroupSessionRow.primary_invigilator_id == access.principal.id,
                    )
                )
                is not None
            )

            if not is_admin and not assigned:
                raise ApiError(
                    "AUTHORIZATION_DENIED",
                    "Access to exam alerts is restricted to assigned invigilators",
                    403,
                )

            return ExamInvigilatorAdmission(
                institution_id=target_tenant,
                exam_id=target_exam,
                actor_id=access.principal.id,
                is_assigned=assigned,
                is_admin=is_admin,
            )
