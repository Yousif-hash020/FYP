"""Trusted SFU metadata boundaries and private subscriber privileges."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx
import jwt
import pytest
from pydantic import SecretStr

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.media.control import LiveKitControl
from neuroproctor.modules.media.guard import MediaLeaseStore
from neuroproctor.modules.media.tokens import LiveKitSigner


@pytest.mark.anyio
@pytest.mark.parametrize(
    "condition", ["camera", "screen", "audio", "muted", "wrong_identity", "large"]
)
async def test_camera_resolution_requires_bounded_exact_sfu_publication(condition: str) -> None:
    participant, room = uuid4(), uuid4()
    signer = LiveKitSigner("fixture-key", SecretStr("fixture-private-signing-key-value-32"))
    track: dict[str, object] = {"sid": "TR_fixtureCamera", "source": "CAMERA", "type": "VIDEO"}
    if condition == "screen":
        track["source"] = "SCREEN_SHARE"
    if condition == "audio":
        track["type"] = "AUDIO"
    if condition == "muted":
        track["muted"] = True
    payload = {
        "identity": str(uuid4() if condition == "wrong_identity" else participant),
        "tracks": [track],
    }

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/GetParticipant")
        if condition == "large":
            return httpx.Response(200, content=b" " * 32_769)
        return httpx.Response(200, json=payload)

    control = LiveKitControl("http://127.0.0.1:17880", signer)
    await control.client.aclose()
    control.client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    try:
        if condition == "camera":
            assert await control.camera_track(room, participant) == "TR_fixtureCamera"
        else:
            with pytest.raises(ApiError) as error:
                await control.camera_track(room, participant)
            assert error.value.code == "CAMERA_TRACK_UNAVAILABLE"
    finally:
        await control.close()


def test_camera_worker_token_is_subscribe_only_and_short_lived() -> None:
    signer = LiveKitSigner("fixture-key", SecretStr("fixture-private-signing-key-value-32"))
    room, worker = uuid4(), uuid4()
    value = signer.camera_worker(room, worker, datetime.now(UTC) + timedelta(seconds=20))
    claims = jwt.decode(
        value.get_secret_value(), signer.api_secret.get_secret_value(), algorithms=["HS256"]
    )
    assert claims["sub"] == str(worker)
    video = claims["video"]
    assert video["room"] == str(room) and video["canSubscribe"]
    assert not any(
        video[name] for name in ("canPublish", "roomAdmin", "roomRecord", "canPublishData")
    )
    for seconds in (-1, 31):
        with pytest.raises(ValueError):
            signer.camera_worker(room, worker, datetime.now(UTC) + timedelta(seconds=seconds))


def test_dependent_worker_requires_current_durable_publisher_connection(tmp_path: Path) -> None:
    store = MediaLeaseStore(tmp_path / "guard.sqlite")
    store.initialize()
    store.tick()
    grant, room = uuid4(), uuid4()
    with pytest.raises(ApiError):
        store.require_active(grant, room)
    store.admit(grant, room, datetime.now(UTC) + timedelta(seconds=20))
    store.require_active(grant, room)
    with pytest.raises(ApiError):
        store.require_active(grant, uuid4())
    store.request(grant)
    with pytest.raises(ApiError):
        store.require_active(grant, room)
