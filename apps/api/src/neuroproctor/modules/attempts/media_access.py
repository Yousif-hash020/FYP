"""Public current media eligibility; no persistence rows cross this owning boundary."""

from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.attempts.models import State, StrictModel, StudentCommand, now
from neuroproctor.modules.attempts.repository import AttemptsTransaction
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.directory.eligibility import DirectoryEligibility
from neuroproctor.modules.exams.attempt_access import AttemptExamAccess
from neuroproctor.modules.identity.models import UserSession

MediaPurpose = Literal["student", "invigilator"]


class MediaEligibility(StrictModel):
    institution_id: UUID
    attempt_id: UUID
    exam_id: UUID
    actor_id: UUID
    student_id: UUID
    lease_generation: int
    policy_version: int
    deadline: datetime
    camera: bool
    screen: bool
    microphone: bool


class AttemptMediaAccess(Protocol):
    async def authorize(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        attempt_id: UUID,
        purpose: MediaPurpose,
        device_id: UUID | None,
        lease_generation: int | None,
    ) -> MediaEligibility: ...


class SQLAttemptMediaAccess:
    def __init__(self, exams: AttemptExamAccess, directory: DirectoryEligibility):
        self.exams, self.directory = exams, directory

    async def authorize(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        attempt_id: UUID,
        purpose: MediaPurpose,
        device_id: UUID | None,
        lease_generation: int | None,
    ) -> MediaEligibility:
        tx = AttemptsTransaction(access, self.exams, self.directory, current)
        row, exam, _ = await tx.row(attempt_id, staff=purpose == "invigilator")
        if purpose == "invigilator":
            await self.exams.invigilator(access, row.exam_id)
        else:
            if device_id is None or lease_generation is None:
                raise ApiError("MEDIA_DEVICE_REQUIRED", "Current device lease is required", 409)
            # Read-only check: never claims/releases a lease or changes workflow state.
            tx.lease(
                row,
                StudentCommand(
                    command_id=attempt_id,
                    expected_revision=row.revision,
                    device_id=device_id,
                    lease_generation=lease_generation,
                ),
            )
        dto = tx.dto(row, exam)
        if (
            exam.status != "published"
            or now() < exam.start_at
            or dto.effective_state != State.ACTIVE
            or not dto.acknowledgement_current
            or row.device_id is None
            or (row.path == "supervised" and not row.alternative_approved)
        ):
            raise ApiError("MEDIA_NOT_ELIGIBLE", "Live media is not currently authorized", 409)
        if not any(
            (
                exam.policy.camera_required,
                exam.policy.screen_required,
                exam.policy.microphone_required,
            )
        ):
            raise ApiError("MEDIA_DISABLED_BY_POLICY", "Live media is disabled by exam policy", 409)
        return MediaEligibility(
            institution_id=access.principal.institution_id,
            attempt_id=row.id,
            exam_id=row.exam_id,
            actor_id=access.principal.id,
            student_id=row.student_id,
            lease_generation=row.lease_generation,
            policy_version=exam.policy_version,
            deadline=exam.end_at,
            camera=exam.policy.camera_required,
            screen=exam.policy.screen_required,
            microphone=exam.policy.microphone_required,
        )
