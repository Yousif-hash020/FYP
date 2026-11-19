"""Actual PostgreSQL evidence metadata/authority gate; no recording claim here."""

import asyncio
import secrets
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import SecretBytes, SecretStr
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker

from integration_tests.test_attempts_database import act, active, join
from integration_tests.test_authorization_database import Stack, stack
from integration_tests.test_directory_database import seed_profiles
from integration_tests.test_exams_database import exam_body, member, revision
from integration_tests.test_exams_database import request as exam_request
from neuroproctor.common.config import Settings
from neuroproctor.common.errors import ApiError
from neuroproctor.modules.attempts.evidence_access import SQLAttemptEvidenceAccess
from neuroproctor.modules.authorization.models import AssignmentRow
from neuroproctor.modules.authorization.repository import AuthorizationRepository
from neuroproctor.modules.directory.eligibility import SQLDirectoryEligibility
from neuroproctor.modules.evidence.dispatch import EvidenceDispatcher
from neuroproctor.modules.evidence.models import (
    RecordingCommand,
    RecordingCreate,
    RecordingHold,
    RecordingRow,
)
from neuroproctor.modules.evidence.repository import RecordingRepository
from neuroproctor.modules.evidence.sealing import EvidenceSealer
from neuroproctor.modules.exams.attempt_access import SQLAttemptExamAccess
from neuroproctor.modules.exams.models import ExamRow


def repository(s: Stack) -> RecordingRepository:
    return RecordingRepository(
        cast(AuthorizationRepository, s.app.state.authorization_repository),
        SQLAttemptEvidenceAccess(SQLAttemptExamAccess(), SQLDirectoryEligibility()),
        EvidenceSealer(SecretBytes(secrets.token_bytes(32))),
    )


async def recordable(s: Stack) -> tuple[dict[str, object], dict[str, object], UUID]:
    await seed_profiles(s)
    body = exam_body()
    body["policy"] = {
        "coverage_notice": "Synthetic source test",
        "camera_required": True,
        "screen_required": True,
        "recording_allowed": True,
        "recording_notice": "Synthetic recording only; retained for 1 day, subject to legal hold.",
        "recording_retention_days": 1,
    }
    created = await exam_request(s, "exam_admin", "POST", "", body)
    assert created.status_code == 201, created.text
    exam = dict(created.json())
    exam = await member(s, exam, "student")
    exam = await member(s, exam, "invigilator", invigilator=True)
    published = await exam_request(
        s, "exam_admin", "POST", f"/{exam['id']}/publish", revision(exam)
    )
    assert published.status_code == 200, published.text
    async with async_sessionmaker(s.admin)() as db, db.begin():
        row = await db.get(ExamRow, UUID(str(exam["id"])))
        assert row is not None
        row.start_at, row.end_at = (
            datetime.now(UTC) - timedelta(minutes=1),
            datetime.now(UTC) + timedelta(hours=1),
        )
    attempt, device = await join(s, exam), uuid4()
    for action, extras in (
        ("check_in", {"path": "standard"}),
        ("acknowledge", {"policy_version": 1}),
        ("ready", {}),
        ("start", {}),
    ):
        attempt = await act(s, attempt, device, action, **extras)
    async with async_sessionmaker(s.admin)() as db, db.begin():
        db.add(
            AssignmentRow(
                institution_id=s.tenant,
                principal_id=s.ids["reviewer"],
                role="reviewer",
                scope_type="attempt",
                scope_id=UUID(str(attempt["id"])),
            )
        )
    return exam, attempt, device


async def request(
    s: Stack,
    label: str | None,
    method: str,
    path: str,
    body: dict[str, object] | None = None,
    *,
    csrf: bool = True,
) -> httpx.Response:
    headers = {}
    if label:
        current = s.sessions[label]
        headers = {"Cookie": f"np_session={current.session_id}", "Origin": "http://localhost:5173"}
        if csrf:
            headers["X-CSRF-Token"] = current.csrf_token
    return await s.client.request(method, "/api/v1/evidence" + path, headers=headers, json=body)


def test_recording_policy_disabled_fails_closed() -> None:
    async def scenario() -> None:
        async with stack() as s:
            _, attempt, _ = await active(s)
            repo = repository(s)
            with pytest.raises(ApiError) as error:
                await repo.create(
                    s.sessions["invigilator"],
                    UUID(str(attempt["id"])),
                    RecordingCreate(command_id=uuid4(), policy_version=1, source="camera"),
                    uuid4(),
                )
            assert error.value.code == "RECORDING_DISABLED_BY_POLICY"

    asyncio.run(scenario())


