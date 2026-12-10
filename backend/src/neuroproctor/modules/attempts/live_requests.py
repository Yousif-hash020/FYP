"""Policy-gated notices; acknowledging a request never verifies identity."""

import hashlib
import hmac
from typing import Literal, cast
from uuid import UUID

from sqlalchemy import func, select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.attempts.models import (
    AttemptRow,
    LiveRequest,
    LiveRequestBody,
    LiveRequestRow,
    State,
    now,
)
from neuroproctor.modules.attempts.repository import AttemptsTransaction
from neuroproctor.modules.exams.models import Exam


async def authorize(
    tx: AttemptsTransaction, attempt_id: UUID, *, staff: bool
) -> tuple[AttemptRow, Exam]:
    row, exam, _ = await tx.row(attempt_id, staff=staff)
    if staff:
        await tx.exams.invigilator(tx.access, row.exam_id)
    dto = tx.dto(row, exam)
    if (
        exam.status != "published"
        or not exam.start_at <= now() < exam.end_at
        or dto.effective_state != State.ACTIVE
        or not dto.acknowledgement_current
    ):
        raise ApiError("LIVE_REQUEST_WINDOW_CLOSED", "Live requests require an active attempt", 409)
    if not exam.policy.live_requests_allowed:
        raise ApiError("LIVE_REQUEST_DISABLED", "Live requests are disabled by exam policy", 409)
    return row, exam


def dto(row: LiveRequestRow) -> LiveRequest:
    return LiveRequest(
        id=row.id,
        attempt_id=row.attempt_id,
        kind=cast(Literal["message", "reverification"], row.kind),
        message=row.message,
        policy_version=row.policy_version,
        created_at=row.created_at,
        expires_at=row.expires_at,
        acknowledged_at=row.acknowledged_at,
    )


async def create(
    tx: AttemptsTransaction, attempt_id: UUID, body: LiveRequestBody, request_id: UUID
) -> LiveRequest:
    attempt, exam = await authorize(tx, attempt_id, staff=True)
    payload_hash = hashlib.sha256(body.model_dump_json().encode()).hexdigest()
    existing = await tx.db.scalar(
        select(LiveRequestRow).where(
            LiveRequestRow.institution_id == tx.tenant,
            LiveRequestRow.attempt_id == attempt_id,
            LiveRequestRow.actor_id == tx.access.principal.id,
            LiveRequestRow.command_id == body.command_id,
        )
    )
    if existing is not None:
        if not hmac.compare_digest(existing.payload_hash, payload_hash):
            raise ApiError("IDEMPOTENCY_CONFLICT", "Command was used with different input", 409)
        await tx.audit(attempt, "live_request_read", request_id, staff=True)
        return dto(existing)
    total = await tx.db.scalar(
        select(func.count())
        .select_from(LiveRequestRow)
        .where(
            LiveRequestRow.institution_id == tx.tenant,
            LiveRequestRow.attempt_id == attempt_id,
        )
    )
    if (total or 0) >= 100:
        raise ApiError("RESOURCE_LIMIT", "Live request quota reached", 409)
    row = LiveRequestRow(
        institution_id=tx.tenant,
        attempt_id=attempt_id,
        actor_id=tx.access.principal.id,
        command_id=body.command_id,
        payload_hash=payload_hash,
        kind=body.kind,
        message=body.message,
        policy_version=exam.policy_version,
        created_at=now(),
        expires_at=exam.end_at,
    )
    tx.db.add(row)
    await tx.db.flush()
    await tx.audit(attempt, "live_request_created", request_id, staff=True)
    return dto(row)


async def list_requests(
    tx: AttemptsTransaction, attempt_id: UUID, offset: int, limit: int, request_id: UUID
) -> list[LiveRequest]:
    attempt, _, staff = await tx.row(attempt_id)
    _, exam = await authorize(tx, attempt_id, staff=staff)
    await tx.audit(attempt, "live_request_read", request_id, staff=staff)
    rows = await tx.db.scalars(
        select(LiveRequestRow)
        .where(
            LiveRequestRow.institution_id == tx.tenant,
            LiveRequestRow.attempt_id == attempt_id,
            LiveRequestRow.policy_version == exam.policy_version,
            LiveRequestRow.expires_at > now(),
        )
        .order_by(LiveRequestRow.created_at.desc(), LiveRequestRow.id)
        .offset(offset)
        .limit(limit)
    )
    return [dto(row) for row in rows]


async def acknowledge(
    tx: AttemptsTransaction, attempt_id: UUID, notice_id: UUID, request_id: UUID
) -> LiveRequest:
    attempt, exam = await authorize(tx, attempt_id, staff=False)
    row = await tx.db.scalar(
        select(LiveRequestRow).where(
            LiveRequestRow.institution_id == tx.tenant,
            LiveRequestRow.attempt_id == attempt_id,
            LiveRequestRow.id == notice_id,
            LiveRequestRow.policy_version == exam.policy_version,
            LiveRequestRow.expires_at > now(),
        )
    )
    if row is None:
        raise ApiError("RESOURCE_NOT_FOUND", "Live request is not available", 404)
    if row.acknowledged_at is None:
        row.acknowledged_at = now()
        await tx.db.flush()
    await tx.audit(attempt, "live_request_acknowledged", request_id, staff=False)
    return dto(row)
