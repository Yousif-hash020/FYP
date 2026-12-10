"""Owning-domain audit port for evidence; no audit persistence exported."""

from uuid import UUID

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.models import AuditRow
from neuroproctor.modules.authorization.policy import Action, Resource, permits
from neuroproctor.modules.authorization.repository import AuthorizationTransaction


async def record_evidence_audit(
    access: AuthorizationTransaction,
    action: str,
    recording_id: UUID,
    attempt_id: UUID,
    exam_id: UUID,
    request_id: UUID,
) -> None:
    operations = {
        "evidence.create": {Action.MEDIA_VIEW},
        "evidence.worker": {Action.MEDIA_VIEW},
        "evidence.metadata": {Action.EXAM_READ, Action.INCIDENT_REVIEW},
        "evidence.stop": {Action.MEDIA_VIEW, Action.EXAM_MANAGE},
        "evidence.read": {Action.INCIDENT_REVIEW},
        "evidence.replay": {Action.INCIDENT_REVIEW},
        "evidence.hold": {Action.EXAM_MANAGE},
        "evidence.delete": {Action.EXAM_MANAGE},
    }
    if action not in operations:
        raise ValueError("Unsupported evidence audit action")
    resource = Resource(
        institution_id=access.principal.institution_id,
        id=recording_id,
        attempt_id=attempt_id,
        exam_id=exam_id,
    )
    if not any(
        permits(access.principal, access.assignments, permission, resource)
        for permission in operations[action]
    ):
        raise ApiError("AUTHORIZATION_DENIED", "Evidence access is not permitted", 403)
    access.session.add(
        AuditRow(
            institution_id=access.principal.institution_id,
            actor_id=access.principal.id,
            action=action,
            object_id=recording_id,
            request_id=request_id,
        )
    )
    await access.session.flush()
