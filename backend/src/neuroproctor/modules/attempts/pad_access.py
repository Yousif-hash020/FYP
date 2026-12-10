"""Current owning admission for PAD metadata; never capture or source attestation."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.attempts.lifecycle import window
from neuroproctor.modules.attempts.models import Attempt, State, StudentCommand, now
from neuroproctor.modules.attempts.repository import AttemptsTransaction
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.directory.eligibility import DirectoryEligibility
from neuroproctor.modules.exams.attempt_access import AttemptExamAccess
from neuroproctor.modules.identity.models import UserSession


@dataclass(frozen=True)
class PadAdmission:
    attempt: Attempt
    actor_id: UUID
    deadline: datetime


class AttemptPadAccess(Protocol):
    async def authorize(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        attempt_id: UUID,
        device_id: UUID | None,
        lease_generation: int | None,
        *,
        require_live_lease: bool = True,
    ) -> PadAdmission: ...


class SQLAttemptPadAccess:
    def __init__(self, exams: AttemptExamAccess, directory: DirectoryEligibility):
        self.exams, self.directory = exams, directory

    async def authorize(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        attempt_id: UUID,
        device_id: UUID | None,
        lease_generation: int | None,
        *,
        require_live_lease: bool = True,
    ) -> PadAdmission:
        tx = AttemptsTransaction(access, self.exams, self.directory, current)
        row, exam, _ = await tx.row(attempt_id, staff=False)
        tx.ensure_student()
        if not tx.owner(row):
            raise ApiError("AUTHORIZATION_DENIED", "Access is not permitted", 403)
        at = now()
        if current.expires_at <= at.timestamp():
            raise ApiError("IDENTITY_DEACTIVATED", "The current session has expired", 401)
        attempt = tx.dto(row, exam)
        if require_live_lease:
            if device_id is None or lease_generation is None:
                raise ApiError("PAD_DEVICE_REQUIRED", "Current device lease is required", 409)
            # Exact existing session/device lease only; this never claims a lease.
            tx.lease(
                row,
                StudentCommand(
                    command_id=attempt_id,
                    expected_revision=row.revision,
                    device_id=device_id,
                    lease_generation=lease_generation,
                ),
            )
            window(at, exam.start_at, exam.end_at)
            if (
                exam.status != "published"
                or attempt.path != "standard"
                or not exam.policy.camera_required
                or attempt.effective_state not in {State.READY, State.ACTIVE}
                or not attempt.acknowledgement_current
                or (attempt.effective_state == State.ACTIVE and at < exam.start_at)
            ):
                raise ApiError("PAD_NOT_ELIGIBLE", "PAD metadata is not currently authorized", 409)
        deadlines = [
            exam.end_at,
            at + timedelta(seconds=10),
            datetime.fromtimestamp(current.expires_at, UTC),
        ]
        if row.last_seen_at is not None:
            deadlines.append(row.last_seen_at + timedelta(seconds=60))
        return PadAdmission(attempt, access.principal.id, min(deadlines))
