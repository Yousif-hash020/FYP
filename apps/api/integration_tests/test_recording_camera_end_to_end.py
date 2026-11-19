"""Actual LiveKit/browser recorder/S3/SQL and opt-in worker; synthetic video only.

No Egress service, MinIO, physical capture, OIDC login or qualified AI is implied.
Uses an existing migrated synthetic database, without trigger overrides or deletion.
"""

import asyncio
import hashlib
import importlib
import json
import os
import secrets
import tempfile
import time
from collections.abc import AsyncIterator, Awaitable
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

import httpx
import pytest
import uvicorn
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from integration_tests.evidence_fixture import private_storage
from integration_tests.recording_browser_evidence import review_frontend, review_in_browser
from integration_tests.test_attempts_database import command as attempt_command
from integration_tests.test_attempts_database import request as attempt_request
from integration_tests.test_authorization_database import stack
from integration_tests.test_evidence_database import recordable
from integration_tests.test_evidence_database import request as evidence_request
from integration_tests.test_observation_database import request as observation_request
from neuroproctor.common.config import Settings
from neuroproctor.common.errors import ApiError
from neuroproctor.main import create_app
from neuroproctor.modules.attempts.media_access import SQLAttemptMediaAccess
from neuroproctor.modules.authorization.models import AssignmentRow
from neuroproctor.modules.directory.eligibility import SQLDirectoryEligibility
from neuroproctor.modules.evidence.models import Recording
from neuroproctor.modules.evidence.video_container import require_video_webm
from neuroproctor.modules.evidence.worker import create_worker_app
from neuroproctor.modules.exams.attempt_access import SQLAttemptExamAccess
from neuroproctor.modules.media.contracts import MediaGrantRequest
from neuroproctor.modules.media.guard import MediaGuard
from neuroproctor.modules.media.recording_access import SQLRecordingRoomAccess
from neuroproctor.modules.media.tokens import LiveKitSigner
from neuroproctor.modules.observations.camera_authority import CameraAuthority, CameraJob
from neuroproctor.modules.observations.contracts import ObservationQuery

pytestmark = pytest.mark.skipif(
    os.environ.get("NP_TEST_REAL_RECORDING") != "true",
    reason="Explicit isolated native runtime, cached storage and real SFU required",
)


@asynccontextmanager
async def background(work: Awaitable[object]) -> AsyncIterator[asyncio.Task[object]]:
    task = asyncio.ensure_future(work)
    try:
        yield task
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


@asynccontextmanager
async def serving(
    app: FastAPI, port: int, *, lifespan: Literal["auto", "on", "off"] = "on"
) -> AsyncIterator[None]:
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host="127.0.0.1",
            port=port,
            access_log=False,
            log_level="warning",
            lifespan=lifespan,
        )
    )
    task = asyncio.create_task(server.serve())
    try:
        async with asyncio.timeout(50):
            while not server.started:
                if task.done():
                    task.result()
                    raise AssertionError("Owned private recorder failed startup")
                await asyncio.sleep(0.05)
        yield
    finally:
        server.should_exit = True
        await asyncio.wait_for(task, 15)


