"""Owning-domain recording/review port; no persistence rows exported."""

from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.attempts.models import AttemptRow, State, now
from neuroproctor.modules.attempts.repository import AttemptsTransaction
from neuroproctor.modules.authorization.policy import Action, Resource, permits, require
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.directory.eligibility import DirectoryEligibility
from neuroproctor.modules.exams.attempt_access import AttemptExamAccess
from neuroproctor.modules.identity.models import UserSession

RecordingSource = Literal["camera", "microphone", "screen_share"]


class RecordingEligibility(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    institution_id: UUID
    attempt_id: UUID
    exam_id: UUID
    student_id: UUID
    policy_version: int
    deadline: datetime
    retention_days: int


class AttemptEvidenceAccess(Protocol):
    async def student_status(
        self, access: AuthorizationTransaction, current: UserSession, attempt_id: UUID
    ) -> None: ...
    async def record(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        attempt_id: UUID,
        source: RecordingSource,
    ) -> RecordingEligibility: ...
    async def review(
        self, access: AuthorizationTransaction, attempt_id: UUID, exam_id: UUID
    ) -> None: ...
    async def manage(
        self, access: AuthorizationTransaction, attempt_id: UUID, exam_id: UUID
    ) -> None: ...

    async def metadata(
        self, access: AuthorizationTransaction, attempt_id: UUID, exam_id: UUID
    ) -> None: ...

    async def stop(
        self, access: AuthorizationTransaction, attempt_id: UUID, exam_id: UUID
    ) -> None: ...


class SQLAttemptEvidenceAccess:
    def __init__(self, exams: AttemptExamAccess, directory: DirectoryEligibility):
        self.exams, self.directory = exams, directory

    async def student_status(
        self, access: AuthorizationTransaction, current: UserSession, attempt_id: UUID
    ) -> None:
        tx = AttemptsTransaction(access, self.exams, self.directory, current)
        await tx.row(attempt_id, staff=False)

    async def record(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        attempt_id: UUID,
        source: RecordingSource,
    ) -> RecordingEligibility:
        tx = AttemptsTransaction(access, self.exams, self.directory, current)
        row, exam, _ = await tx.row(attempt_id, staff=True)
        await self.exams.invigilator(access, row.exam_id)
        dto = tx.dto(row, exam)
        if (
            exam.status != "published"
            or not exam.start_at <= now() < exam.end_at
            or dto.effective_state != State.ACTIVE
            or not dto.acknowledgement_current
        ):
            raise ApiError(
                "RECORDING_WINDOW_CLOSED", "Recording requires an active authorized attempt", 409
            )
        allowed = {
            "camera": exam.policy.camera_required,
            "microphone": exam.policy.microphone_required,
            "screen_share": exam.policy.screen_required,
        }
        if (
            not exam.policy.recording_allowed
            or not exam.policy.recording_notice
            or not allowed[source]
        ):
            raise ApiError(
                "RECORDING_DISABLED_BY_POLICY", "Recording is disabled by exam policy", 409
            )
        return RecordingEligibility(
            institution_id=access.principal.institution_id,
            attempt_id=attempt_id,
            exam_id=row.exam_id,
            student_id=row.student_id,
            policy_version=exam.policy_version,
            deadline=exam.end_at,
            retention_days=exam.policy.recording_retention_days,
        )

    async def _anchor(
        self, access: AuthorizationTransaction, attempt_id: UUID, exam_id: UUID
    ) -> None:
        row = await access.session.scalar(
            select(AttemptRow.id).where(
                AttemptRow.institution_id == access.principal.institution_id,
                AttemptRow.id == attempt_id,
                AttemptRow.exam_id == exam_id,
            )
        )
        if row is None:
            raise ApiError("RESOURCE_NOT_FOUND", "Evidence scope is unavailable", 404)

    async def metadata(
        self, access: AuthorizationTransaction, attempt_id: UUID, exam_id: UUID
    ) -> None:
        await self._anchor(access, attempt_id, exam_id)
        resource = Resource(
            institution_id=access.principal.institution_id,
            id=attempt_id,
            attempt_id=attempt_id,
            exam_id=exam_id,
        )
        if permits(access.principal, access.assignments, Action.INCIDENT_REVIEW, resource):
            return
        require(access.principal, access.assignments, Action.EXAM_READ, resource)
        if not permits(access.principal, access.assignments, Action.EXAM_MANAGE, resource):
            await self.exams.invigilator(access, exam_id)

    async def stop(self, access: AuthorizationTransaction, attempt_id: UUID, exam_id: UUID) -> None:
        await self._anchor(access, attempt_id, exam_id)
        resource = Resource(
            institution_id=access.principal.institution_id,
            id=attempt_id,
            attempt_id=attempt_id,
            exam_id=exam_id,
        )
        if not permits(access.principal, access.assignments, Action.EXAM_MANAGE, resource):
            await self.exams.invigilator(access, exam_id)

    async def review(
        self, access: AuthorizationTransaction, attempt_id: UUID, exam_id: UUID
    ) -> None:
        await self._anchor(access, attempt_id, exam_id)
        require(
            access.principal,
            access.assignments,
            Action.INCIDENT_REVIEW,
            Resource(
                institution_id=access.principal.institution_id,
                id=attempt_id,
                attempt_id=attempt_id,
                exam_id=exam_id,
            ),
        )

    async def manage(
        self, access: AuthorizationTransaction, attempt_id: UUID, exam_id: UUID
    ) -> None:
        await self._anchor(access, attempt_id, exam_id)
        resource = Resource(
            institution_id=access.principal.institution_id,
            id=attempt_id,
            attempt_id=attempt_id,
            exam_id=exam_id,
        )
        if not permits(access.principal, access.assignments, Action.EXAM_MANAGE, resource):
            raise ApiError("AUTHORIZATION_DENIED", "Evidence management is not permitted", 403)
