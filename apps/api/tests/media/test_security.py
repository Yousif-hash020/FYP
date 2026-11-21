import asyncio
import json
import secrets
from pathlib import Path
from typing import cast
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError
from starlette.websockets import WebSocketDisconnect

from neuroproctor.common.config import Settings
from neuroproctor.common.errors import ApiError
from neuroproctor.main import create_app
from neuroproctor.modules.identity.service import IdentityService
from neuroproctor.modules.media.control import LiveKitControl
from neuroproctor.modules.media.guard import MediaLeaseStore
from neuroproctor.modules.media.repository import SQLMediaRepository
from neuroproctor.modules.media.signaling import (
    SIGNAL_LIMIT,
    SignalingGateway,
    parameters,
    sanitize_response,
)


@pytest.mark.parametrize(
    "query",
    [
        [("access_token", "not-allowed")],
        [("metadata", "private")],
        [("room", "other")],
        [("url", "http://other.invalid")],
        [("join_request", "compressed-blob")],
        [("protocol", "15"), ("protocol", "16")],
        [("protocol", "999999")],
        [("protocol", "１５")],
        [("version", "x" * 65)],
        [("use_json", "0")],
    ],
)
def test_signal_query_has_no_bearer_or_client_authority(query: list[tuple[str, str]]) -> None:
    with pytest.raises(ApiError) as err:
        parameters(query)
    assert err.value.code == "MEDIA_SIGNAL_INVALID"


def test_signal_query_preserves_allowlisted_protocol_only() -> None:
    assert parameters([]) == "protocol=15"
    value = parameters(
        [
            ("sdk", "js"),
            ("auto_subscribe", "1"),
            ("reconnect", "1"),
            ("sid", "PA_synthetic"),
            ("version", "2.18.0"),
        ]
    )
    assert "access_token" not in value and "protocol=15" in value


def test_response_cannot_expose_refresh_or_move_rooms() -> None:
    room, participant = uuid4(), uuid4()
    for field in ("refreshToken", "refresh_token"):
        value = sanitize_response(json.dumps({field: "private-sfu-bearer"}), room, participant)
        assert "private-sfu-bearer" not in value
    for field in ("roomMoved", "room_moved"):
        with pytest.raises(ApiError):
            sanitize_response(json.dumps({field: {"token": "private"}}), room, participant)
    valid = {"join": {"room": {"name": str(room)}, "participant": {"identity": str(participant)}}}
    assert json.loads(sanitize_response(json.dumps(valid), room, participant)) == valid
    invalid_payloads: list[object] = [[], {"join": {}}, {"join": {"room": {"name": str(uuid4())}}}]
    for bad in invalid_payloads:
        with pytest.raises(ApiError):
            sanitize_response(json.dumps(bad), room, participant)
    with pytest.raises(ApiError):
        sanitize_response(" " * (SIGNAL_LIMIT + 1), room, participant)
    with pytest.raises(ApiError) as err:
        sanitize_response(json.dumps({"unreviewedBearerField": "private"}), room, participant)
    assert err.value.code == "MEDIA_SIGNAL_INVALID"


@pytest.mark.parametrize(
    "target",
    [
        "http://user:secret@localhost:7880",
        "https://localhost/path",
        "file:///tmp/sfu",
        "http://localhost?access_token=x",
        "http://localhost#fragment",
        "ws://localhost:7880",
    ],
)
def test_sfu_target_is_operator_fixed_origin(target: str, tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="fixed HTTP origin"):
        Settings(
            environment="test",
            media_enabled=True,
            livekit_url=target,
            livekit_api_key="synthetic",
            livekit_api_secret=SecretStr(secrets.token_urlsafe(32)),
            media_guard_path=str(tmp_path / "cleanup.sqlite"),
        )


@pytest.mark.parametrize("journal", ["cleanup.sqlite", "relative/cleanup.sqlite", "wrong.txt"])
def test_media_guard_requires_absolute_private_journal(journal: str) -> None:
    with pytest.raises(ValidationError, match="absolute private SQLite"):
        Settings(
            environment="test",
            media_enabled=True,
            media_guard_path=journal,
            livekit_url="http://127.0.0.1:7880",
            livekit_api_key="synthetic",
            livekit_api_secret=SecretStr(secrets.token_urlsafe(32)),
        )


