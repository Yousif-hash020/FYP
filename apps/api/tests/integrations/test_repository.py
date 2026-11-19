"""Unit tests for integration repository configuration and synchronization lifecycle."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.models import Role
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.integrations.contracts import (
    IntegrationConfigCreate,
    ProviderType,
    SyncEntityType,
    TriggerSyncRequest,
)
from neuroproctor.modules.integrations.models import IntegrationConfigRow, IntegrationSyncAuditRow
from neuroproctor.modules.integrations.ports import (
    SyncedExamResult,
    SyncedPersonResult,
    SyncedRosterResult,
)
from neuroproctor.modules.integrations.repository import IntegrationRepository
from neuroproctor.modules.integrations.sandbox_provider import SandboxSISProvider

INSTITUTION_ID = uuid4()
ADMIN_ID = uuid4()
STUDENT_ID = uuid4()
CONFIG_ID = uuid4()


def user_session(actor_id: UUID = ADMIN_ID, role: Role = Role.UNIVERSITY_ADMIN) -> UserSession:
    return UserSession(
        session_id="test_session",
        csrf_token="test_csrf",  # noqa: S106 -- synthetic test value, never a credential
        issuer="https://auth.univ.edu",
        subject=str(actor_id),
        display_name="Admin User",
        email="admin@univ.edu",
        authenticated_at=1700000000,
        expires_at=2000000000,
    )


def build_repo(
    role: Role = Role.UNIVERSITY_ADMIN,
) -> tuple[IntegrationRepository, AsyncMock, AsyncMock, AsyncMock]:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = ADMIN_ID if role == Role.UNIVERSITY_ADMIN else STUDENT_ID
    tx.principal.role = role
    tx.assignments = []
    tx.session.add = MagicMock()
    tx.session.flush = AsyncMock()
    access.transaction.return_value.__aenter__.return_value = tx

    directory_access = AsyncMock()
    directory_access.upsert_person.return_value = SyncedPersonResult(uuid4(), True, "REF1")
    directory_access.upsert_roster.return_value = SyncedRosterResult(uuid4(), "CS101", 3)

    exam_access = AsyncMock()
    exam_access.upsert_exam_schedule.return_value = SyncedExamResult(
        uuid4(), "Midterm", "CS101", True
    )
    exam_access.get_enrolled_principal_ids.return_value = []

    repo = IntegrationRepository(access, directory_access, exam_access, SandboxSISProvider())
    return repo, tx, directory_access, exam_access


@pytest.mark.anyio
async def test_create_config_forbidden_for_non_admin() -> None:
    repo, _, _, _ = build_repo(role=Role.STUDENT)
    req = IntegrationConfigCreate(
        provider_type=ProviderType.CANVAS,
        name="Canvas SIS",
        base_url="https://canvas.univ.edu",
        client_id="client-001",
        client_secret="secret-key-12345",  # noqa: S106 -- synthetic test value, never a credential
    )
    with pytest.raises(ApiError) as exc:
        await repo.create_config(user_session(role=Role.STUDENT), req)
    assert exc.value.status_code == 403


@pytest.mark.anyio
async def test_create_config_duplicate_name_rejected() -> None:
    repo, tx, _, _ = build_repo(role=Role.UNIVERSITY_ADMIN)
    req = IntegrationConfigCreate(
        provider_type=ProviderType.MOODLE,
        name="Existing Moodle",
        base_url="https://moodle.univ.edu",
        client_id="client-002",
        client_secret="secret-key-12345",  # noqa: S106 -- synthetic test value, never a credential
    )
    tx.session.scalar.return_value = MagicMock()  # Simulates existing row

    with pytest.raises(ApiError) as exc:
        await repo.create_config(user_session(role=Role.UNIVERSITY_ADMIN), req)
    assert exc.value.status_code == 409
    assert exc.value.code == "DUPLICATE_NAME"


@pytest.mark.anyio
async def test_create_config_success() -> None:
    repo, tx, _, _ = build_repo(role=Role.UNIVERSITY_ADMIN)
    req = IntegrationConfigCreate(
        provider_type=ProviderType.SANDBOX,
        name="Academic Sandbox",
        base_url="https://sandbox.univ.edu",
        client_id="client-sandbox",
        client_secret="secret-key-12345",  # noqa: S106 -- synthetic test value, never a credential
        is_active=True,
        grade_passback_enabled=False,
    )
    tx.session.scalar.return_value = None  # No duplicate

    view = await repo.create_config(user_session(role=Role.UNIVERSITY_ADMIN), req)
    assert view.name == "Academic Sandbox"
    assert view.provider_type == ProviderType.SANDBOX
    assert view.is_active is True
    tx.session.add.assert_called_once()
    tx.session.flush.assert_called_once()


@pytest.mark.anyio
async def test_trigger_sync_idempotency_returns_cached_job() -> None:
    repo, tx, _, _ = build_repo(role=Role.UNIVERSITY_ADMIN)
    idempotency_key = uuid4()
    now = datetime.now(UTC)

    # Return cached audit row on scalar
    cached_row = IntegrationSyncAuditRow(
        id=uuid4(),
        institution_id=INSTITUTION_ID,
        config_id=CONFIG_ID,
        idempotency_key=idempotency_key,
        status="COMPLETED",
        entity_types=["ROSTERS", "STUDENTS"],
        records_processed=10,
        records_succeeded=10,
        records_failed=0,
        conflicts=[],
        error_details=None,
        dry_run=False,
        initiated_by=ADMIN_ID,
        created_at=now,
        completed_at=now,
    )
    tx.session.scalar.return_value = cached_row

    req = TriggerSyncRequest(idempotency_key=idempotency_key)
    res = await repo.trigger_sync(user_session(role=Role.UNIVERSITY_ADMIN), CONFIG_ID, req)

    assert res.sync_id == cached_row.id
    assert res.records_processed == 10
    assert res.status == "COMPLETED"


@pytest.mark.anyio
async def test_trigger_sync_dry_run_vs_live() -> None:
    repo, tx, directory_access, exam_access = build_repo(role=Role.UNIVERSITY_ADMIN)
    idempotency_key = uuid4()
    now = datetime.now(UTC)

    config_row = IntegrationConfigRow(
        id=CONFIG_ID,
        institution_id=INSTITUTION_ID,
        provider_type="SANDBOX",
        name="Sandbox",
        base_url="https://sandbox.univ.edu",
        client_id="sb-client",
        client_secret_hash="a" * 64,
        is_active=True,
        grade_passback_enabled=False,
        sync_schedule_cron=None,
        created_at=now,
        updated_at=now,
    )

    # 1. Dry run: processes without persisting
    tx.session.scalar.side_effect = [
        None,
        config_row,
    ]  # 1st call for idempotency check, 2nd for config
    req_dry = TriggerSyncRequest(
        idempotency_key=idempotency_key,
        dry_run=True,
        entity_types=[SyncEntityType.ROSTERS, SyncEntityType.STUDENTS, SyncEntityType.EXAMS],
    )
    view_dry = await repo.trigger_sync(user_session(role=Role.UNIVERSITY_ADMIN), CONFIG_ID, req_dry)
    assert view_dry.dry_run is True
    assert view_dry.records_processed > 0
    directory_access.upsert_person.assert_not_called()
    exam_access.upsert_exam_schedule.assert_not_called()

    # 2. Live run: persists records
    tx.session.scalar.side_effect = [None, config_row]
    req_live = TriggerSyncRequest(
        idempotency_key=uuid4(),
        dry_run=False,
        entity_types=[SyncEntityType.ROSTERS, SyncEntityType.STUDENTS, SyncEntityType.EXAMS],
    )
    view_live = await repo.trigger_sync(
        user_session(role=Role.UNIVERSITY_ADMIN), CONFIG_ID, req_live
    )
    assert view_live.dry_run is False
    assert view_live.status == "COMPLETED"
    assert directory_access.upsert_person.called
    assert exam_access.upsert_exam_schedule.called
