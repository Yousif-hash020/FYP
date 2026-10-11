from __future__ import annotations

import asyncio
import os
import sys
import tempfile
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast
from uuid import UUID, uuid4

import httpx
import jwt
import pytest
from livekit.protocol import models, rtc
from pydantic import SecretStr
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

from integration_tests.media_fixture import cleanup_private_fixture
from integration_tests.test_attempts_database import act, active
from integration_tests.test_attempts_database import request as attempt_request
from integration_tests.test_authorization_database import Stack, stack
from integration_tests.test_directory_database import seed_profiles
from integration_tests.test_exams_database import create, member, revision
from integration_tests.test_exams_database import request as exam_request
from neuroproctor.common.errors import ApiError
from neuroproctor.modules.attempts.media_access import SQLAttemptMediaAccess
from neuroproctor.modules.attempts.models import AttemptRow
from neuroproctor.modules.authorization.models import AssignmentRow, AuditRow
from neuroproctor.modules.authorization.repository import AuthorizationRepository
from neuroproctor.modules.directory.eligibility import SQLDirectoryEligibility
from neuroproctor.modules.exams.attempt_access import SQLAttemptExamAccess
from neuroproctor.modules.exams.models import ExamRow, InvigilatorRow
from neuroproctor.modules.identity.service import IdentityService
from neuroproctor.modules.media.control import LiveKitControl
from neuroproctor.modules.media.guard import MediaGuard, MediaLeaseStore
from neuroproctor.modules.media.models import GrantRow, RoomRow
from neuroproctor.modules.media.repository import SQLMediaRepository
from neuroproctor.modules.media.signaling import SignalingGateway
from neuroproctor.modules.media.tokens import LiveKitSigner


@asynccontextmanager
async def media_stack(*, timeout_seconds: int = 150) -> AsyncIterator[Stack]:
    if timeout_seconds not in {150, 360, 1800}:
        raise ValueError("Unsupported local fixture timeout")
    async with stack() as s, asyncio.timeout(timeout_seconds):
        # Missing SFU credentials are a test failure, never a skipped/fake backend.
        signer = LiveKitSigner(
            os.environ["NP_TEST_LIVEKIT_KEY"], SecretStr(os.environ["NP_TEST_LIVEKIT_SECRET"])
        )
        repo = SQLMediaRepository(
            cast(AuthorizationRepository, s.app.state.authorization_repository),
            SQLAttemptMediaAccess(SQLAttemptExamAccess(), SQLDirectoryEligibility()),
            signer,
        )
        control = LiveKitControl("http://127.0.0.1:7880", signer)
        temporary = tempfile.TemporaryDirectory(prefix="np-media-guard-")
        leases = MediaLeaseStore(Path(temporary.name) / "cleanup.sqlite")
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "neuroproctor.modules.media.guard",
            env={
                **os.environ,
                "NEUROPROCTOR_ENVIRONMENT": "test",
                "NEUROPROCTOR_MEDIA_ENABLED": "true",
                "NEUROPROCTOR_MEDIA_GUARD_PATH": str(leases.path),
                "NEUROPROCTOR_LIVEKIT_URL": "http://127.0.0.1:7880",
                "NEUROPROCTOR_LIVEKIT_API_KEY": os.environ["NP_TEST_LIVEKIT_KEY"],
                "NEUROPROCTOR_LIVEKIT_API_SECRET": os.environ["NP_TEST_LIVEKIT_SECRET"],
            },
        )
        s.app.state.media_repository, s.app.state.media_control = repo, control
        s.app.state.media_guard_process = process
        s.app.state.media_gateway = SignalingGateway(
            "http://127.0.0.1:7880",
            repo,
            control,
            cast(IdentityService, s.app.state.identity_service),
            leases,
        )
        try:
            # Measured cold Windows guard import: 30.83s under local load. Keep a
            # separate bounded startup budget; the 4s live-heartbeat rule is unchanged.
            startup_deadline = time.monotonic() + 60
            while time.monotonic() < startup_deadline:
                try:
                    await asyncio.to_thread(leases.ready)
                    break
                except ApiError:
                    if process.returncode is not None:
                        raise RuntimeError("Independent media guard failed to start") from None
                    await asyncio.sleep(0.05)
            else:
                raise RuntimeError("Independent media guard readiness timed out")
            yield s
        finally:
            if process.returncode is None:
                process.terminate()
            await asyncio.wait_for(process.wait(), timeout=5)
            await control.close()
            await cleanup_private_fixture(temporary)


