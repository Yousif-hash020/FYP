"""Owning-domain enrollment audit port; no template bytes enter audit records."""

from uuid import UUID

from neuroproctor.modules.authorization.models import AuditRow
from neuroproctor.modules.authorization.policy import Action, Resource, permits, require
from neuroproctor.modules.authorization.repository import AuthorizationTransaction


async def record_enrollment_audit(
    tx: AuthorizationTransaction,
    action: str,
    object_id: UUID,
    student_id: UUID,
    request_id: UUID,
    *,
    staff: bool = False,
) -> None:
    if action not in {
        "enrollment.policy",
        "enrollment.read",
        "enrollment.choice",
        "enrollment.withdraw",
        "enrollment.assistance",
        "enrollment.assist_decision",
        "enrollment.reference_store",
        "enrollment.reference_read",
        "enrollment.reference_delete",
        "enrollment.expire",
    }:
        raise ValueError("Unsupported enrollment audit action")
    resource = Resource(
        institution_id=tx.principal.institution_id, id=student_id, owner_id=student_id
    )
    permission = Action.ENROLLMENT_MANAGE if staff else Action.ENROLLMENT_SELF
    if action == "enrollment.read" and permits(
        tx.principal, tx.assignments, Action.ENROLLMENT_MANAGE, resource
    ):
        permission = Action.ENROLLMENT_MANAGE
    require(tx.principal, tx.assignments, permission, resource)
    tx.session.add(
        AuditRow(
            institution_id=tx.principal.institution_id,
            actor_id=tx.principal.id,
            action=action,
            object_id=object_id,
            request_id=request_id,
        )
    )
    await tx.session.flush()
