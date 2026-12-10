"""Current owning admission for temporal monitoring rules and signals evaluation."""

from typing import Protocol
from uuid import UUID

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.attempts.models import now
from neuroproctor.modules.attempts.repository import AttemptsTransaction
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.directory.eligibility import DirectoryEligibility
from neuroproctor.modules.exams.attempt_access import AttemptExamAccess
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.temporal.ports import AttemptTemporalAdmission, ExamTemporalAdmission


class AttemptTemporalAccess(Protocol):
    async def authorize(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        attempt_id: UUID,
        *,
        require_staff: bool = False,
    ) -> AttemptTemporalAdmission: ...

    async def authorize_exam(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        exam_id: UUID,
        *,
        require_staff: bool = False,
    ) -> ExamTemporalAdmission: ...


class SQLAttemptTemporalAccess:
    def __init__(self, exams: AttemptExamAccess, directory: DirectoryEligibility):
        self.exams, self.directory = exams, directory

    async def authorize(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        attempt_id: UUID,
        *,
        require_staff: bool = False,
    ) -> AttemptTemporalAdmission:
        tx = AttemptsTransaction(access, self.exams, self.directory, current)
        is_staff = any(
            str(a.role) in {"invigilator", "reviewer", "exam_admin", "university_admin"}
            for a in access.assignments
        )
        if require_staff and not is_staff:
            raise ApiError(
                "AUTHORIZATION_DENIED", "Temporal signals review requires staff role", 403
            )
        row, exam, _ = await tx.row(attempt_id, staff=is_staff)
        if not is_staff:
            tx.ensure_student()
            if not tx.owner(row):
                raise ApiError("AUTHORIZATION_DENIED", "Access is not permitted", 403)
        at = now()
        if current.expires_at <= at.timestamp():
            raise ApiError("IDENTITY_DEACTIVATED", "The current session has expired", 401)
        attempt = tx.dto(row, exam)
        return AttemptTemporalAdmission(
            institution_id=attempt.institution_id,
            attempt_id=attempt.id,
            exam_id=attempt.exam.id,
            student_id=attempt.student_id,
            actor_id=access.principal.id,
            is_staff=is_staff,
            status=str(attempt.state),
        )

    async def authorize_exam(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        exam_id: UUID,
        *,
        require_staff: bool = False,
    ) -> ExamTemporalAdmission:
        is_staff = any(
            str(a.role) in {"invigilator", "reviewer", "exam_admin", "university_admin"}
            for a in access.assignments
        )
        if require_staff and not is_staff:
            raise ApiError("AUTHORIZATION_DENIED", "Policy modification requires staff role", 403)
        at = now()
        if current.expires_at <= at.timestamp():
            raise ApiError("IDENTITY_DEACTIVATED", "The current session has expired", 401)
        return ExamTemporalAdmission(
            institution_id=access.principal.institution_id,
            exam_id=exam_id,
            actor_id=access.principal.id,
            is_staff=is_staff,
        )