async def request(
    s: Stack,
    label: str | None,
    method: str,
    path: str,
    body: dict[str, object] | None = None,
    *,
    csrf: bool = True,
    origin: str = "http://localhost:5173",
) -> httpx.Response:
    headers = {}
    if label:
        current = s.sessions[label]
        headers = {"Cookie": f"np_session={current.session_id}", "Origin": origin}
        if csrf:
            headers["X-CSRF-Token"] = current.csrf_token
    return await s.client.request(method, "/api/v1/media" + path, json=body, headers=headers)


def test_actual_sfu_invalid_expired_grant_and_room_admin_denial() -> None:
    async def scenario() -> None:
        async with media_stack() as s:
            _, attempt, device = await active(s)
            issued = await grant(s, attempt, device)
            repo = cast(SQLMediaRepository, s.app.state.media_repository)
            room, private, _ = await repo.connect(s.sessions["student"], UUID(str(issued["id"])))
            token = private.get_secret_value()
            async with httpx.AsyncClient(timeout=3, trust_env=False) as client:
                for invalid in (token + "invalid", "invalid"):
                    result = await client.get(
                        "http://127.0.0.1:7880/rtc/validate",
                        headers={"Authorization": "Bearer " + invalid},
                    )
                    assert result.status_code in {401, 403}
                denied = await client.post(
                    "http://127.0.0.1:7880/twirp/livekit.RoomService/RemoveParticipant",
                    headers={"Authorization": "Bearer " + token},
                    json={"room": str(room), "identity": str(issued["id"])},
                )
                assert denied.status_code in {401, 403}
            delay = (
                datetime.fromisoformat(str(issued["expires_at"])) - datetime.now(UTC)
            ).total_seconds()
            await asyncio.sleep(max(0, delay) + 1)
            # Actual application expiry is strict even though upstream SFU JWT
            # verification has documented clock leeway. Never rely on it to kick.
            with pytest.raises(ApiError) as err:
                await repo.connect(s.sessions["student"], UUID(str(issued["id"])))
            assert err.value.code == "MEDIA_GRANT_EXPIRED"
            await cast(LiveKitControl, s.app.state.media_control).create(room)
            claims = jwt.decode(
                token,
                repo.signer.api_secret.get_secret_value(),
                algorithms=["HS256"],
                options={"verify_exp": False},
            )
            claims["exp"] = int(datetime.now(UTC).timestamp()) - 3600
            expired_test_token = jwt.encode(
                claims, repo.signer.api_secret.get_secret_value(), algorithm="HS256"
            )
            async with httpx.AsyncClient(timeout=3, trust_env=False) as client:
                expired = await client.get(
                    "http://127.0.0.1:7880/rtc/validate",
                    headers={"Authorization": "Bearer " + expired_test_token},
                )
                assert expired.status_code in {401, 403}

    asyncio.run(scenario())


