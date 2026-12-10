"""Exam domain access adapter for assigned invigilator alert subscriptions."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.sql.elements import ColumnElement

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

        # 2. Resilient SQLite development fallback via persistent database & DemoUniversityStore
        from neuroproctor.modules.demo_university.persistence import DatabaseManager
        from neuroproctor.modules.demo_university.models import DemoExam, DemoExamRow, DemoGroupSessionRow
        from neuroproctor.modules.invigilators.models import InvigilatorCredentialRow
        from neuroproctor.modules.demo_university.store import DemoUniversityStore

        store = DemoUniversityStore.get_instance()
        target_tenant = (
            access.principal.institution_id
            if isinstance(access.principal.institution_id, UUID)
            else UUID(str(access.principal.institution_id))
        )
        target_exam = exam_id if isinstance(exam_id, UUID) else UUID(str(exam_id))

        with DatabaseManager.get_instance().session_scope() as db_session:
            demo_exam: DemoExamRow | DemoExam | None = db_session.scalar(
                select(DemoExamRow).where(
                    DemoExamRow.id == target_exam,
                    DemoExamRow.institution_id == target_tenant,
                )
            )
            if demo_exam is None:
                demo_exam = next((e for e in store.exams if e.id == target_exam and e.institution_id == target_tenant), None)

            if demo_exam is None:
                raise ApiError("RESOURCE_NOT_FOUND", "Exam not found", 404)

            # Build all candidate principal/invigilator IDs for current user
            target_ids: set[UUID] = set()
            if access.principal and access.principal.id:
                target_ids.add(access.principal.id if isinstance(access.principal.id, UUID) else UUID(str(access.principal.id)))
            if getattr(current, "subject", None):
                try:
                    target_ids.add(UUID(str(current.subject)))
                except Exception:
                    pass

            cred_conds: list[ColumnElement[bool]] = []
            current_email = getattr(current, "email", None)
            if isinstance(current_email, str) and current_email:
                cred_conds.append(func.lower(InvigilatorCredentialRow.email) == current_email.lower().strip())
            if getattr(current, "subject", None):
                try:
                    sub_uuid = UUID(str(current.subject))
                    cred_conds.append(InvigilatorCredentialRow.id == sub_uuid)
                    cred_conds.append(InvigilatorCredentialRow.invigilator_id == sub_uuid)
                except Exception:
                    pass

            if cred_conds:
                invig_cred = db_session.scalar(
                    select(InvigilatorCredentialRow).where(
                        InvigilatorCredentialRow.institution_id == target_tenant,
                        or_(*cred_conds),
                    )
                )
                if invig_cred:
                    target_ids.add(invig_cred.id if isinstance(invig_cred.id, UUID) else UUID(str(invig_cred.id)))
                    if invig_cred.invigilator_id:
                        target_ids.add(invig_cred.invigilator_id if isinstance(invig_cred.invigilator_id, UUID) else UUID(str(invig_cred.invigilator_id)))

            # Check assignment in database group sessions
            fallback_assigned = False
            if is_admin:
                fallback_assigned = True
            else:
                db_assigned = db_session.scalar(
                    select(DemoGroupSessionRow.id).where(
                        DemoGroupSessionRow.institution_id == target_tenant,
                        DemoGroupSessionRow.exam_id == target_exam,
                        DemoGroupSessionRow.primary_invigilator_id.in_(list(target_ids)),
                    )
                )
                if db_assigned is not None:
                    fallback_assigned = True
                else:
                    fallback_assigned = any(
                        gs.institution_id == target_tenant
                        and gs.exam_id == target_exam
                        and gs.primary_invigilator_id in target_ids
                        for gs in store.group_sessions
                    )

            if not is_admin and not fallback_assigned:
                raise ApiError(
                    "AUTHORIZATION_DENIED",
                    "Access to exam alerts is restricted to assigned invigilators",
                    403,
                )

            return ExamInvigilatorAdmission(
                institution_id=target_tenant,
                exam_id=target_exam,
                actor_id=access.principal.id,
                is_assigned=fallback_assigned,
                is_admin=is_admin,
            )
