"""Actual SFU -> recorder -> encrypted S3 -> reviewed browser replay, synthetic only."""

import asyncio
import hashlib
import json
import logging
import os
import secrets
import shutil
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast
from uuid import UUID, uuid4

import httpx
import pytest
import uvicorn
from pydantic import SecretStr
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker

from integration_tests.evidence_fixture import private_storage
from integration_tests.test_attempts_database import command
from integration_tests.test_attempts_database import request as attempt_request
from integration_tests.test_evidence_database import recordable, repository
from integration_tests.test_evidence_database import request as evidence_request
from integration_tests.test_media_database import media_stack
from neuroproctor.common.config import Settings
from neuroproctor.modules.attempts.media_access import SQLAttemptMediaAccess
from neuroproctor.modules.authorization.models import AssignmentRow, AuditRow
from neuroproctor.modules.directory.eligibility import SQLDirectoryEligibility
from neuroproctor.modules.evidence.dispatch import EvidenceDispatcher
from neuroproctor.modules.evidence.worker import create_worker_app
from neuroproctor.modules.exams.attempt_access import SQLAttemptExamAccess
from neuroproctor.modules.identity.service import IdentityService
from neuroproctor.modules.media.control import LiveKitControl
from neuroproctor.modules.media.guard import MediaLeaseStore
from neuroproctor.modules.media.recording_access import SQLRecordingRoomAccess
from neuroproctor.modules.media.tokens import LiveKitSigner