def test_actual_guard_restart_and_network_control_outage_recovery() -> None:
    async def scenario() -> None:
        async with media_stack() as s:
            _, attempt, device = await active(s)
            issued = await grant(s, attempt, device)
            repo = cast(SQLMediaRepository, s.app.state.media_repository)
            gateway = cast(SignalingGateway, s.app.state.media_gateway)
            grant_id = UUID(str(issued["id"]))
            room, private, expires = await repo.connect(s.sessions["student"], grant_id)
            await asyncio.to_thread(gateway.leases.admit, grant_id, room, expires)
            await gateway.control.create(room)
            # Stop the independent guard while a private server fixture joins the
            # actual SFU. No browser, URL bearer or simulated SFU response is used.
            process = cast(asyncio.subprocess.Process, s.app.state.media_guard_process)
            process.terminate()
            await asyncio.wait_for(process.wait(), timeout=5)
            async with connect(
                "ws://127.0.0.1:7880/rtc?protocol=15&auto_subscribe=0",
                additional_headers={"Authorization": "Bearer " + private.get_secret_value()},
                logger=gateway._logger,
                proxy=None,
                max_size=65536,
                max_queue=4,
            ) as joined:
                first = await asyncio.wait_for(joined.recv(), timeout=5)
                assert isinstance(first, bytes)
                assert rtc.SignalResponse.FromString(first).join.participant.identity == str(
                    grant_id
                )
                await asyncio.to_thread(gateway.leases.request, grant_id)
                # Real refused loopback HTTP connection while SFU remains available.
                unavailable = LiveKitControl("http://127.0.0.1:1", repo.signer)
                try:
                    guard = MediaGuard(gateway.leases, unavailable)
                    assert not await guard.step()
                    assert gateway.leases.pending()[0].requested
                    recovered = MediaGuard(MediaLeaseStore(gateway.leases.path), gateway.control)
                    assert await recovered.step()
                    assert gateway.leases.pending() == []
                    removed = False
                    async with asyncio.timeout(5):
                        while True:
                            try:
                                message = await joined.recv()
                            except ConnectionClosed:
                                break
                            assert isinstance(message, bytes)
                            signal = rtc.SignalResponse.FromString(message)
                            if signal.WhichOneof("message") == "leave":
                                assert signal.leave.reason == models.PARTICIPANT_REMOVED
                                removed = True
                    assert removed, "Actual SFU did not confirm participant removal"
                    with pytest.raises(ApiError):
                        gateway.leases.admit(
                            grant_id, room, datetime.now(UTC) + timedelta(seconds=10)
                        )
                finally:
                    await unavailable.close()

    asyncio.run(scenario())


