"""Resource-authorized verification metadata audit in the caller's transaction."""

from uuid import UUID

from neuroproctor.modules.authorization.models import AuditRow
from neuroproctor.modules.authorization.policy import Action, Resource, require
from neuroproctor.modules.authorization.repository import AuthorizationTransaction


async def record_verification_audit(
    tx: AuthorizationTransaction,
    action: str,
    attempt_id: UUID,
    exam_id: UUID,
    student_id: UUID,
    request_id: UUID,
) -> None:
    if action not in {"verification.read", "verification.choice", "verification.check"}:
        raise ValueError("Unsupported verification audit action")
    require(
        tx.principal,
        tx.assignments,
        Action.ATTEMPT_PARTICIPATE,
        Resource(
            institution_id=tx.principal.institution_id,
            id=attempt_id,
            attempt_id=attempt_id,
            exam_id=exam_id,
            owner_id=student_id,
        ),
    )
    tx.session.add(
        AuditRow(
            institution_id=tx.principal.institution_id,
            actor_id=tx.principal.id,
            action=action,
            object_id=attempt_id,
            request_id=request_id,
        )
    )
    await tx.session.flush()
