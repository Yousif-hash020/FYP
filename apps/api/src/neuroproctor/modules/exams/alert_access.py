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
        role_candidates = {
            str(getattr(access.principal, "role", "")),
            str(getattr(current, "role", "")),
            *(str(a.role) for a in access.assignments),
        }
        is_admin = bool(role_candidates & {"exam_admin", "university_admin", "admin"})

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

        # 2. Resilient SQLite development fallback via DemoUniversityStore
        from neuroproctor.modules.demo_university.store import DemoUniversityStore

        store = DemoUniversityStore.get_instance()
        target_tenant = (
            access.principal.institution_id
            if isinstance(access.principal.institution_id, UUID)
            else UUID(str(access.principal.institution_id))
        )
        target_exam = exam_id if isinstance(exam_id, UUID) else UUID(str(exam_id))
        demo_exam = next((e for e in store.exams if e.id == target_exam), None)
        if demo_exam is None:
            raise ApiError("RESOURCE_NOT_FOUND", "Exam not found", 404)
        if demo_exam.institution_id != target_tenant:
            raise ApiError(
                "AUTHORIZATION_DENIED",
                "Exam does not belong to authorized institution",
                403,
            )

        assigned = any(
            gs.institution_id == target_tenant
            and gs.exam_id == target_exam
            and gs.primary_invigilator_id == access.principal.id
            for gs in store.group_sessions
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