def test_actual_independent_guard_removes_expired_participant_without_api_watch() -> None:
    async def scenario() -> None:
        async with media_stack() as s:
            _, attempt, device = await active(s)
            issued = await grant(s, attempt, device)
            repo = cast(SQLMediaRepository, s.app.state.media_repository)
            gateway = cast(SignalingGateway, s.app.state.media_gateway)
            grant_id = UUID(str(issued["id"]))
            room, private, expires = await repo.connect(s.sessions["student"], grant_id)
            await asyncio.to_thread(gateway.leases.admit, grant_id, room, expires)
            await gateway.control.create(room)
            # Private actual SFU connection deliberately has NO API authority-watch
            # task. The independently spawned guard must enforce the original lease.
            async with connect(
                "ws://127.0.0.1:7880/rtc?protocol=15&auto_subscribe=0",
                additional_headers={"Authorization": "Bearer " + private.get_secret_value()},
                logger=gateway._logger,
                proxy=None,
                max_size=65536,
                max_queue=4,
            ) as joined:
                first = await asyncio.wait_for(joined.recv(), timeout=5)
                assert isinstance(first, bytes)
                assert rtc.SignalResponse.FromString(first).join.participant.identity == str(
                    grant_id
                )
                removed = False
                async with asyncio.timeout(36):
                    while True:
                        try:
                            message = await joined.recv()
                        except ConnectionClosed:
                            break
                        assert isinstance(message, bytes)
                        signal = rtc.SignalResponse.FromString(message)
                        if signal.WhichOneof("message") == "leave":
                            assert signal.leave.reason == models.PARTICIPANT_REMOVED
                            assert datetime.now(UTC) >= expires
                            removed = True
                assert removed, "Independent guard did not remove the actual expired participant"
                for _ in range(40):
                    if not gateway.leases.pending():
                        break
                    await asyncio.sleep(0.05)
                assert gateway.leases.pending() == []

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "purpose,source", [("invigilator", models.CAMERA), ("student", models.SCREEN_SHARE)]
)
def test_actual_sfu_rejects_viewer_publish_and_unapproved_student_source(
    purpose: str, source: models.TrackSource
) -> None:
    async def scenario() -> None:
        async with media_stack() as s:
            _, attempt, device = await active(s)
            issued = await request(
                s,
                purpose,
                "POST",
                f"/attempts/{attempt['id']}/grants",
                body(device) if purpose == "student" else body(),
            )
            assert issued.status_code == 200
            repo = cast(SQLMediaRepository, s.app.state.media_repository)
            gateway = cast(SignalingGateway, s.app.state.media_gateway)
            grant_id = UUID(issued.json()["id"])
            room, private, _ = await repo.connect(s.sessions[purpose], grant_id)
            await gateway.control.create(room)
            try:
                async with connect(
                    "ws://127.0.0.1:7880/rtc?protocol=15&auto_subscribe=0",
                    additional_headers={"Authorization": "Bearer " + private.get_secret_value()},
                    logger=gateway._logger,
                    proxy=None,
                    max_size=65536,
                    max_queue=4,
                ) as joined:
                    initial = await asyncio.wait_for(joined.recv(), timeout=5)
                    assert isinstance(initial, bytes)
                    permissions = rtc.SignalResponse.FromString(initial).join.participant.permission
                    assert permissions.can_publish is (purpose == "student")
                    assert not permissions.can_publish_data
                    request_track = rtc.SignalRequest(
                        add_track=rtc.AddTrackRequest(
                            cid="synthetic-forbidden-track",
                            name="synthetic",
                            type=models.VIDEO,
                            source=source,
                            width=320,
                            height=240,
                        )
                    )
                    await joined.send(request_track.SerializeToString())
                    async with asyncio.timeout(5):
                        while True:
                            message = await joined.recv()
                            assert isinstance(message, bytes)
                            signal = rtc.SignalResponse.FromString(message)
                            assert signal.WhichOneof("message") != "track_published"
                            if signal.WhichOneof("message") == "request_response":
                                assert (
                                    signal.request_response.reason
                                    == rtc.RequestResponse.NOT_ALLOWED
                                )
                                assert (
                                    signal.request_response.add_track.cid
                                    == "synthetic-forbidden-track"
                                )
                                break
            finally:
                await gateway.control.remove(room, grant_id)

    asyncio.run(scenario())


def body(device: UUID | None = None, generation: int = 1) -> dict[str, object]:
    result: dict[str, object] = {"command_id": str(uuid4()), "purpose": "invigilator"}
    if device is not None:
        result.update(purpose="student", device_id=str(device), lease_generation=generation)
    return result


async def grant(s: Stack, attempt: dict[str, object], device: UUID) -> dict[str, object]:
    result = await request(
        s,
        "student",
        "POST",
        f"/attempts/{attempt['id']}/grants",
        body(device, int(str(attempt["lease_generation"]))),
    )
    assert result.status_code == 200, result.text
    return dict(result.json())


@pytest.mark.parametrize(
    "label",
    [
        None,
        "other_student",
        "unprovisioned",
        "reviewer",
        "exam_admin",
        "university_admin",
        "foreign_admin",
    ],
)
def test_media_all_sensitive_routes_deny_unowned_or_unassigned(label: str | None) -> None:
    async def scenario() -> None:
        async with media_stack() as s:
            _, attempt, device = await active(s)
            issued = await grant(s, attempt, device)
            for method, path, data in (
                ("POST", f"/attempts/{attempt['id']}/grants", body(device)),
                ("POST", f"/attempts/{attempt['id']}/grants", body()),
                ("GET", f"/grants/{issued['id']}", None),
                ("GET", f"/grants/{issued['id']}/rtc/validate", None),
                ("DELETE", f"/grants/{issued['id']}", None),
            ):
                result = await request(s, label, method, path, data)
                expected = 401 if label is None else 404 if label == "foreign_admin" else 403
                assert result.status_code == expected, result.text

    asyncio.run(scenario())