def test_enabled_media_config_has_fixed_target_and_journal(tmp_path: Path) -> None:
    settings = Settings(
        environment="test",
        media_enabled=True,
        media_guard_path=str(tmp_path / "cleanup.sqlite"),
        livekit_url="http://127.0.0.1:7880",
        livekit_api_key="synthetic",
        livekit_api_secret=SecretStr(secrets.token_urlsafe(32)),
    )
    assert settings.media_enabled and settings.livekit_url == "http://127.0.0.1:7880"


def test_invalid_startup_config_never_formats_signing_credentials(tmp_path: Path) -> None:
    key = secrets.token_urlsafe(32)
    with pytest.raises(ValidationError) as err:
        Settings(
            environment="test",
            media_enabled=True,
            media_guard_path=str(tmp_path / "cleanup.sqlite"),
            livekit_url="file:///invalid",
            livekit_api_key="synthetic",
            livekit_api_secret=SecretStr(key),
        )
    assert key not in str(err.value) and "input_value=" not in str(err.value)


def test_disabled_media_needs_no_credentials_enabled_media_fails_without_them() -> None:
    assert Settings(environment="test").media_enabled is False
    with pytest.raises(ValidationError):
        Settings(environment="test", media_enabled=True)


def test_all_media_routes_require_session_and_never_expose_jwt_schema() -> None:
    app = create_app(Settings(environment="test", oidc_issuer="https://synthetic.invalid"))
    client = TestClient(app, raise_server_exceptions=False)
    schema = app.openapi()
    paths = {
        path: values
        for path, values in schema["paths"].items()
        if path.startswith("/api/v1/media/attempts") or path.startswith("/api/v1/media/grants")
    }
    assert len(paths) == 3 and sum(len(values) for values in paths.values()) == 4
    for path, methods in paths.items():
        target = path.replace("{grant_id}", str(uuid4())).replace("{attempt_id}", str(uuid4()))
        for method in methods:
            result = client.request(
                method, target, json={"command_id": str(uuid4()), "purpose": "invigilator"}
            )
            assert result.status_code == 401
            assert result.json()["code"] == "AUTHENTICATION_REQUIRED"
    fields = schema["components"]["schemas"]["MediaGrant"]["properties"]
    assert "access_token" not in fields and "room_id" not in fields and "session_id" not in fields
    assert fields["coverage"]["const"] == "NOT_ANALYZED"
    assert schema["components"]["schemas"]["MediaGrantRequest"]["additionalProperties"] is False
    # Existing authorization DTO names and generated consumers remain stable.
    assert "GrantRequest" in schema["components"]["schemas"]


def test_websocket_rejects_missing_cookie_or_origin_before_upgrade() -> None:
    client = TestClient(create_app(Settings(environment="test")))
    target = f"/api/v1/media/grants/{uuid4()}/rtc"
    for headers in (
        {},
        {"origin": "https://other.invalid", "cookie": "np_session=synthetic"},
        {"cookie": "np_session=synthetic"},
    ):
        with (
            pytest.raises(WebSocketDisconnect) as err,
            client.websocket_connect(target, headers=headers),
        ):
            pytest.fail("Unauthenticated WebSocket upgraded")
        assert err.value.code == 1008


def test_connection_admission_is_bounded_and_duplicate_safe() -> None:
    async def exercise() -> None:
        gateway = SignalingGateway(
            "http://localhost:7880",
            cast(SQLMediaRepository, None),
            cast(LiveKitControl, None),
            cast(IdentityService, None),
            cast(MediaLeaseStore, None),
        )
        grant = uuid4()
        async with gateway.slot(grant):
            with pytest.raises(ApiError):
                async with gateway.slot(grant):
                    pytest.fail("Concurrent duplicate admitted")
        async with gateway.slot(grant):
            pass
        gateway._connected = {uuid4() for _ in range(64)}
        with pytest.raises(ApiError):
            async with gateway.slot(uuid4()):
                pytest.fail("Connection cap exceeded")

    asyncio.run(exercise())
