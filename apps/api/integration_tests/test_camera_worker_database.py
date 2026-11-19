"""Real native RTC -> protected observation storage using synthetic app sessions.

Requires the isolated private-interface SFU and monitoring runtime. This exercises
owning SQL authorization and RLS; it does not claim a Keycloak/browser login,
qualified detector accuracy, recorded evidence bytes or a real examination.
"""

import asyncio
import importlib
import json
import os
import secrets
import tempfile
from contextlib import AsyncExitStack, suppress
from pathlib import Path
from typing import Protocol
from uuid import UUID, uuid4

import httpx
import jwt
import pytest
from pydantic import SecretStr
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from integration_tests.test_authorization_database import stack
from integration_tests.test_evidence_database import recordable
from integration_tests.test_evidence_database import repository as evidence_repository
from integration_tests.test_evidence_database import request as evidence_request
from integration_tests.test_observation_database import request as observation_request
from neuroproctor.common.config import Settings
from neuroproctor.common.errors import ApiError
from neuroproctor.main import create_app
from neuroproctor.modules.attempts.media_access import SQLAttemptMediaAccess
from neuroproctor.modules.directory.eligibility import SQLDirectoryEligibility
from neuroproctor.modules.evidence.models import Recording, RecordingCreate
from neuroproctor.modules.exams.attempt_access import SQLAttemptExamAccess
from neuroproctor.modules.media.contracts import MediaGrantRequest
from neuroproctor.modules.media.control import LiveKitControl
from neuroproctor.modules.media.guard import MediaGuard, MediaLeaseStore
from neuroproctor.modules.media.repository import SQLMediaRepository
from neuroproctor.modules.media.tokens import LiveKitSigner
from neuroproctor.modules.observations.camera_authority import CameraAuthority, CameraJob
from neuroproctor.modules.observations.contracts import ObservationQuery
from neuroproctor.modules.observations.models import ObservationFrameRow
from neuroproctor.modules.temporal.contracts import TemporalEvaluationRequest


class NativeReceipt(Protocol):
    @property
    def requested_camera_tracks(self) -> tuple[str, ...]: ...

    @property
    def excluded_tracks(self) -> tuple[str, ...]: ...

    @property
    def decoded_camera_frames(self) -> int: ...