def test_media_grants_idempotent_opaque_policy_scoped_and_audited() -> None:
    async def scenario() -> None:
        async with media_stack() as s:
            _, attempt, device = await active(s)
            data = body(device)
            first, replay = await asyncio.gather(
                *[
                    request(s, "student", "POST", f"/attempts/{attempt['id']}/grants", data)
                    for _ in range(2)
                ]
            )
            assert first.status_code == replay.status_code == 200
            assert first.json()["id"] == replay.json()["id"]
            issued = first.json()
            assert issued["allowed_sources"] == ["camera"] and issued["can_subscribe"] is False
            assert issued["coverage"] == "NOT_ANALYZED" and "access_token" not in issued
            assert "student_id" not in issued and "institution_id" not in issued
            expires = datetime.fromisoformat(issued["expires_at"])
            assert 0 < (expires - datetime.now(UTC)).total_seconds() <= 30
            viewer = await request(
                s, "invigilator", "POST", f"/attempts/{attempt['id']}/grants", body()
            )
            assert viewer.status_code == 200, viewer.text
            assert viewer.json()["can_subscribe"] is True and viewer.json()["can_publish"] is False
            assert viewer.json()["allowed_sources"] == []
            async with async_sessionmaker(s.admin)() as db:
                assert (
                    await db.scalar(
                        select(func.count())
                        .select_from(RoomRow)
                        .where(RoomRow.institution_id == s.tenant)
                    )
                    == 1
                )
                assert (
                    await db.scalar(
                        select(func.count())
                        .select_from(GrantRow)
                        .where(GrantRow.institution_id == s.tenant)
                    )
                    == 2
                )
                assert (
                    await db.scalar(
                        select(func.count())
                        .select_from(AuditRow)
                        .where(
                            AuditRow.institution_id == s.tenant, AuditRow.action == "media.issued"
                        )
                    )
                    == 2
                )
            conflict = await request(
                s, "student", "POST", f"/attempts/{attempt['id']}/grants", body(device)
            )
            assert conflict.status_code == 409 and conflict.json()["code"] == "MEDIA_GRANT_EXISTS"

    asyncio.run(scenario())


def test_media_current_lease_policy_workflow_revocation_and_expiry() -> None:
    async def scenario() -> None:
        async with media_stack() as s:
            _, attempt, device = await active(s)
            issued = await grant(s, attempt, device)
            repo = cast(SQLMediaRepository, s.app.state.media_repository)
            gid = UUID(str(issued["id"]))
            room, token, expires_at = await repo.connect(s.sessions["student"], gid)
            assert expires_at > datetime.now(UTC)
            assert room != UUID(str(attempt["id"])) and str(token) == "**********"
            # Existing grant replay still rechecks current role before receipts.
            async with async_sessionmaker(s.admin)() as db, db.begin():
                row = await db.get(AssignmentRow, s.roles["student"])
                assert row is not None
                row.revoked = True
            with pytest.raises(ApiError) as err:
                await repo.connect(s.sessions["student"], gid)
            assert err.value.status_code == 403

    asyncio.run(scenario())


