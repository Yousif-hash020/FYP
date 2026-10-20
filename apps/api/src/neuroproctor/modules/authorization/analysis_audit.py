"""Owning authorization port for audited model governance."""

from uuid import UUID

from neuroproctor.modules.authorization.models import AuditRow
from neuroproctor.modules.authorization.policy import Action, Resource, require
from neuroproctor.modules.authorization.repository import AuthorizationTransaction


async def record_analysis_audit(
    access: AuthorizationTransaction, action: str, object_id: UUID, request_id: UUID
) -> None:
    if action not in {
        "analysis.register",
        "analysis.read",
        "analysis.gate",
        "analysis.report",
        "analysis.approve",
        "analysis.revoke",
        "analysis.promote",
        "analysis.rollback",
    }:
        raise ValueError("Unsupported analysis audit action")
    require(
        access.principal,
        access.assignments,
        Action.MODEL_MANAGE,
        Resource(
            institution_id=access.principal.institution_id,
            id=object_id,
        ),
    )
    access.session.add(
        AuditRow(
            institution_id=access.principal.institution_id,
            actor_id=access.principal.id,
            action=action,
            object_id=object_id,
            request_id=request_id,
        )
    )
    await access.session.flush()