def test_recording_role_csrf_idempotency_failure_hold_retention_and_rls() -> None:
    async def scenario() -> None:
        async with stack() as s:
            _, attempt, _ = await recordable(s)
            repo = repository(s)
            s.app.state.evidence_repository = repo
            dispatcher = EvidenceDispatcher(
                Settings(
                    _env_file=None,
                    environment="test",
                    evidence_worker_url="http://127.0.0.1:1",
                    evidence_worker_secret=SecretStr(secrets.token_urlsafe(32)),
                ),
                repo.sealer,
                repo.access,
            )
            s.app.state.evidence_dispatcher = dispatcher
            try:
                payload = {"command_id": str(uuid4()), "policy_version": 1, "source": "camera"}
                path = f"/attempts/{attempt['id']}/recordings"
                for label in (
                    None,
                    "student",
                    "other_student",
                    "exam_admin",
                    "foreign_admin",
                    "reviewer",
                ):
                    denied = await request(s, label, "POST", path, payload)
                    assert denied.status_code in {401, 403, 404}, denied.text
                assert (
                    await request(s, "invigilator", "POST", path, payload, csrf=False)
                ).status_code == 403
                body = RecordingCreate.model_validate(payload)
                row = await repo.create(
                    s.sessions["invigilator"], UUID(str(attempt["id"])), body, uuid4()
                )
                repeated = await repo.create(
                    s.sessions["invigilator"], row.attempt_id, body, uuid4()
                )
                assert row.id == repeated.id and row.state == "REQUESTED" and row.segment_count == 0
                with pytest.raises(ApiError) as error:
                    await repo.create(
                        s.sessions["invigilator"],
                        row.attempt_id,
                        body.model_copy(update={"source": "screen_share"}),
                        uuid4(),
                    )
                assert error.value.code == "IDEMPOTENCY_CONFLICT"
                tenant, claimed = await repo.worker(s.sessions["invigilator"], row.id, claim=True)
                assert tenant == s.tenant and claimed.state == "RECORDING"
                failed = await repo.finish(s.sessions["invigilator"], row.id, failed=True)
                assert failed.state == "FAILED" and failed.segment_count == 0
                # Seed an abandoned REQUESTED job in the disposable DB, with an
                # already elapsed original deadline. A new command must recover
                # without requiring a prior detail read to clear the source slot.
                expired_id = uuid4()
                async with async_sessionmaker(s.admin)() as db, db.begin():
                    db.add(
                        RecordingRow(
                            id=expired_id,
                            institution_id=s.tenant,
                            attempt_id=row.attempt_id,
                            exam_id=row.exam_id,
                            student_id=s.ids["student"],
                            actor_id=s.ids["invigilator"],
                            command_id=uuid4(),
                            payload_hash="0" * 64,
                            owner_session=b"",
                            source="camera",
                            policy_version=1,
                            state="REQUESTED",
                            revision=1,
                            duration_seconds=2,
                            legal_hold=False,
                            created_at=datetime.now(UTC) - timedelta(seconds=60),
                            deadline=datetime.now(UTC) - timedelta(seconds=20),
                            retention_until=datetime.now(UTC) + timedelta(days=1),
                        )
                    )
                retry = await repo.create(
                    s.sessions["invigilator"],
                    row.attempt_id,
                    body.model_copy(update={"command_id": uuid4()}),
                    uuid4(),
                )
                assert retry.state == "REQUESTED" and retry.id != row.id
                abandoned = await repo.read(s.sessions["invigilator"], expired_id, uuid4())
                assert (
                    abandoned.state == "FAILED"
                    and abandoned.error_code == "WORKER_DEADLINE_EXPIRED"
                )
                await repo.command(
                    s.sessions["invigilator"],
                    retry.id,
                    "stop",
                    RecordingCommand(command_id=uuid4(), expected_revision=retry.revision),
                    uuid4(),
                )
                with pytest.raises(ApiError):
                    await repo.replay(s.sessions["exam_admin"], row.id, uuid4(), uuid4())
                held = await repo.command(
                    s.sessions["exam_admin"],
                    row.id,
                    "hold",
                    RecordingHold(command_id=uuid4(), expected_revision=failed.revision, held=True),
                    uuid4(),
                )
                with pytest.raises(ApiError) as error:
                    await repo.command(
                        s.sessions["exam_admin"],
                        row.id,
                        "delete",
                        RecordingCommand(command_id=uuid4(), expected_revision=held.revision),
                        uuid4(),
                    )
                assert error.value.code == "EVIDENCE_RETAINED"
                with pytest.raises(ApiError):
                    await repo.command(
                        s.sessions["invigilator"],
                        row.id,
                        "hold",
                        RecordingHold(
                            command_id=uuid4(), expected_revision=held.revision, held=False
                        ),
                        uuid4(),
                    )
                async with s.runtime.begin() as connection:
                    await connection.execute(
                        text("SELECT set_config('np.institution_id', :tenant, true)"),
                        {"tenant": str(s.foreign_tenant)},
                    )
                    assert (
                        await connection.scalar(text("SELECT count(*) FROM evidence_recordings"))
                        == 0
                    )
                    security = (
                        await connection.execute(
                            text(
                                "SELECT relrowsecurity, relforcerowsecurity "
                                "FROM pg_class WHERE relname='evidence_recordings'"
                            )
                        )
                    ).one()
                    assert security == (True, True)
                async with async_sessionmaker(s.admin)() as db, db.begin():
                    assignment = await db.scalar(
                        select(AssignmentRow).where(
                            AssignmentRow.principal_id == s.ids["invigilator"],
                            AssignmentRow.scope_type == "exam",
                            AssignmentRow.revoked.is_(False),
                        )
                    )
                    assert assignment is not None
                    assignment.revoked = True
                assert (
                    await request(s, "invigilator", "GET", f"/recordings/{row.id}")
                ).status_code == 403
            finally:
                await dispatcher.close()

    asyncio.run(scenario())
