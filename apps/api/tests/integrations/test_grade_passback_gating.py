"""Unit tests for grade passback safety invariants and institutional policy gating."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.models import Role
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.integrations.models import IntegrationConfigRow
from neuroproctor.modules.integrations.repository import IntegrationRepository
from neuroproctor.modules.integrations.sandbox_provider import SandboxSISProvider

INSTITUTION_ID = uuid4()
EXAM_ID = uuid4()
STUDENT_ID = uuid4()
ADMIN_ID = uuid4()


def user_session(role: Role = Role.UNIVERSITY_ADMIN) -> UserSession:
    return UserSession(
        session_id="test_session",
        csrf_token="test_csrf",  # noqa: S106 -- synthetic test value, never a credential
        issuer="https://auth.univ.edu",
        subject=str(ADMIN_ID if role != Role.STUDENT else STUDENT_ID),
        display_name="User",
        email="user@univ.edu",
        authenticated_at=1700000000,
        expires_at=2000000000,
    )


def build_repo(
    role: Role = Role.UNIVERSITY_ADMIN,
) -> tuple[IntegrationRepository, AsyncMock, AsyncMock, AsyncMock]:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = ADMIN_ID if role != Role.STUDENT else STUDENT_ID
    tx.principal.role = role
    tx.assignments = []
    access.transaction.return_value.__aenter__.return_value = tx

    directory_access = AsyncMock()
    exam_access = AsyncMock()

    repo = IntegrationRepository(access, directory_access, exam_access, SandboxSISProvider())
    return repo, tx, directory_access, exam_access


@pytest.mark.anyio
async def test_grade_passback_preview_forbidden_for_students() -> None:
    repo, _, _, _ = build_repo(role=Role.STUDENT)
    with pytest.raises(ApiError) as exc:
        await repo.preview_grade_passback(user_session(role=Role.STUDENT), EXAM_ID)
    assert exc.value.status_code == 403


@pytest.mark.anyio
async def test_grade_passback_preview_disabled_by_default() -> None:
    repo, tx, directory_access, exam_access = build_repo(role=Role.UNIVERSITY_ADMIN)
    now = datetime.now(UTC)
    stud1 = uuid4()
    stud2 = uuid4()

    exam_access.get_enrolled_principal_ids.return_value = [stud1, stud2]
    directory_access.get_people_by_ids.return_value = {
        stud1: ("Student Alpha", "STU001"),
        stud2: ("Student Beta", "STU002"),
    }

    # Active config with grade_passback_enabled=False
    config_row = IntegrationConfigRow(
        id=uuid4(),
        institution_id=INSTITUTION_ID,
        provider_type="SANDBOX",
        name="LMS",
        base_url="https://lms.univ.edu",
        client_id="client",
        client_secret_hash="c" * 64,
        is_active=True,
        grade_passback_enabled=False,
        created_at=now,
        updated_at=now,
    )
    tx.session.scalars.return_value = [config_row]

    resp = await repo.preview_grade_passback(user_session(role=Role.UNIVERSITY_ADMIN), EXAM_ID)

    assert resp.exam_id == EXAM_ID
    assert resp.total_candidates == 2
    assert resp.passback_allowed_by_policy is False
    assert "strictly DISABLED" in resp.policy_notice
    assert resp.candidates[0].student_name == "Student Alpha"
    assert resp.candidates[1].student_name == "Student Beta"


@pytest.mark.anyio
async def test_grade_passback_preview_enabled_when_policy_permits() -> None:
    repo, tx, directory_access, exam_access = build_repo(role=Role.UNIVERSITY_ADMIN)
    now = datetime.now(UTC)
    stud1 = uuid4()

    exam_access.get_enrolled_principal_ids.return_value = [stud1]
    directory_access.get_people_by_ids.return_value = {
        stud1: ("Student Alpha", "STU001"),
    }

    # Active config with grade_passback_enabled=True
    config_row = IntegrationConfigRow(
        id=uuid4(),
        institution_id=INSTITUTION_ID,
        provider_type="SANDBOX",
        name="LMS",
        base_url="https://lms.univ.edu",
        client_id="client",
        client_secret_hash="c" * 64,
        is_active=True,
        grade_passback_enabled=True,
        created_at=now,
        updated_at=now,
    )
    tx.session.scalars.return_value = [config_row]

    resp = await repo.preview_grade_passback(user_session(role=Role.UNIVERSITY_ADMIN), EXAM_ID)

    assert resp.total_candidates == 1
    assert resp.passback_allowed_by_policy is True
    assert "permitted for verified candidates" in resp.policy_notice