def test_media_disconnect_submit_second_device_and_mutation_csrf_deny() -> None:
    async def scenario() -> None:
        async with media_stack() as s:
            _, attempt, device = await active(s)
            wrong = await request(
                s, "student", "POST", f"/attempts/{attempt['id']}/grants", body(uuid4())
            )
            assert wrong.status_code == 409 and wrong.json()["code"] == "DEVICE_CONFLICT"
            issued = await grant(s, attempt, device)
            for method, path, data in (
                ("POST", f"/attempts/{attempt['id']}/grants", body(device)),
                ("DELETE", f"/grants/{issued['id']}", None),
            ):
                missing = await request(s, "student", method, path, data, csrf=False)
                assert missing.status_code == 403 and missing.json()["code"] == "CSRF_INVALID"
                wrong_origin = await request(
                    s, "student", method, path, data, origin="https://other.invalid"
                )
                assert (
                    wrong_origin.status_code == 403
                    and wrong_origin.json()["code"] == "ORIGIN_DENIED"
                )
            attempt = await act(s, attempt, device, "disconnect")
            read = await request(s, "student", "GET", f"/grants/{issued['id']}")
            assert read.status_code == 409 and read.json()["code"] == "MEDIA_NOT_ELIGIBLE"

    asyncio.run(scenario())


def test_media_rls_runtime_anchors_and_atomic_audit() -> None:
    async def scenario() -> None:
        async with media_stack() as s:
            _, attempt, device = await active(s)
            issued = await grant(s, attempt, device)
            gid = UUID(str(issued["id"]))
            async with async_sessionmaker(s.runtime)() as db, db.begin():
                assert await db.scalar(select(func.count()).select_from(GrantRow)) == 0
                await db.execute(
                    text("SELECT set_config('np.institution_id', :tenant, true)"),
                    {"tenant": str(s.tenant)},
                )
                assert await db.scalar(select(func.count()).select_from(GrantRow)) == 1
            for statement in (
                "DELETE FROM media_grants WHERE id=:id",
                "UPDATE media_grants SET room_id=id WHERE id=:id",
                "UPDATE media_rooms SET attempt_id=id WHERE id=:id",
                "CREATE TABLE media_runtime_probe(id integer)",
            ):
                with pytest.raises(SQLAlchemyError):
                    async with async_sessionmaker(s.runtime)() as db, db.begin():
                        await db.execute(
                            text("SELECT set_config('np.institution_id', :tenant, true)"),
                            {"tenant": str(s.tenant)},
                        )
                        await db.execute(text(statement), {"id": gid})
            revoked = await request(s, "student", "DELETE", f"/grants/{gid}")
            assert revoked.status_code == 204, revoked.text
            repo = cast(SQLMediaRepository, s.app.state.media_repository)
            with pytest.raises(ApiError) as err:
                await repo.connect(s.sessions["student"], gid)
            assert err.value.code == "MEDIA_GRANT_EXPIRED"

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "change,code",
    [
        ("enrollment", "AUTHORIZATION_DENIED"),
        ("lease_generation", "LEASE_CONFLICT"),
        ("session_fingerprint", "DEVICE_CONFLICT"),
        ("acknowledgement", "MEDIA_NOT_ELIGIBLE"),
        ("exam_closed", "MEDIA_NOT_ELIGIBLE"),
        ("deadline", "MEDIA_NOT_ELIGIBLE"),
    ],
)
def test_media_rechecks_owning_domain_state_before_replay(change: str, code: str) -> None:
    async def scenario() -> None:
        async with media_stack() as s:
            exam, attempt, device = await active(s)
            issued = await grant(s, attempt, device)
            async with async_sessionmaker(s.admin)() as db, db.begin():
                row = await db.get(AttemptRow, UUID(str(attempt["id"])))
                current_exam = await db.get(ExamRow, UUID(str(exam["id"])))
                assert row is not None and current_exam is not None
                if change == "enrollment":
                    await db.execute(
                        text(
                            "DELETE FROM exams_enrollments WHERE institution_id=:tenant "
                            "AND exam_id=:exam AND principal_id=:student"
                        ),
                        {"tenant": s.tenant, "exam": current_exam.id, "student": s.ids["student"]},
                    )
                elif change == "lease_generation":
                    row.lease_generation += 1
                elif change == "session_fingerprint":
                    row.session_fingerprint = "0" * 64
                elif change == "acknowledgement":
                    row.acknowledged_policy_version = None
                elif change == "exam_closed":
                    current_exam.status = "closed"
                elif change == "deadline":
                    current_exam.start_at = datetime.now(UTC) - timedelta(minutes=2)
                    current_exam.end_at = datetime.now(UTC) - timedelta(seconds=1)
            repo = cast(SQLMediaRepository, s.app.state.media_repository)
            with pytest.raises(ApiError) as err:
                await repo.connect(s.sessions["student"], UUID(str(issued["id"])))
            assert err.value.code == code
            read = await request(s, "student", "GET", f"/grants/{issued['id']}")
            assert read.status_code in {403, 409} and read.json()["code"] == code

    asyncio.run(scenario())


