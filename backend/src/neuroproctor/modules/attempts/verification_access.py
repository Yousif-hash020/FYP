"""Current owner admission for verification metadata; no capture or row export."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID

from sqlalchemy import func, select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.attempts.lifecycle import window
from neuroproctor.modules.attempts.models import (
    Attempt,
    EventRow,
    LiveRequestRow,
    State,
    StudentCommand,
    now,
)
from neuroproctor.modules.attempts.repository import AttemptsTransaction
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.directory.eligibility import DirectoryEligibility
from neuroproctor.modules.exams.attempt_access import AttemptExamAccess
from neuroproctor.modules.identity.models import UserSession


@dataclass(frozen=True)
class VerificationAdmission:
    attempt: Attempt
    actor_id: UUID
    deadline: datetime
    reconnect_id: UUID | None = None
    reconnect_generation: int = 0
    staff_request_id: UUID | None = None
    staff_expires_at: datetime | None = None


class AttemptVerificationAccess(Protocol):
    async def authorize(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        attempt_id: UUID,
        device_id: UUID | None,
        lease_generation: int | None,
        *,
        require_live_lease: bool = True,
    ) -> VerificationAdmission: ...


class SQLAttemptVerificationAccess:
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
    ) -> VerificationAdmission:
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
                raise ApiError(
                    "VERIFICATION_DEVICE_REQUIRED", "Current device lease is required", 409
                )
            # This checks the real session fingerprint without claiming/releasing a lease.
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
                or attempt.effective_state not in {State.CHECK_IN, State.READY, State.ACTIVE}
                or not attempt.acknowledgement_current
                or (attempt.effective_state == State.ACTIVE and at < exam.start_at)
            ):
                raise ApiError(
                    "VERIFICATION_NOT_ELIGIBLE", "Verification is not currently authorized", 409
                )

        deadlines = [
            exam.end_at,
            at + timedelta(seconds=30),
            datetime.fromtimestamp(current.expires_at, UTC),
        ]
        if row.last_seen_at is not None:
            deadlines.append(row.last_seen_at + timedelta(seconds=60))
        # These immutable events, not a submitted counter or an ACTIVE rejoin retry,
        # establish reconnect identity. A supervised recovery is a distinct action.
        rejoined = (
            EventRow.institution_id == access.principal.institution_id,
            EventRow.attempt_id == row.id,
            EventRow.from_state == State.DISCONNECTED,
            EventRow.to_state == State.ACTIVE,
            EventRow.reason == "REJOIN",
        )
        reconnect_id = await access.session.scalar(
            select(EventRow.id)
            .where(*rejoined)
            .order_by(EventRow.created_at.desc(), EventRow.id.desc())
            .limit(1)
        )
        reconnect_generation = await access.session.scalar(
            select(func.count()).select_from(EventRow).where(*rejoined)
        )
        staff_request: LiveRequestRow | None = None
        if attempt.effective_state == State.ACTIVE and exam.policy.live_requests_allowed:
            staff_request = await access.session.scalar(
                select(LiveRequestRow)
                .where(
                    LiveRequestRow.institution_id == access.principal.institution_id,
                    LiveRequestRow.attempt_id == row.id,
                    LiveRequestRow.kind == "reverification",
                    LiveRequestRow.policy_version == exam.policy_version,
                    LiveRequestRow.expires_at > at,
                )
                .order_by(LiveRequestRow.created_at.desc(), LiveRequestRow.id.desc())
                .limit(1)
            )
        return VerificationAdmission(
            attempt=attempt,
            actor_id=access.principal.id,
            deadline=min(deadlines),
            reconnect_id=reconnect_id,
            reconnect_generation=reconnect_generation or 0,
            staff_request_id=staff_request.id if staff_request else None,
            staff_expires_at=staff_request.expires_at if staff_request else None,
        )
