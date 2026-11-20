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
        is_staff = any(
            str(a.role) in {"invigilator", "reviewer", "exam_admin", "university_admin"}
            for a in access.assignments
        )

        try:
            row = await access.session.scalar(
                select(AttemptRow).where(
                    AttemptRow.institution_id == access.principal.institution_id,
                    AttemptRow.id == attempt_id,
                )
            )
            if row is not None:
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
        except ApiError:
            raise
        except Exception:
            from neuroproctor.common.database import is_production_mode
            if is_production_mode():
                raise

        from neuroproctor.modules.demo_university.persistence import DatabaseManager
        from neuroproctor.modules.demo_university.models import DemoSessionRow

        with DatabaseManager.get_instance().session_scope() as session:
            target_tenant = (
                access.principal.institution_id
                if isinstance(access.principal.institution_id, UUID)
                else UUID(str(access.principal.institution_id))
            )
            target_attempt = attempt_id if isinstance(attempt_id, UUID) else UUID(str(attempt_id))
            demo_session = session.get(DemoSessionRow, target_attempt)
            if demo_session is None:
                raise ApiError("RESOURCE_NOT_FOUND", "Attempt not found", 404)
            if demo_session.institution_id != target_tenant:
                raise ApiError("AUTHORIZATION_DENIED", "Access is not permitted", 403)
            if not is_staff and demo_session.student_id != access.principal.id:
                raise ApiError("AUTHORIZATION_DENIED", "Access is not permitted", 403)

            return AttemptAlertAdmission(
                institution_id=demo_session.institution_id,
                attempt_id=demo_session.id,
                exam_id=demo_session.exam_id,
                student_id=demo_session.student_id,
                actor_id=access.principal.id,
                is_staff=is_staff,
            )