def test_media_exact_invigilator_scope_without_business_assignment_is_denied() -> None:
    async def scenario() -> None:
        async with media_stack() as s:
            exam, attempt, _ = await active(s)
            viewer = await request(
                s, "invigilator", "POST", f"/attempts/{attempt['id']}/grants", body()
            )
            assert viewer.status_code == 200
            async with async_sessionmaker(s.admin)() as db, db.begin():
                assigned = await db.scalar(
                    select(InvigilatorRow).where(
                        InvigilatorRow.institution_id == s.tenant,
                        InvigilatorRow.exam_id == UUID(str(exam["id"])),
                        InvigilatorRow.principal_id == s.ids["invigilator"],
                    )
                )
                assert assigned is not None
                await db.delete(assigned)
            repo = cast(SQLMediaRepository, s.app.state.media_repository)
            with pytest.raises(ApiError) as err:
                await repo.connect(s.sessions["invigilator"], UUID(viewer.json()["id"]))
            assert err.value.code == "AUTHORIZATION_DENIED"

    asyncio.run(scenario())


def test_media_policy_without_capture_disables_student_and_viewer() -> None:
    async def scenario() -> None:
        async with media_stack() as s:
            await seed_profiles(s)
            exam = await create(s)
            updated = await exam_request(
                s,
                "exam_admin",
                "PUT",
                f"/{exam['id']}/policy",
                {
                    **revision(exam),
                    "policy": {
                        "camera_required": False,
                        "screen_required": False,
                        "microphone_required": False,
                        "coverage_notice": "Synthetic no-capture policy",
                    },
                },
            )
            assert updated.status_code == 200, updated.text
            exam = dict(updated.json())
            exam = await member(s, exam, "student")
            exam = await member(s, exam, "invigilator", invigilator=True)
            published = await exam_request(
                s, "exam_admin", "POST", f"/{exam['id']}/publish", revision(exam)
            )
            assert published.status_code == 200
            async with async_sessionmaker(s.admin)() as db, db.begin():
                row = await db.get(ExamRow, UUID(str(exam["id"])))
                assert row is not None
                row.start_at = datetime.now(UTC) - timedelta(minutes=1)
                row.end_at = row.start_at + timedelta(hours=1)
            joined = await attempt_request(s, "student", "POST", f"/exams/{exam['id']}/join", {})
            assert joined.status_code == 200
            attempt, device = dict(joined.json()), uuid4()
            for action, extras in (
                ("check_in", {"path": "standard"}),
                ("acknowledge", {"policy_version": 2}),
                ("ready", {}),
                ("start", {}),
            ):
                attempt = await act(s, attempt, device, action, **extras)
            for label, command in (("student", body(device)), ("invigilator", body())):
                denied = await request(
                    s, label, "POST", f"/attempts/{attempt['id']}/grants", command
                )
                assert denied.status_code == 409
                assert denied.json()["code"] == "MEDIA_DISABLED_BY_POLICY"
            async with async_sessionmaker(s.admin)() as db:
                assert (
                    await db.scalar(
                        select(func.count())
                        .select_from(RoomRow)
                        .where(RoomRow.institution_id == s.tenant)
                    )
                    == 0
                )

    asyncio.run(scenario())
