"""Unit tests for SIS/LMS sync conflict reconciliation and error recovery."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from neuroproctor.modules.authorization.models import Role
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.integrations.contracts import (
    ConflictResolutionStrategy,
    ExternalPersonRecord,
    ExternalRosterRecord,
    ExternalScheduleRecord,
    IntegrationConfigView,
    SyncEntityType,
    SyncStatus,
    TriggerSyncRequest,
)
from neuroproctor.modules.integrations.models import IntegrationConfigRow
from neuroproctor.modules.integrations.ports import SyncedPersonResult, SyncedRosterResult
from neuroproctor.modules.integrations.repository import IntegrationRepository

INSTITUTION_ID = uuid4()
ADMIN_ID = uuid4()
CONFIG_ID = uuid4()


def user_session() -> UserSession:
    return UserSession(
        session_id="test_session",
        csrf_token="test_csrf",  # noqa: S106 -- synthetic test value, never a credential
        issuer="https://auth.univ.edu",
        subject=str(ADMIN_ID),
        display_name="Admin",
        email="admin@univ.edu",
        authenticated_at=1700000000,
        expires_at=2000000000,
    )


class ConflictProviderMock:
    async def fetch_rosters(self, config: IntegrationConfigView) -> list[ExternalRosterRecord]:
        # Return 1 clean member and 1 member with conflicting identifier
        members = [
            ExternalPersonRecord(
                external_id="ext-clean",
                display_name="Clean Student",
                email="clean@univ.edu",
                reference="REF_CLEAN",
                role="student",
            ),
            ExternalPersonRecord(
                external_id="ext-conflict",
                display_name="Conflicting Student",
                email="conflict@univ.edu",
                reference="CONFLICT_REF_COLLISION",
                role="student",
            ),
        ]
        return [
            ExternalRosterRecord(
                external_course_id="crs-test",
                course_code="TEST101",
                course_name="Test Course",
                members=members,
            )
        ]

    async def fetch_schedules(self, config: IntegrationConfigView) -> list[ExternalScheduleRecord]:
        now = datetime.now(UTC)
        # Return 1 schedule with invalid time window (end <= start)
        return [
            ExternalScheduleRecord(
                external_exam_id="sched-bad-time",
                title="Bad Window Exam",
                course_code="TEST101",
                start_at=now + timedelta(hours=2),
                end_at=now,  # Invalid: end earlier than start
            )
        ]

    def validate_webhook(
        self,
        config: IntegrationConfigView,
        raw_body: bytes,
        signature_header: str,
        timestamp_header: str,
    ) -> bool:
        return True


@pytest.mark.anyio
async def test_conflict_reconciliation_skip_strategy() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = ADMIN_ID
    tx.principal.role = Role.UNIVERSITY_ADMIN
    tx.assignments = []
    tx.session.add = MagicMock()
    tx.session.flush = AsyncMock()
    access.transaction.return_value.__aenter__.return_value = tx

    directory_access = AsyncMock()
    directory_access.upsert_person.return_value = SyncedPersonResult(uuid4(), True, "REF_CLEAN")
    directory_access.upsert_roster.return_value = SyncedRosterResult(uuid4(), "Test Course", 1)
    exam_access = AsyncMock()

    now = datetime.now(UTC)
    config_row = IntegrationConfigRow(
        id=CONFIG_ID,
        institution_id=INSTITUTION_ID,
        provider_type="SANDBOX",
        name="Conflict Sandbox",
        base_url="https://sandbox.univ.edu",
        client_id="client",
        client_secret_hash="b" * 64,
        is_active=True,
        grade_passback_enabled=False,
        sync_schedule_cron=None,
        created_at=now,
        updated_at=now,
    )
    tx.session.scalar.side_effect = [None, config_row]

    repo = IntegrationRepository(access, directory_access, exam_access, ConflictProviderMock())

    req = TriggerSyncRequest(
        idempotency_key=uuid4(),
        conflict_strategy=ConflictResolutionStrategy.SKIP,
        entity_types=[SyncEntityType.ROSTERS, SyncEntityType.STUDENTS, SyncEntityType.EXAMS],
    )

    view = await repo.trigger_sync(user_session(), CONFIG_ID, req)

    # Conflicts were caught, skipped, and recorded
    assert len(view.conflicts) == 2
    assert view.conflicts[0].conflict_type == "IDENTIFIER_COLLISION"
    assert view.conflicts[1].conflict_type == "INVALID_TIME_WINDOW"
    assert view.status == SyncStatus.PARTIAL_SUCCESS
    assert view.records_succeeded > 0


@pytest.mark.anyio
async def test_conflict_reconciliation_reject_strategy() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = ADMIN_ID
    tx.principal.role = Role.UNIVERSITY_ADMIN
    tx.assignments = []
    tx.session.add = MagicMock()
    tx.session.flush = AsyncMock()
    access.transaction.return_value.__aenter__.return_value = tx

    directory_access = AsyncMock()
    exam_access = AsyncMock()

    now = datetime.now(UTC)
    config_row = IntegrationConfigRow(
        id=CONFIG_ID,
        institution_id=INSTITUTION_ID,
        provider_type="SANDBOX",
        name="Conflict Sandbox",
        base_url="https://sandbox.univ.edu",
        client_id="client",
        client_secret_hash="b" * 64,
        is_active=True,
        grade_passback_enabled=False,
        sync_schedule_cron=None,
        created_at=now,
        updated_at=now,
    )
    tx.session.scalar.side_effect = [None, config_row]

    repo = IntegrationRepository(access, directory_access, exam_access, ConflictProviderMock())

    req = TriggerSyncRequest(
        idempotency_key=uuid4(),
        conflict_strategy=ConflictResolutionStrategy.REJECT,
        entity_types=[SyncEntityType.ROSTERS, SyncEntityType.STUDENTS, SyncEntityType.EXAMS],
    )

    view = await repo.trigger_sync(user_session(), CONFIG_ID, req)

    assert len(view.conflicts) == 2
    assert view.records_failed >= 2
