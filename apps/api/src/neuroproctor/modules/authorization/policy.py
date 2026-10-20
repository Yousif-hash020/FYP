from __future__ import annotations

from enum import StrEnum
from uuid import UUID

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.models import (
    Assignment,
    Principal,
    PrincipalStatus,
    Role,
    ScopeType,
    StrictModel,
)


class Action(StrEnum):
    PRINCIPAL_READ = "principal.read"
    ROLE_MANAGE = "role.manage"
    STATUS_MANAGE = "status.manage"
    AUDIT_READ = "audit.read"
    DIRECTORY_MANAGE = "directory.manage"
    EXAM_MANAGE = "exam.manage"
    EXAM_READ = "exam.read"
    ATTEMPT_PARTICIPATE = "attempt.participate"
    MEDIA_VIEW = "media.view"
    INCIDENT_REVIEW = "incident.review"
    MODEL_MANAGE = "model.manage"
    ENROLLMENT_MANAGE = "enrollment.manage"
    ENROLLMENT_SELF = "enrollment.self"


class Resource(StrictModel):
    institution_id: UUID
    id: UUID
    owner_id: UUID | None = None
    exam_id: UUID | None = None
    attempt_id: UUID | None = None
    state: str = "active"


ADMIN_ACTIONS = {
    Action.ROLE_MANAGE,
    Action.STATUS_MANAGE,
    Action.AUDIT_READ,
    Action.DIRECTORY_MANAGE,
    Action.MODEL_MANAGE,
    Action.ENROLLMENT_MANAGE,
}


def permits(
    principal: Principal,
    assignments: list[Assignment],
    action: Action,
    resource: Resource,
) -> bool:
    if (
        principal.status != PrincipalStatus.ACTIVE
        or principal.institution_id != resource.institution_id
    ):
        return False
    current = [
        a
        for a in assignments
        if a.principal_id == principal.id and a.institution_id == principal.institution_id
    ]
    admin = any(
        a.role == Role.UNIVERSITY_ADMIN
        and a.scope_type == ScopeType.INSTITUTION
        and a.scope_id == principal.institution_id
        for a in current
    )
    if action in ADMIN_ACTIONS:
        return admin
    if action == Action.PRINCIPAL_READ:
        return admin or resource.owner_id == principal.id
    if action == Action.ENROLLMENT_SELF:
        return resource.owner_id == principal.id and any(
            a.role == Role.STUDENT
            and a.scope_type == ScopeType.INSTITUTION
            and a.scope_id == principal.institution_id
            for a in current
        )
    if resource.state not in {"active", "ready", "published", "pending_review"}:
        return False

    def scoped(assignment: Assignment, *, exact: bool = False) -> bool:
        if assignment.scope_type == ScopeType.ATTEMPT:
            return resource.attempt_id is not None and assignment.scope_id == resource.attempt_id
        if assignment.scope_type == ScopeType.EXAM:
            return resource.exam_id is not None and assignment.scope_id == resource.exam_id
        return not exact and assignment.scope_id == resource.institution_id

    if action == Action.EXAM_MANAGE:
        return admin or any(a.role == Role.EXAM_ADMIN and scoped(a) for a in current)
    if action == Action.EXAM_READ:
        return permits(principal, assignments, Action.EXAM_MANAGE, resource) or any(
            a.role == Role.INVIGILATOR and scoped(a, exact=True) for a in current
        )
    if action == Action.ATTEMPT_PARTICIPATE:
        return resource.owner_id == principal.id and any(
            a.role == Role.STUDENT and scoped(a) for a in current
        )
    if action == Action.MEDIA_VIEW:
        return any(a.role == Role.INVIGILATOR and scoped(a, exact=True) for a in current)
    if action == Action.INCIDENT_REVIEW:
        return any(a.role == Role.REVIEWER and scoped(a, exact=True) for a in current)
    return False


def require(
    principal: Principal,
    assignments: list[Assignment],
    action: Action,
    resource: Resource,
) -> None:
    if not permits(principal, assignments, action, resource):
        raise ApiError("AUTHORIZATION_DENIED", "Access is not permitted", 403)
