"""Real PostgreSQL authority checks; SFU HTTP metadata is an explicit test double.

No RTC transport, model inference, accuracy, recording bytes or browser/OIDC
claim is derived from these checks. The separate native test covers real RTC.
"""

import asyncio
import json
import tempfile
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import SecretStr

from integration_tests.test_authorization_database import stack
from integration_tests.test_evidence_database import recordable
from integration_tests.test_evidence_database import repository as evidence_repository
from integration_tests.test_observation_database import request as observation_request
from neuroproctor.common.errors import ApiError
from neuroproctor.modules.attempts.media_access import SQLAttemptMediaAccess
from neuroproctor.modules.directory.eligibility import SQLDirectoryEligibility
from neuroproctor.modules.evidence.models import RecordingCreate
from neuroproctor.modules.exams.attempt_access import SQLAttemptExamAccess
from neuroproctor.modules.media.contracts import MediaGrantRequest
from neuroproctor.modules.media.control import LiveKitControl
from neuroproctor.modules.media.guard import MediaGuard, MediaLeaseStore
from neuroproctor.modules.media.repository import SQLMediaRepository
from neuroproctor.modules.media.tokens import LiveKitSigner
from neuroproctor.modules.observations.camera_authority import CameraAuthority
from neuroproctor.modules.observations.contracts import FrameObservation, ObservationQuery


@pytest.mark.parametrize("revocation", ["parent_disconnect", "viewer_revoke", "owner_logout"])
def test_protected_camera_authority_current_permissions_and_storage(revocation: str) -> None:
    async def scenario() -> None:
        async with stack() as s:
            _, attempt, device = await recordable(s)
            attempt_id = UUID(str(attempt["id"]))
            assert isinstance(attempt["lease_generation"], int)
            observations = s.app.state.observation_repository
            media = SQLMediaRepository(
                s.app.state.authorization_repository,
                SQLAttemptMediaAccess(SQLAttemptExamAccess(), SQLDirectoryEligibility()),
                LiveKitSigner("fixture-key", SecretStr("fixture-private-signing-key-value-32")),
            )
            recordings = evidence_repository(s)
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
            room, _, expires = await media.connect(s.sessions["student"], student.id)
            assert await media.camera_viewer(s.sessions["invigilator"], attempt_id) == viewer.id
            for label in ("student", "foreign_admin"):
                with pytest.raises(ApiError):
                    await media.camera_viewer(s.sessions[label], attempt_id)
            new_session = s.sessions["invigilator"].model_copy(update={"session_id": uuid4().hex})
            with pytest.raises(ApiError):
                await media.camera_viewer(new_session, attempt_id)
            recording = await recordings.create(
                s.sessions["invigilator"],
                attempt_id,
                RecordingCreate(command_id=uuid4(), policy_version=1, source="camera"),
                uuid4(),
            )

            def fixture_sfu(request: httpx.Request) -> httpx.Response:
                if request.url.path.endswith("GetParticipant"):
                    identity = json.loads(request.content)["identity"]
                    assert identity == str(student.id)
                    return httpx.Response(
                        200,
                        json={
                            "identity": identity,
                            "tracks": [
                                {"sid": "TR_fixtureCamera", "source": "CAMERA", "type": "VIDEO"},
                                {
                                    "sid": "TR_fixtureScreen",
                                    "source": "SCREEN_SHARE",
                                    "type": "VIDEO",
                                },
                            ],
                        },
                    )
                return httpx.Response(200, json={})

            control = LiveKitControl("http://127.0.0.1:17880", media.signer)
            await control.client.aclose()
            control.client = httpx.AsyncClient(transport=httpx.MockTransport(fixture_sfu))
            with tempfile.TemporaryDirectory(prefix="np-camera-authority-sql-") as directory:
                leases = MediaLeaseStore(Path(directory) / "guard.sqlite")
                leases.initialize()
                guard = MediaGuard(leases, control)
                assert await guard.step()
                leases.admit(student.id, room, expires)
                authority = CameraAuthority(
                    s.app.state.identity_service, media, control, leases, recordings, observations
                )
                try:
                    with pytest.raises(ApiError):
                        await authority.issue(
                            s.sessions["student"].session_id, student.id, recording.id
                        )
                    with pytest.raises(ApiError):
                        await authority.issue(
                            s.sessions["foreign_admin"].session_id, viewer.id, recording.id
                        )
                    job = await authority.issue(
                        s.sessions["invigilator"].session_id, viewer.id, recording.id
                    )
                    assert job.track_id == "TR_fixtureCamera" and await authority.authorize(job)
                    frame = FrameObservation(
                        pts=0,
                        timebase_num=1,
                        timebase_den=1000,
                        segment_id=uuid4(),
                        frame_sha256="a" * 64,
                        person_count=0,
                        uncertainty=1,
                        status="NOT_ANALYZED",
                        capabilities={"phone": "NOT_ANALYZED"},
                    )
                    await authority.publish(job, frame)
                    for label in ("student", "invigilator"):
                        denied = await observation_request(
                            s,
                            label,
                            f"/{attempt_id}/sessions/{job.observation_session_id}/frames",
                            method="POST",
                            body={
                                "session_id": str(job.observation_session_id),
                                "frames": [
                                    frame.model_copy(update={"pts": 1}).model_dump(mode="json")
                                ],
                            },
                        )
                        assert denied.status_code == 403, denied.text
                    with pytest.raises(ApiError, match="No qualified camera detector"):
                        await authority.publish(
                            job, frame.model_copy(update={"status": "OBSERVED"})
                        )
                    # Concurrent same-PTS writers must produce one immutable receipt.
                    outcomes = await asyncio.gather(
                        authority.publish(job, frame.model_copy(update={"pts": 1})),
                        authority.publish(job, frame.model_copy(update={"pts": 1})),
                        return_exceptions=True,
                    )
                    assert sum(outcome is None for outcome in outcomes) == 1
                    failures = [outcome for outcome in outcomes if isinstance(outcome, ApiError)]
                    assert len(failures) == 1 and failures[0].code == "PTS_NOT_MONOTONIC"
                    if revocation == "parent_disconnect":
                        leases.request(student.id)
                    elif revocation == "viewer_revoke":
                        await media.revoke(s.sessions["invigilator"], viewer.id, uuid4())
                    else:
                        await s.app.state.identity_service.logout(
                            s.sessions["invigilator"].session_id
                        )
                    assert not await authority.authorize(job)
                    with pytest.raises(ApiError):
                        await authority.publish(job, frame.model_copy(update={"pts": 2}))
                    await authority.release(job)
                    assert not authority.jobs
                    # Test-only direct owner query: logout still forbids public
                    # HTTP requests; a retained UserSession is not a login token.
                    stored = await observations.list_frames(
                        s.sessions["student"], attempt_id, ObservationQuery(worker_only=True)
                    )
                    assert [receipt.pts for receipt in stored] == [0, 1]
                    assert all(receipt.status == "NOT_ANALYZED" for receipt in stored)
                    leases.request(student.id)
                    assert await guard.step() and leases.pending() == []
                finally:
                    await authority.close()
                    await control.close()

    asyncio.run(scenario())