def test_actual_synthetic_recording_encrypted_storage_review_replay_and_denials(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="neuroproctor.evidence")

    async def scenario() -> None:
        async with media_stack(timeout_seconds=360) as s, private_storage() as (writer, reader):
            exam, attempt, device = await recordable(s)
            repo = repository(s)
            secret = SecretStr(secrets.token_urlsafe(32))
            root = Path(__file__).resolve().parents[3]
            signer = LiveKitSigner(
                os.environ["NP_TEST_LIVEKIT_KEY"], SecretStr(os.environ["NP_TEST_LIVEKIT_SECRET"])
            )
            control = cast(LiveKitControl, s.app.state.media_control)
            leases = cast(MediaLeaseStore, s.app.state.media_gateway.leases)
            worker = create_worker_app(
                repo,
                cast(IdentityService, s.app.state.identity_service),
                SQLRecordingRoomAccess(
                    SQLAttemptMediaAccess(SQLAttemptExamAccess(), SQLDirectoryEligibility()), signer
                ),
                control,
                leases,
                writer,
                reader,
                secret,
                root / "apps/web/dist-recording",
                root / "apps/web/build/recording-runner.mjs",
                "http://127.0.0.1:8011",
                "http://127.0.0.1:7880",
            )
            dispatcher = EvidenceDispatcher(
                Settings(
                    _env_file=None,
                    environment="test",
                    evidence_worker_url="http://127.0.0.1:8011",
                    evidence_worker_secret=secret,
                ),
                repo.sealer,
                repo.access,
            )
            s.app.state.evidence_repository, s.app.state.evidence_dispatcher = repo, dispatcher
            servers = [
                uvicorn.Server(
                    uvicorn.Config(
                        app,
                        host="127.0.0.1",
                        port=port,
                        access_log=False,
                        log_level="warning",
                        ws_max_size=65536,
                        ws_max_queue=4,
                    )
                )
                for app, port in ((s.app, 8010), (worker, 8011))
            ]
            serving = [asyncio.create_task(server.serve()) for server in servers]

            async def heartbeat() -> None:
                while True:
                    await asyncio.sleep(5)
                    tick = await attempt_request(
                        s,
                        "student",
                        "POST",
                        f"/{attempt['id']}/student-actions/heartbeat",
                        command(attempt, device),
                    )
                    assert tick.status_code == 200, tick.text
                    attempt.clear()
                    attempt.update(tick.json())

            beating = asyncio.create_task(heartbeat())
            try:
                for _ in range(1200):
                    if all(server.started for server in servers):
                        break
                    for task in serving:
                        if task.done():
                            task.result()
                            raise RuntimeError("Owned recording test server exited")
                    await asyncio.sleep(0.05)
                assert all(server.started for server in servers)
                npm = shutil.which("npm")
                assert npm is not None
                completed = await asyncio.to_thread(
                    subprocess.run,
                    [
                        npm,
                        "exec",
                        "--",
                        "playwright",
                        "test",
                        "--config",
                        "playwright.evidence.config.ts",
                    ],
                    cwd=root / "apps/web",
                    timeout=240,
                    env={
                        **os.environ,
                        "NP_EVIDENCE_STUDENT": json.dumps(
                            {
                                "attemptId": attempt["id"],
                                "deviceId": str(device),
                                "generation": attempt["lease_generation"],
                                "session": s.sessions["student"].session_id,
                            }
                        ),
                        "NP_EVIDENCE_STAFF_SESSION": s.sessions["invigilator"].session_id,
                        "NP_EVIDENCE_REVIEWER_SESSION": s.sessions["reviewer"].session_id,
                        "NP_EVIDENCE_ADMIN_SESSION": s.sessions["exam_admin"].session_id,
                    },
                )
                assert completed.returncode == 0, "Actual private recording and replay gate failed"
                if beating.done():
                    beating.result()
                assert not worker.state.jobs, "Recorder job failed to release its owned browser"
                result = json.loads(
                    (root / "artifacts/test-results/evidence-actual-round-trip.json").read_text()
                )
                recording_id = UUID(result["recording_id"])
                reviewer = s.sessions["reviewer"]
                segments = await repo.segments(reviewer, recording_id, uuid4())
                grant = await repo.replay(reviewer, recording_id, segments[0].id, uuid4())
                manifest, _ = await repo.replay_asset(reviewer, grant.id)
                encrypted = await reader.get(manifest.object_key)
                assert not encrypted.startswith(b"\x1a\x45\xdf\xa3")
                async with httpx.AsyncClient(
                    base_url="http://127.0.0.1:8011", trust_env=False, timeout=10
                ) as client:
                    headers = {"Cookie": f"np_session={reviewer.session_id}"}
                    assert (await client.get(grant.path)).status_code == 401
                    allowed = await client.get(grant.path, headers=headers)
                    assert allowed.status_code == 200
                    assert hashlib.sha256(allowed.content).hexdigest() == segments[0].sha256
                    # Alter one ciphertext byte in this test's exact private object.
                    # Production callers have no object-store credentials or keys.
                    await writer.delete(manifest.object_key)
                    await writer.put(manifest.object_key, bytes([encrypted[0] ^ 1]) + encrypted[1:])
                    try:
                        tampered = await client.get(grant.path, headers=headers)
                        assert tampered.status_code == 409
                        assert tampered.json()["code"] == "EVIDENCE_INTEGRITY_FAILED"
                    finally:
                        await writer.delete(manifest.object_key)
                        await writer.put(manifest.object_key, encrypted)
                    alternate = reviewer.model_copy(update={"session_id": uuid4().hex})
                    await s.store.save_session(alternate, 3600)
                    assert (
                        await client.get(
                            grant.path, headers={"Cookie": f"np_session={alternate.session_id}"}
                        )
                    ).status_code == 403
                    async with async_sessionmaker(s.admin)() as db, db.begin():
                        scope = await db.scalar(
                            select(AssignmentRow).where(
                                AssignmentRow.principal_id == s.ids["reviewer"],
                                AssignmentRow.scope_type == "attempt",
                                AssignmentRow.scope_id == UUID(str(attempt["id"])),
                                AssignmentRow.revoked.is_(False),
                            )
                        )
                        assert scope is not None
                        scope_id = scope.id
                        scope.revoked = True
                    denied = await client.get(grant.path, headers=headers)
                    assert (
                        denied.status_code == 403
                        and denied.json()["code"] == "AUTHORIZATION_DENIED"
                    )
                    async with async_sessionmaker(s.admin)() as db, db.begin():
                        scope = await db.get(AssignmentRow, scope_id)
                        assert scope is not None
                        scope.revoked = False
                    # One real grant-expiry wait. The user's session remains active.
                    await asyncio.sleep(
                        max(0, (grant.expires_at - datetime.now(UTC)).total_seconds()) + 0.05
                    )
                    expired = await client.get(grant.path, headers=headers)
                    assert (
                        expired.status_code == 403
                        and expired.json()["code"] == "EVIDENCE_UNAVAILABLE"
                    )
                    fresh = await repo.replay(reviewer, recording_id, segments[0].id, uuid4())
                    # Only the disposable DB's operator sets an elapsed retention
                    # fixture; no claim is made that a full retention day elapsed.
                    async with s.admin.begin() as connection:
                        await connection.execute(
                            text("ALTER TABLE evidence_recordings DISABLE TRIGGER guard_evidence")
                        )
                        await connection.execute(
                            text("UPDATE evidence_recordings SET retention_until=:at WHERE id=:id"),
                            {"at": datetime.now(UTC) - timedelta(seconds=1), "id": recording_id},
                        )
                        await connection.execute(
                            text("ALTER TABLE evidence_recordings ENABLE TRIGGER guard_evidence")
                        )
                    assert (
                        await client.get(fresh.path, headers=headers)
                    ).status_code == 200  # hold preserves review
                    current = await repo.read(s.sessions["exam_admin"], recording_id, uuid4())
                    retained = await evidence_request(
                        s,
                        "exam_admin",
                        "POST",
                        f"/recordings/{recording_id}/delete",
                        {"command_id": str(uuid4()), "expected_revision": current.revision},
                    )
                    assert (
                        retained.status_code == 409
                        and retained.json()["code"] == "EVIDENCE_RETAINED"
                    )
                    released = await evidence_request(
                        s,
                        "exam_admin",
                        "POST",
                        f"/recordings/{recording_id}/hold",
                        {
                            "command_id": str(uuid4()),
                            "expected_revision": current.revision,
                            "held": False,
                        },
                    )
                    assert released.status_code == 200
                    deleted = await evidence_request(
                        s,
                        "exam_admin",
                        "POST",
                        f"/recordings/{recording_id}/delete",
                        {
                            "command_id": str(uuid4()),
                            "expected_revision": released.json()["revision"],
                        },
                    )
                    assert deleted.status_code == 200, deleted.text
                    assert (
                        await repo.read(s.sessions["exam_admin"], recording_id, uuid4())
                    ).state == "DELETED"
                    missing = await client.head(
                        reader.endpoint + f"/{reader.bucket}/{manifest.object_key}",
                        headers=reader.headers("HEAD", manifest.object_key, b"", datetime.now(UTC)),
                    )
                    assert missing.status_code == 404
                    assert (await client.get(fresh.path, headers=headers)).status_code == 409
                # A genuine worker run with no screen publication must fail
                # without a segment or physical display permission request.
                absent = await evidence_request(
                    s,
                    "invigilator",
                    "POST",
                    f"/attempts/{attempt['id']}/recordings",
                    {
                        "command_id": str(uuid4()),
                        "policy_version": 1,
                        "source": "screen_share",
                        "duration_seconds": 12,
                    },
                )
                assert absent.status_code == 200, absent.text
                absent_id = UUID(absent.json()["id"])
                async with asyncio.timeout(30):
                    while True:
                        failed = await repo.read(s.sessions["invigilator"], absent_id, uuid4())
                        if failed.state not in {"REQUESTED", "RECORDING"}:
                            break
                        await asyncio.sleep(0.5)
                assert failed.state == "FAILED" and failed.segment_count == 0
                async with async_sessionmaker(s.admin)() as db:
                    actions = set(
                        await db.scalars(
                            select(AuditRow.action).where(AuditRow.institution_id == s.tenant)
                        )
                    )
                    assert {
                        "evidence.create",
                        "evidence.read",
                        "evidence.replay",
                        "evidence.hold",
                        "evidence.delete",
                    } <= actions
                result.update(
                    {
                        "actual_storage_tamper_denial": "PASS",
                        "session_binding": "PASS",
                        "reviewer_revocation": "PASS",
                        "real_grant_expiry": "PASS",
                        "expired_retention_hold_and_exact_deletion": "PASS",
                        "retention_time": "DISPOSABLE_DB_OPERATOR_SEEDED_EXPIRED_TIMESTAMP",
                        "actual_missing_source_worker_failure": "PASS",
                        "audit_actions": "PASS",
                    }
                )
                (root / "artifacts/test-results/evidence-core-lifecycle.json").write_text(
                    json.dumps(result, indent=2) + "\n"
                )
            finally:
                beating.cancel()
                await asyncio.gather(beating, return_exceptions=True)
                for server in servers:
                    server.should_exit = True
                await asyncio.wait_for(asyncio.gather(*serving), timeout=15)
                await dispatcher.close()

    asyncio.run(scenario())