@pytest.mark.skipif(
    os.environ.get("NP_TEST_NATIVE_CAMERA_WORKER") != "true",
    reason="Explicit isolated monitoring runtime and private-interface SFU required",
)
@pytest.mark.parametrize("dispatch_mode", ["private", "recording_command", "recording_stop"])
def test_native_camera_protected_persistence_and_revocation(dispatch_mode: str) -> None:
    # Optional native dependencies belong to the isolated monitoring runtime.
    cv2 = importlib.import_module("cv2")
    rtc = importlib.import_module("livekit.rtc")
    run_camera_job = importlib.import_module("monitoring.application").run_camera_job

    async def scenario() -> None:
        async with stack() as s, asyncio.timeout(45), AsyncExitStack() as resources:
            _, attempt, device = await recordable(s)
            attempt_id = UUID(str(attempt["id"]))
            assert isinstance(attempt["lease_generation"], int)
            observations = s.app.state.observation_repository
            recordings = evidence_repository(s)
            signer = LiveKitSigner(
                os.environ["NP_TEST_LIVEKIT_KEY"], SecretStr(os.environ["NP_TEST_LIVEKIT_SECRET"])
            )
            media = SQLMediaRepository(
                s.app.state.authorization_repository,
                SQLAttemptMediaAccess(SQLAttemptExamAccess(), SQLDirectoryEligibility()),
                signer,
            )
            port = int(os.environ.get("NP_TEST_NATIVE_RTC_PORT", "17880"))
            control = LiveKitControl(f"http://127.0.0.1:{port}", signer)
            publisher = rtc.Room()
            authority = None
            dispatcher = None
            receive = None
            guard_task = None
            stop_guard = asyncio.Event()
            temporary = tempfile.TemporaryDirectory(prefix="np-camera-authority-")
            leases = MediaLeaseStore(Path(temporary.name) / "guard.sqlite")
            leases.initialize()
            guard = MediaGuard(leases, control)
            assert await guard.step()

            async def maintain_guard() -> None:
                while not stop_guard.is_set():
                    assert await guard.step()
                    with suppress(TimeoutError):
                        await asyncio.wait_for(stop_guard.wait(), 0.25)

            guard_task = asyncio.create_task(maintain_guard())
            try:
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
                # Both IDs come from the real owning repository; no fabricated
                # lease/session/principal is substituted for the application check.
                room_id, token, publisher_expires = await media.connect(
                    s.sessions["student"], student.id
                )
                leases.admit(student.id, room_id, publisher_expires)
                await control.create(room_id)
                await asyncio.wait_for(
                    publisher.connect(
                        f"ws://127.0.0.1:{port}",
                        token.get_secret_value(),
                        options=rtc.RoomOptions(auto_subscribe=False),
                    ),
                    10,
                )
                camera, screen = rtc.VideoSource(640, 410), rtc.VideoSource(640, 410)
                camera_publication = await publisher.local_participant.publish_track(
                    rtc.LocalVideoTrack.create_video_track("prerecorded-camera", camera),
                    rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_CAMERA),
                )
                screen_publication = await publisher.local_participant.publish_track(
                    rtc.LocalVideoTrack.create_video_track("excluded-screen", screen),
                    rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_SCREENSHARE),
                )
                authority = CameraAuthority(
                    s.app.state.identity_service, media, control, leases, recordings, observations
                )
                command = RecordingCreate(command_id=uuid4(), policy_version=1, source="camera")
                dispatched_job: asyncio.Future[CameraJob] = (
                    asyncio.get_running_loop().create_future()
                )
                dispatched_receipt: asyncio.Future[NativeReceipt] = (
                    asyncio.get_running_loop().create_future()
                )

                if dispatch_mode != "private":

                    async def native_runner(
                        url: str, owner: CameraAuthority, owned_job: CameraJob
                    ) -> object:
                        dispatched_job.set_result(owned_job)
                        receipt = await run_camera_job(url, owner, owned_job)
                        dispatched_receipt.set_result(receipt)
                        return receipt

                    app = create_app(
                        Settings(
                            _env_file=None,
                            environment="test",
                            media_enabled=True,
                            livekit_url=f"http://127.0.0.1:{port}",
                            livekit_api_key=os.environ["NP_TEST_LIVEKIT_KEY"],
                            livekit_api_secret=SecretStr(os.environ["NP_TEST_LIVEKIT_SECRET"]),
                            media_guard_path=str(leases.path),
                            recording_enabled=True,
                            evidence_key=SecretStr(secrets.token_hex(32)),
                            evidence_worker_url="http://127.0.0.1:1",
                            evidence_worker_secret=SecretStr(secrets.token_urlsafe(32)),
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
                    authority = app.state.camera_authority
                    dispatcher = app.state.camera_dispatcher
                    assert authority is not None and dispatcher is not None
                    # Explicit recorder acceptance double; REQUESTED metadata is
                    # not a claim that video evidence bytes have been produced.
                    recorder_calls: list[str] = []
                    accepting = False

                    def accept_recording(request: httpx.Request) -> httpx.Response:
                        assert request.method == "POST" and request.url.path == "/private/start"
                        assert request.headers.get("X-Worker-Signature")
                        recorder_calls.append(request.url.path)
                        return httpx.Response(202 if accepting else 503, json={})

                    recorder = app.state.evidence_dispatcher
                    await recorder.client.aclose()
                    recorder.client = httpx.AsyncClient(
                        transport=httpx.MockTransport(accept_recording),
                        base_url="http://127.0.0.1:1",
                    )
                    for label in ("student", "foreign_admin"):
                        denied = await evidence_request(
                            s,
                            label,
                            "POST",
                            f"/attempts/{attempt_id}/recordings",
                            command.model_dump(mode="json"),
                        )
                        assert denied.status_code in {403, 404}
                    assert not recorder_calls
                    assert not dispatcher.tasks
                    refused = await evidence_request(
                        s,
                        "invigilator",
                        "POST",
                        f"/attempts/{attempt_id}/recordings",
                        command.model_dump(mode="json"),
                    )
                    assert refused.status_code == 503
                    assert not dispatcher.tasks and not authority.jobs
                    accepting = True
                    accepted = await evidence_request(
                        s,
                        "invigilator",
                        "POST",
                        f"/attempts/{attempt_id}/recordings",
                        command.model_dump(mode="json"),
                    )
                    assert accepted.status_code == 200, accepted.text
                    recording = Recording.model_validate(accepted.json())
                    assert recording.state == "REQUESTED" and recording.analysis == "NOT_ANALYZED"
                    job = await asyncio.wait_for(dispatched_job, 5)
                    assert job.token.get_secret_value() not in accepted.text
                    replay = await evidence_request(
                        s,
                        "invigilator",
                        "POST",
                        f"/attempts/{attempt_id}/recordings",
                        command.model_dump(mode="json"),
                    )
                    assert replay.status_code == 200 and len(dispatcher.tasks) == 1
                    assert len(authority.jobs) == 1
                    receive = dispatcher.tasks[recording.id]
                else:
                    recording = await recordings.create(
                        s.sessions["invigilator"], attempt_id, command, uuid4()
                    )
                    for label, grant_id in (("foreign_admin", viewer.id), ("student", student.id)):
                        with pytest.raises(ApiError):
                            await authority.issue(
                                s.sessions[label].session_id, grant_id, recording.id
                            )
                    job = await authority.issue(
                        s.sessions["invigilator"].session_id, viewer.id, recording.id
                    )
                    receive = asyncio.create_task(
                        run_camera_job(f"ws://127.0.0.1:{port}", authority, job)
                    )
                assert job.track_id == camera_publication.sid
                assert await authority.authorize(job)
                claims = jwt.decode(
                    job.token.get_secret_value(),
                    signer.api_secret.get_secret_value(),
                    algorithms=["HS256"],
                )["video"]
                assert claims["canSubscribe"] and not claims["canPublish"]
                assert not claims["roomAdmin"] and not claims["canPublishData"]
                assert claims["canPublishSources"] == []
                root = Path(__file__).resolve().parents[3]
                cap = cv2.VideoCapture(
                    str(
                        root
                        / ".local_ai_staging/sania_surveillance/test_videos/Mobile-detection.mp4"
                    )
                )
                assert cap.isOpened()
                persisted = ()
                try:
                    for index in range(50):
                        assert not receive.done(), (
                            "Worker stopped before observations were persisted"
                        )
                        ok, image = cap.read()
                        assert ok
                        rgb = cv2.cvtColor(cv2.resize(image, (640, 410)), cv2.COLOR_BGR2RGB)
                        video_frame = rtc.VideoFrame(
                            640, 410, rtc.VideoBufferType.RGB24, rgb.tobytes()
                        )
                        camera.capture_frame(video_frame, timestamp_us=index * 100_000)
                        screen.capture_frame(video_frame, timestamp_us=index * 100_000)
                        await asyncio.sleep(0.1)
                        persisted = await observations.list_frames(
                            s.sessions["invigilator"],
                            attempt_id,
                            ObservationQuery(source="camera", worker_only=True),
                        )
                        if len(persisted) >= 2:
                            break
                finally:
                    cap.release()
                assert len(persisted) >= 2
                assert all(frame.status == "NOT_ANALYZED" for frame in persisted)
                assert all(frame.uncertainty == 1 for frame in persisted)
                assert all(not frame.persons and not frame.objects for frame in persisted)
                rows = await observation_request(
                    s,
                    "invigilator",
                    f"/{attempt_id}?worker_only=true&source=camera&latest=true&limit=1",
                )
                assert rows.status_code == 200 and rows.json()[0]["status"] == "NOT_ANALYZED"
                foreign = await observation_request(
                    s, "foreign_admin", f"/{attempt_id}?worker_only=true"
                )
                assert foreign.status_code in {403, 404}
                late = persisted[-1].model_copy(update={"pts": persisted[-1].pts + 10_000_000})
                for label in ("student", "invigilator"):
                    denied = await observation_request(
                        s,
                        label,
                        f"/{attempt_id}/sessions/{job.observation_session_id}/frames",
                        method="POST",
                        body={
                            "session_id": str(job.observation_session_id),
                            "frames": [late.model_dump(mode="json")],
                        },
                    )
                    assert denied.status_code == 403, denied.text
                with pytest.raises(ApiError, match="No qualified camera detector"):
                    await authority.publish(job, late.model_copy(update={"status": "OBSERVED"}))
                # Database ownership cannot be converted into a client stream or
                # moved to a different worker, even with synthetic operator SQL.
                async with async_sessionmaker(s.admin)() as db:
                    with pytest.raises(DBAPIError, match="worker binding is immutable"):
                        async with db.begin():
                            await db.execute(
                                text("UPDATE observation_sessions SET worker_id=NULL WHERE id=:id"),
                                {"id": job.observation_session_id},
                            )
                if dispatch_mode == "recording_stop":
                    stopped = await evidence_request(
                        s,
                        "invigilator",
                        "POST",
                        f"/recordings/{recording.id}/stop",
                        {"command_id": str(uuid4()), "expected_revision": recording.revision},
                    )
                    assert stopped.status_code == 200, stopped.text
                else:
                    await media.revoke(s.sessions["invigilator"], viewer.id, uuid4())
                assert not await authority.authorize(job)
                if dispatch_mode == "recording_stop":
                    with pytest.raises(asyncio.CancelledError):
                        await asyncio.wait_for(receive, 5)
                    assert not dispatched_receipt.done()
                else:
                    receipt = await asyncio.wait_for(receive, 5)
                    if dispatcher is not None:
                        receipt = dispatched_receipt.result()
                    assert receipt.requested_camera_tracks == (camera_publication.sid,)
                    assert screen_publication.sid in receipt.excluded_tracks
                    assert receipt.decoded_camera_frames >= len(persisted)
                if dispatcher is not None:
                    assert not dispatcher.tasks and dispatcher.failed_jobs == 0
                    assert dispatcher.rejected_jobs == 0
                with pytest.raises(ApiError):
                    await authority.publish(job, late)
                assert not authority.jobs
                assert all(entry.grant_id != job.id for entry in leases.pending())
                missing_worker = await control.client.post(
                    f"http://127.0.0.1:{port}/twirp/livekit.RoomService/GetParticipant",
                    headers={
                        "Authorization": "Bearer "
                        + signer.administration(room_id).get_secret_value()
                    },
                    json={"room": str(room_id), "identity": str(job.id)},
                )
                assert missing_worker.status_code == 404
                async with async_sessionmaker(s.admin)() as db:
                    all_frames = (
                        await db.scalars(
                            select(ObservationFrameRow).where(
                                ObservationFrameRow.session_id == job.observation_session_id
                            )
                        )
                    ).all()
                    assert len(all_frames) == len(persisted)
                result = await s.app.state.temporal_repository.evaluate_attempt(
                    s.sessions["invigilator"], attempt_id, TemporalEvaluationRequest()
                )
                assert result.frames_evaluated == len(persisted) and not result.signals
                report = {
                    "status": "PROTECTED_NATIVE_CAMERA_DATABASE_PASSED",
                    "dispatch_mode": dispatch_mode,
                    "automatic_recording_command_dispatch": dispatcher is not None,
                    "recorder_acceptance_is_test_double": dispatcher is not None,
                    "date": "2026-10-28",
                    "stored_unavailable_camera_observations": len(persisted),
                    "public_append_rejected_student_and_staff": True,
                    "foreign_tenant_rejected": True,
                    "student_worker_issue_rejected": True,
                    "worker_binding_immutable": True,
                    "unqualified_positive_rejected": True,
                    "viewer_grant_revocation_stops_worker": dispatch_mode != "recording_stop",
                    "recording_stop_cancels_worker": dispatch_mode == "recording_stop",
                    "recorder_refusal_prevents_dispatch": dispatcher is not None,
                    "late_publication_rejected": True,
                    "durable_removal_acknowledged": True,
                    "screen_and_audio_analysis": False,
                    "subscription_requests_exact_camera_only": True
                    if dispatch_mode != "recording_stop"
                    else None,
                    "transport_receipt_status": "CANCELLED_BY_RECORDING_STOP"
                    if dispatch_mode == "recording_stop"
                    else "COMPLETED",
                    "qualified_detectors_enabled": False,
                    "keycloak_browser_login_tested": False,
                    "recorded_evidence_bytes_tested": False,
                    "complete_application_end_to_end_passed": False,
                }
                report_path = Path(
                    os.environ.get(
                        "NP_TEST_CAMERA_WORKER_REPORT",
                        str(root / "ml/reports/protected-camera-database-v1-20261028.json"),
                    )
                )
                if dispatcher is not None:
                    report_path = report_path.with_stem(report_path.stem + "-" + dispatch_mode)
                report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
                print(json.dumps(report))
            finally:
                if dispatcher is not None:
                    await dispatcher.close()
                if authority is not None:
                    await authority.close()
                if receive is not None:
                    await asyncio.gather(receive, return_exceptions=True)
                await publisher.disconnect()
                stop_guard.set()
                await guard_task
                await control.close()
                temporary.cleanup()

    asyncio.run(scenario())
