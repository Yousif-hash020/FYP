from uuid import uuid4

import pytest
from pydantic import ValidationError

from neuroproctor.modules.authorization.models import (
    Assignment,
    GrantRequest,
    Principal,
    PrincipalStatus,
    Role,
    ScopeType,
)
from neuroproctor.modules.authorization.policy import Action, Resource, permits


@pytest.mark.parametrize("role", list(Role))
@pytest.mark.parametrize("action", list(Action))
def test_complete_role_action_matrix(role: Role, action: Action) -> None:
    tenant, owner, exam, attempt = uuid4(), uuid4(), uuid4(), uuid4()
    principal = Principal(id=owner, institution_id=tenant, status=PrincipalStatus.ACTIVE)
    scope = ScopeType.EXAM if role in {Role.INVIGILATOR, Role.REVIEWER} else ScopeType.INSTITUTION
    assignment = Assignment(
        id=uuid4(),
        institution_id=tenant,
        principal_id=owner,
        role=role,
        scope_type=scope,
        scope_id=exam if scope == ScopeType.EXAM else tenant,
    )
    resource = Resource(
        institution_id=tenant, id=attempt, owner_id=owner, exam_id=exam, attempt_id=attempt
    )
    expected = (
        action == Action.PRINCIPAL_READ
        or (
            role == Role.UNIVERSITY_ADMIN
            and action
            in {
                Action.ROLE_MANAGE,
                Action.STATUS_MANAGE,
                Action.AUDIT_READ,
                Action.DIRECTORY_MANAGE,
                Action.EXAM_MANAGE,
                Action.EXAM_READ,
                Action.MODEL_MANAGE,
                Action.ENROLLMENT_MANAGE,
            }
        )
        or (role, action)
        in {
            (Role.STUDENT, Action.ATTEMPT_PARTICIPATE),
            (Role.STUDENT, Action.ENROLLMENT_SELF),
            (Role.INVIGILATOR, Action.MEDIA_VIEW),
            (Role.INVIGILATOR, Action.EXAM_READ),
            (Role.REVIEWER, Action.INCIDENT_REVIEW),
            (Role.EXAM_ADMIN, Action.EXAM_MANAGE),
            (Role.EXAM_ADMIN, Action.EXAM_READ),
        }
    )
    assert permits(principal, [assignment], action, resource) is expected
    foreign = resource.model_copy(update={"institution_id": uuid4()})
    assert not permits(principal, [assignment], action, foreign)
    disabled = principal.model_copy(update={"status": PrincipalStatus.DISABLED})
    assert not permits(disabled, [assignment], action, resource)


@pytest.mark.parametrize(
    "role,action", [(Role.INVIGILATOR, Action.MEDIA_VIEW), (Role.REVIEWER, Action.INCIDENT_REVIEW)]
)
@pytest.mark.parametrize("scope", list(ScopeType))
def test_private_attempt_access_requires_exact_assignment(
    role: Role, action: Action, scope: ScopeType
) -> None:
    tenant, owner, exam, attempt = uuid4(), uuid4(), uuid4(), uuid4()
    p = Principal(id=owner, institution_id=tenant, status=PrincipalStatus.ACTIVE)
    scope_id = {ScopeType.INSTITUTION: tenant, ScopeType.EXAM: exam, ScopeType.ATTEMPT: attempt}[
        scope
    ]
    a = Assignment(
        id=uuid4(),
        institution_id=tenant,
        principal_id=owner,
        role=role,
        scope_type=scope,
        scope_id=scope_id,
    )
    r = Resource(institution_id=tenant, id=attempt, exam_id=exam, attempt_id=attempt)
    assert permits(p, [a], action, r) is (scope != ScopeType.INSTITUTION)
    assert not permits(p, [], action, r)
    assert not permits(p, [a.model_copy(update={"scope_id": uuid4()})], action, r)
    assert not permits(p, [a.model_copy(update={"principal_id": uuid4()})], action, r)
    assert not permits(p, [a], action, r.model_copy(update={"state": "disabled"}))


def test_students_cannot_participate_as_other_student_or_after_end() -> None:
    tenant, owner, attempt = uuid4(), uuid4(), uuid4()
    p = Principal(id=owner, institution_id=tenant, status=PrincipalStatus.ACTIVE)
    a = Assignment(
        id=uuid4(),
        institution_id=tenant,
        principal_id=owner,
        role=Role.STUDENT,
        scope_type=ScopeType.INSTITUTION,
        scope_id=tenant,
    )
    r = Resource(institution_id=tenant, id=attempt, owner_id=uuid4(), attempt_id=attempt)
    assert not permits(p, [a], Action.ATTEMPT_PARTICIPATE, r)
    own = r.model_copy(update={"owner_id": owner})
    assert permits(p, [a], Action.ATTEMPT_PARTICIPATE, own)
    assert not permits(
        p, [a], Action.ATTEMPT_PARTICIPATE, own.model_copy(update={"state": "ended"})
    )


def test_grant_contract_rejects_mass_assignment_and_scoped_university_admin() -> None:
    body = {
        "principal_id": uuid4(),
        "role": Role.UNIVERSITY_ADMIN,
        "scope_type": ScopeType.INSTITUTION,
        "scope_id": uuid4(),
    }
    with pytest.raises(ValidationError):
        GrantRequest.model_validate({**body, "institution_id": uuid4()})
    with pytest.raises(ValidationError):
        GrantRequest.model_validate({**body, "scope_type": ScopeType.EXAM})
