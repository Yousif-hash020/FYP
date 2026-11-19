"""Video-only authority and persistence guards in disposable PostgreSQL/real SFU."""

import asyncio
import secrets
from typing import cast
from uuid import UUID, uuid4

import httpx
import pytest
import uvicorn
from livekit.protocol import models, rtc
from pydantic import SecretStr
from sqlalchemy import insert, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed
from websockets.typing import Origin

from integration_tests.test_authorization_database import stack
from integration_tests.test_evidence_database import recordable, repository
from integration_tests.test_evidence_database import request as evidence_request
from integration_tests.test_media_database import grant, media_stack
from neuroproctor.common.config import Settings
from neuroproctor.modules.evidence.dispatch import EvidenceDispatcher
from neuroproctor.modules.evidence.models import RecordingCreate, RecordingRow, SegmentRow
from neuroproctor.modules.media.repository import SQLMediaRepository


def test_video_recording_accepts_video_and_rejects_audio_api_and_database_inserts() -> None:
    async def scenario() -> None:
        async with stack() as s:
            _, attempt, _ = await recordable(s)
            repo = repository(s)
            s.app.state.evidence_repository = repo
            s.app.state.evidence_dispatcher = EvidenceDispatcher(
                Settings(
                    _env_file=None,
                    environment="test",
                    evidence_worker_url="http://127.0.0.1:1",
                    evidence_worker_secret=SecretStr(secrets.token_urlsafe(32)),
                ),
                repo.sealer,
                repo.access,
            )
            valid = await repo.create(
                s.sessions["invigilator"],
                UUID(str(attempt["id"])),
                RecordingCreate(command_id=uuid4(), policy_version=1, source="camera"),
                uuid4(),
            )
            assert valid.source == "camera" and valid.segment_count == 0
            for source in ("microphone", "screen_share_audio", "audio"):
                denied = await evidence_request(
                    s,
                    "invigilator",
                    "POST",
                    f"/attempts/{attempt['id']}/recordings",
                    {"command_id": str(uuid4()), "policy_version": 1, "source": source},
                )
                assert denied.status_code == 422
            async with async_sessionmaker(s.admin)() as db:
                original = await db.get(RecordingRow, valid.id)
                assert original is not None
                values = {
                    column.name: getattr(original, column.name)
                    for column in original.__table__.columns
                }
            values.update(id=uuid4(), command_id=uuid4(), source="microphone")
            for statement in (
                insert(RecordingRow).values(**values),
                insert(SegmentRow).values(
                    id=uuid4(),
                    institution_id=s.tenant,
                    recording_id=valid.id,
                    manifest={"source": "camera", "media_type": "audio/webm"},
                    signature="0" * 64,
                ),
            ):
                with pytest.raises(DBAPIError) as error:
                    async with s.runtime.begin() as db:
                        await db.execute(
                            text("SELECT set_config('np.institution_id', :tenant, true)"),
                            {"tenant": str(s.tenant)},
                        )
                        await db.execute(statement)
                assert getattr(error.value.orig, "sqlstate", None) == "P0001"
            reread = await repo.read(s.sessions["invigilator"], valid.id, uuid4())
            assert reread.segment_count == 0 and reread.source == "camera"
            foreign = await evidence_request(s, "foreign_admin", "GET", f"/recordings/{valid.id}")
            assert foreign.status_code in {403, 404}

    asyncio.run(scenario())


def test_actual_signaling_accepts_video_then_terminates_audio_mislabeled_camera() -> None:
    async def scenario() -> None:
        async with media_stack() as s:
            _, attempt, device = await recordable(s)
            issued = await grant(s, attempt, device)
            assert issued["allowed_sources"] == ["camera", "screen_share"]
            repo = cast(SQLMediaRepository, s.app.state.media_repository)
            grant_id = UUID(str(issued["id"]))
            room, _, _ = await repo.connect(s.sessions["student"], grant_id)
            server = uvicorn.Server(
                uvicorn.Config(
                    s.app, host="127.0.0.1", port=8024, access_log=False, log_level="error"
                )
            )
            serving = asyncio.create_task(server.serve())
            try:
                async with asyncio.timeout(10):
                    while not server.started:
                        await asyncio.sleep(0.05)
                async with connect(
                    f"ws://127.0.0.1:8024/api/v1/media/grants/{grant_id}/rtc?protocol=15&auto_subscribe=0",
                    origin=Origin("http://localhost:5173"),
                    additional_headers={"Cookie": f"np_session={s.sessions['student'].session_id}"},
                    proxy=None,
                    max_size=65536,
                ) as socket:
                    joined = await asyncio.wait_for(socket.recv(), timeout=5)
                    assert isinstance(joined, bytes)
                    assert rtc.SignalResponse.FromString(joined).join.participant.identity == str(
                        grant_id
                    )
                    await socket.send(
                        rtc.SignalRequest(
                            add_track=rtc.AddTrackRequest(
                                cid="synthetic-video-reservation",
                                type=models.VIDEO,
                                source=models.CAMERA,
                            )
                        ).SerializeToString()
                    )
                    async with asyncio.timeout(5):
                        while True:
                            message = await socket.recv()
                            assert isinstance(message, bytes)
                            response = rtc.SignalResponse.FromString(message)
                            if response.WhichOneof("message") == "track_published":
                                assert response.track_published.track.type == models.VIDEO
                                break
                    await socket.send(
                        rtc.SignalRequest(
                            add_track=rtc.AddTrackRequest(
                                cid="synthetic-prohibited-audio",
                                type=models.AUDIO,
                                source=models.CAMERA,
                            )
                        ).SerializeToString()
                    )
                    async with asyncio.timeout(5):
                        with pytest.raises(ConnectionClosed):
                            while True:
                                await socket.recv()
                async with httpx.AsyncClient(timeout=3, trust_env=False) as client:
                    async with asyncio.timeout(5):
                        while True:
                            result = await client.post(
                                "http://127.0.0.1:7880/twirp/livekit.RoomService/GetParticipant",
                                headers={
                                    "Authorization": "Bearer "
                                    + repo.signer.administration(room).get_secret_value()
                                },
                                json={"room": str(room), "identity": str(grant_id)},
                            )
                            if result.status_code == 404:
                                break
                            assert result.status_code == 200
                            await asyncio.sleep(0.05)
            finally:
                server.should_exit = True
                await asyncio.wait_for(serving, timeout=15)

    asyncio.run(scenario())