@pytest.mark.parametrize("ending", ["complete", "stop", "revoke", "disconnect_reconnect"])
def test_real_recording_and_automatic_camera_lifecycle(ending: str) -> None:
    rtc = importlib.import_module("livekit.rtc")
    run_camera_job = importlib.import_module("monitoring.application").run_camera_job
    root = Path(__file__).resolve().parents[3]

    async def scenario() -> None:
        started = time.monotonic()
        async with (
            stack() as s,
            asyncio.timeout(180),
            private_storage() as (writer, reader),
            AsyncExitStack() as resources,
        ):
            private = resources.enter_context(tempfile.TemporaryDirectory(prefix="np-real-record-"))
            job_ready: asyncio.Queue[CameraJob] = asyncio.Queue()
            receipts = []

            async def native_runner(url: str, owner: CameraAuthority, job: CameraJob) -> object:
                job_ready.put_nowait(job)
                receipt = await run_camera_job(url, owner, job)
                receipts.append(receipt)
                return receipt

            port = int(os.environ.get("NP_TEST_NATIVE_RTC_PORT", "7880"))
            origin = "http://127.0.0.1:8011"
            sfu = f"http://127.0.0.1:{port}"
            secret = SecretStr(secrets.token_urlsafe(32))
            signer = LiveKitSigner(
                os.environ["NP_TEST_LIVEKIT_KEY"], SecretStr(os.environ["NP_TEST_LIVEKIT_SECRET"])
            )
            app = create_app(
                Settings(
                    _env_file=None,
                    environment="test",
                    allowed_origins=["http://localhost:5173", "http://127.0.0.1:4175"],
                    media_enabled=True,
                    livekit_url=sfu,
                    livekit_api_key=signer.api_key,
                    livekit_api_secret=signer.api_secret,
                    media_guard_path=str(Path(private) / "guard.sqlite"),
                    recording_enabled=True,
                    evidence_key=SecretStr(secrets.token_hex(32)),
                    evidence_worker_url=origin,
                    evidence_worker_secret=secret,
                ),
                identity_service=s.app.state.identity_service,
                authorization_repository=s.app.state.authorization_repository,
                camera_job_runner=native_runner,
            )
            await resources.enter_async_context(app.router.lifespan_context(app))
            await s.client.aclose()
            s.app = app
            s.client = httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://localhost:5173"
            )
            repo = app.state.evidence_repository
            media = app.state.media_repository
            control = app.state.media_control
            leases = app.state.media_gateway.leases
            leases.initialize()
            guard = MediaGuard(leases, control)
            assert await guard.step()
            await resources.enter_async_context(background(guard.run()))
            worker = create_worker_app(
                repo,
                app.state.identity_service,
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
                origin,
                sfu,
            )
            # Warm actual Node/Chromium before issuing short-lived media grants.
            await resources.enter_async_context(serving(worker, 8011))
            if ending in {"complete", "disconnect_reconnect"}:
                await resources.enter_async_context(serving(app, 8010, lifespan="off"))
                await resources.enter_async_context(review_frontend(root, Path(private)))
            http = await resources.enter_async_context(
                httpx.AsyncClient(base_url=origin, timeout=5, trust_env=False)
            )
            assert (await http.post("/private/start", json={})).status_code == 403
            exam, attempt, device = await recordable(s)
            attempt_id = UUID(str(attempt["id"]))

            async def heartbeat() -> None:
                while True:
                    await asyncio.sleep(5)
                    tick = await attempt_request(
                        s,
                        "student",
                        "POST",
                        f"/{attempt_id}/student-actions/heartbeat",
                        attempt_command(attempt, device),
                    )
                    assert tick.status_code == 200
                    attempt.update(tick.json())

            heartbeat_task = await resources.enter_async_context(background(heartbeat()))
            assert isinstance(attempt["lease_generation"], int)
            student = await media.issue(
                s.sessions["student"],
                attempt_id,
                MediaGrantRequest(
                    command_id=uuid4(),
                    purpose="student",
                    device_id=device,
                    lease_generation=int(attempt["lease_generation"]),
                ),
                uuid4(),
            )
            viewer = await media.issue(
                s.sessions["invigilator"],
                attempt_id,
                MediaGrantRequest(command_id=uuid4(), purpose="invigilator"),
                uuid4(),
            )
            room, token, expires = await media.connect(s.sessions["student"], student.id)
            leases.admit(student.id, room, expires)
            await control.create(room)
            publisher = rtc.Room()
            resources.push_async_callback(publisher.disconnect)
            await asyncio.wait_for(
                publisher.connect(
                    sfu.replace("http://", "ws://"),
                    token.get_secret_value(),
                    options=rtc.RoomOptions(auto_subscribe=False),
                ),
                10,
            )
            camera, screen = rtc.VideoSource(320, 240), rtc.VideoSource(320, 240)
            camera_track = await publisher.local_participant.publish_track(
                rtc.LocalVideoTrack.create_video_track("synthetic-red-camera", camera),
                rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_CAMERA),
            )
            screen_track = await publisher.local_participant.publish_track(
                rtc.LocalVideoTrack.create_video_track("excluded-blue-screen", screen),
                rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_SCREENSHARE),
            )

            async def frames() -> None:
                index = 0
                while True:
                    for source, rgb in ((camera, b"\xff\x00\x00"), (screen, b"\x00\x00\xff")):
                        source.capture_frame(
                            rtc.VideoFrame(320, 240, rtc.VideoBufferType.RGB24, rgb * (320 * 240)),
                            timestamp_us=index * 100_000,
                        )
                    index += 1
                    await asyncio.sleep(0.1)

            frame_task = await resources.enter_async_context(background(frames()))
            body = {
                "command_id": str(uuid4()),
                "policy_version": 1,
                "source": "camera",
                "duration_seconds": 15,
            }
            path = f"/attempts/{attempt_id}/recordings"
            for label in (None, "student", "foreign_admin"):
                denied = await evidence_request(s, label, "POST", path, body)
                assert denied.status_code in {401, 403, 404}
            dispatcher = app.state.camera_dispatcher
            authority = app.state.camera_authority
            # Genuine refused TCP connection, not a recorder acceptance double.
            recorder = app.state.evidence_dispatcher
            working_client = recorder.client
            async with httpx.AsyncClient(base_url="http://127.0.0.1:1", trust_env=False) as refused:
                recorder.client = refused
                try:
                    unavailable = await evidence_request(s, "invigilator", "POST", path, body)
                    assert unavailable.status_code == 503
                    assert not worker.state.jobs and not dispatcher.tasks and not authority.jobs
                finally:
                    recorder.client = working_client
            command_started = time.monotonic()
            accepted = await evidence_request(s, "invigilator", "POST", path, body)
            assert accepted.status_code == 200
            recording = Recording.model_validate(accepted.json())
            job = await asyncio.wait_for(job_ready.get(), 5)
            assert job.track_id == camera_track.sid and job.scope.room_id == room
            assert job.scope.viewer_grant_id == viewer.id
            assert job.scope.institution_id == s.tenant and job.scope.attempt_id == attempt_id
            duplicate = await evidence_request(s, "invigilator", "POST", path, body)
            assert duplicate.status_code == 200 and len(dispatcher.tasks) == 1
            assert len(worker.state.jobs) == 1
            async with asyncio.timeout(8):
                while True:
                    rows = await app.state.observation_repository.list_frames(
                        s.sessions["invigilator"],
                        attempt_id,
                        ObservationQuery(source="camera", worker_only=True),
                    )
                    if len(rows) >= 2 and worker.state.jobs[recording.id].connected:
                        break
                    await asyncio.sleep(0.1)
            assert all(
                row.status == "NOT_ANALYZED" and not row.persons and not row.objects for row in rows
            )
            visible = await observation_request(s, "invigilator", f"/{attempt_id}?worker_only=true")
            assert visible.status_code == 200 and len(visible.json()) >= 2
            assert (
                await observation_request(s, "foreign_admin", f"/{attempt_id}")
            ).status_code in {
                403,
                404,
            }
            latest = await repo.read(s.sessions["invigilator"], recording.id, uuid4())
            assert latest.attempt_id == attempt_id and str(latest.exam_id) == str(exam["id"])
            assert latest.state == "RECORDING"
            observation_latency = time.monotonic() - command_started
            reconnect = None
            if ending == "disconnect_reconnect":
                previous_job, previous_recording = job, recording
                # SFU actually disconnects the worker. It must not reuse stale
                # authority: a new recording command gets a distinct SQL binding.
                await control.remove(room, previous_job.id)
                async with asyncio.timeout(5):
                    while dispatcher.tasks or authority.jobs:
                        await asyncio.sleep(0.05)
                ended = await evidence_request(
                    s,
                    "invigilator",
                    "POST",
                    f"/recordings/{recording.id}/stop",
                    {"command_id": str(uuid4()), "expected_revision": latest.revision},
                )
                assert ended.status_code == 200
                async with asyncio.timeout(5):
                    while worker.state.jobs:
                        await asyncio.sleep(0.05)
                body = {**body, "command_id": str(uuid4()), "duration_seconds": 10}
                resumed = await evidence_request(s, "invigilator", "POST", path, body)
                assert resumed.status_code == 200
                recording = Recording.model_validate(resumed.json())
                job = await asyncio.wait_for(job_ready.get(), 5)
                assert job.id != previous_job.id and recording.id != previous_recording.id
                assert job.observation_session_id != previous_job.observation_session_id
                assert job.track_id == camera_track.sid
                with pytest.raises(ApiError):
                    await authority.publish(previous_job, rows[-1])
                reconnect = {
                    "sfu_disconnect": True,
                    "fresh_authorized_recording": True,
                    "new_worker_and_session": True,
                    "old_binding_rejected": True,
                }
            if ending == "stop":
                stopped = await evidence_request(
                    s,
                    "invigilator",
                    "POST",
                    f"/recordings/{recording.id}/stop",
                    {"command_id": str(uuid4()), "expected_revision": latest.revision},
                )
                assert stopped.status_code == 200
                assert stopped.json()["error_code"] == "STOPPED_BY_AUTHORIZED_STAFF"
            elif ending == "revoke":
                # Original initiating session is revoked, not just a local test flag.
                await s.store.delete_session(s.sessions["invigilator"].session_id)
            async with asyncio.timeout(25):
                while worker.state.jobs or dispatcher.tasks or authority.jobs:
                    await asyncio.sleep(0.1)
            if heartbeat_task.done():
                heartbeat_task.result()
            assert not frame_task.done()
            assert dispatcher.failed_jobs == 0 and dispatcher.rejected_jobs == 0
            assert all(entry.grant_id not in {recording.id, job.id} for entry in leases.pending())
            for participant in (recording.id, job.id):
                missing = await control.client.post(
                    sfu + "/twirp/livekit.RoomService/GetParticipant",
                    headers={
                        "Authorization": "Bearer " + signer.administration(room).get_secret_value()
                    },
                    json={"room": str(room), "identity": str(participant)},
                )
                assert missing.status_code == 404
            with pytest.raises(ApiError):
                await authority.publish(job, rows[-1])
            evidence = None
            if ending in {"complete", "disconnect_reconnect"}:
                final = await repo.read(s.sessions["invigilator"], recording.id, uuid4())
                assert final.state == "COMPLETE" and final.segment_count == 1
                reviewer = s.sessions["reviewer"]
                segments = await repo.segments(reviewer, recording.id, uuid4())
                segment = segments[0]
                grant = await repo.replay(reviewer, recording.id, segment.id, uuid4())
                manifest, signature = await repo.replay_asset(reviewer, grant.id)
                encrypted = await reader.get(manifest.object_key)
                assert not encrypted.startswith(b"\x1a\x45\xdf\xa3")
                plaintext = repo.sealer.open(
                    encrypted,
                    manifest,
                    signature,
                    institution_id=s.tenant,
                    recording_id=recording.id,
                )
                require_video_webm(plaintext)
                assert hashlib.sha256(plaintext).hexdigest() == segment.sha256
                playback = await http.get(
                    grant.path, headers={"Cookie": f"np_session={reviewer.session_id}"}
                )
                assert playback.status_code == 200 and playback.content == plaintext
                assert playback.headers["cache-control"] == "private, no-store"
                for label in (None, "student", "foreign_admin", "invigilator"):
                    headers = (
                        {}
                        if label is None
                        else {"Cookie": f"np_session={s.sessions[label].session_id}"}
                    )
                    assert (await http.get(grant.path, headers=headers)).status_code in {
                        401,
                        403,
                        404,
                    }
                partial = await http.get(
                    grant.path,
                    headers={
                        "Cookie": f"np_session={reviewer.session_id}",
                        "Range": "bytes=0-15",
                    },
                )
                assert partial.status_code == 206 and partial.content == plaintext[:16]
                observation_panel = await review_in_browser(
                    root,
                    Path(private),
                    s.sessions["invigilator"].session_id,
                    recording.id,
                    attempt_id=attempt_id,
                )
                decoded = await review_in_browser(
                    root, Path(private), reviewer.session_id, recording.id
                )
                async with async_sessionmaker(s.admin)() as db, db.begin():
                    assignment = await db.scalar(
                        select(AssignmentRow).where(
                            AssignmentRow.institution_id == s.tenant,
                            AssignmentRow.principal_id == s.ids["reviewer"],
                            AssignmentRow.scope_id == attempt_id,
                        )
                    )
                    assert assignment is not None
                    assignment.revoked = True
                assert (
                    await http.get(
                        grant.path,
                        headers={
                            "Cookie": f"np_session={reviewer.session_id}",
                        },
                    )
                ).status_code == 403
                assert receipts and receipts[0].requested_camera_tracks == (camera_track.sid,)
                assert screen_track.sid in receipts[0].excluded_tracks
                evidence = {
                    "bytes": len(plaintext),
                    "sha256": segment.sha256,
                    "encrypted_bytes": len(encrypted),
                    "state": final.state,
                    "reviewer_browser_decoded": decoded,
                    "invigilator_observation_panel": observation_panel,
                }
            else:
                final = await repo.read(s.sessions["reviewer"], recording.id, uuid4())
                assert final.segment_count == 0 and final.state == "FAILED"
            report = {
                "status": "PASS",
                "ending": ending,
                "recording_id": str(recording.id),
                "attempt_id": str(attempt_id),
                "exam_id": str(exam["id"]),
                "institution_id": str(s.tenant),
                "elapsed_seconds": time.monotonic() - started,
                "command_to_two_observations_seconds": observation_latency,
                "terminal_recording_state": final.state,
                "reconnection": reconnect,
                "recorder": "REAL_PRIVATE_CHROMIUM_MEDIARECORDER_LIVEKIT_SUBSCRIBER",
                "storage": "REAL_PRIVATE_SEAWEEDFS_S3_ENCRYPTED",
                "livekit_egress_service": False,
                "minio": False,
                "recorder_acceptance_is_test_double": False,
                "recording": evidence,
                "stored_unavailable_observations_at_checkpoint": len(rows),
                "real_service_refusal_and_retry": True,
                "worker_and_recorder_cleanup": True,
                "foreign_tenant_denied": True,
                "synthetic_video": True,
                "actual_model_inference": False,
                "models_enabled": False,
                "default_dispatch_enabled": False,
                "production_approved": False,
            }
            prefix = os.environ.get("NP_TEST_RECORDING_REPORT_PREFIX", "sprint25-real-recorder")
            output = root / f"ml/reports/{prefix}-{ending}-20261028.json"
            output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(report))

    asyncio.run(scenario())
