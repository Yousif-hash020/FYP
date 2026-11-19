"""Tests for request payload hashing and durable idempotency replay handling."""

import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from fastapi import Request, Response
from fastapi.responses import JSONResponse

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.telemetry.idempotency import (
    IdempotencyHandler,
    hash_request_payload,
)
from neuroproctor.modules.telemetry.models import IdempotencyRecord


class InMemoryTelemetryRepository:
    def __init__(self, institution_id: uuid.UUID | None = None) -> None:
        self.institution_id = institution_id or uuid.uuid4()
        self.records: dict[tuple[uuid.UUID, str], IdempotencyRecord] = {}

    async def lookup_idempotency(self, current: UserSession, key: str) -> IdempotencyRecord | None:
        return self.records.get((self.institution_id, key))

    async def record_idempotency(
        self,
        current: UserSession,
        key: str,
        path: str,
        request_hash: str,
        status: int,
        body: str,
        ttl_seconds: int = 86400,
    ) -> IdempotencyRecord:
        now = datetime.now(UTC)
        rec = IdempotencyRecord(
            id=uuid.uuid4(),
            institution_id=self.institution_id,
            idempotency_key=key,
            request_path=path,
            request_hash=request_hash,
            response_status=status,
            response_body=body,
            created_at=now,
            expires_at=now + timedelta(seconds=ttl_seconds),
        )
        self.records[(self.institution_id, key)] = rec
        return rec


def create_user_session() -> UserSession:
    actor_id = uuid.uuid4()
    return UserSession(
        session_id=f"sess_{actor_id}",
        csrf_token="csrf-token-123",  # noqa: S106 -- synthetic test value, never a credential
        issuer="https://auth.neuroproctor.test",
        subject=str(actor_id),
        display_name="Test Student",
        email="test@neuroproctor.test",
        authenticated_at=1700000000,
        expires_at=2000000000,
    )


def test_request_payload_hashing_is_deterministic() -> None:
    hash1 = hash_request_payload("POST", "/api/v1/attempts", b'{"exam_id":"123"}')
    hash2 = hash_request_payload("POST", "/api/v1/attempts", b'{"exam_id":"123"}')
    hash3 = hash_request_payload("POST", "/api/v1/attempts", b'{"exam_id":"456"}')

    assert hash1 == hash2
    assert hash1 != hash3
    assert len(hash1) == 64


@pytest.mark.anyio
async def test_idempotency_handler_executes_and_replays() -> None:
    repo = InMemoryTelemetryRepository()
    handler = IdempotencyHandler(repo)  # type: ignore[arg-type]
    user = create_user_session()

    call_count = 0

    async def mock_call_next(req: Request) -> Response:
        nonlocal call_count
        call_count += 1
        return JSONResponse(status_code=201, content={"status": "created", "id": "obj-123"})

    mock_request = AsyncMock(spec=Request)
    mock_request.method = "POST"
    mock_request.url.path = "/api/v1/attempts"
    mock_request.headers = {"idempotency-key": "key-unique-token-12345"}
    mock_request.body = AsyncMock(return_value=b'{"action":"start"}')

    # First call: executes action
    resp1 = await handler.handle_or_execute(mock_request, user, mock_call_next)
    assert resp1.status_code == 201
    assert call_count == 1

    # Second call with same idempotency key and payload: replays from cache without
    # executing call_next
    resp2 = await handler.handle_or_execute(mock_request, user, mock_call_next)
    assert resp2.status_code == 201
    assert resp2.headers.get("x-cache-lookup") == "HIT-IDEMPOTENT"
    assert call_count == 1  # Not executed again!


@pytest.mark.anyio
async def test_idempotency_handler_rejects_payload_mismatch() -> None:
    repo = InMemoryTelemetryRepository()
    handler = IdempotencyHandler(repo)  # type: ignore[arg-type]
    user = create_user_session()

    mock_request = AsyncMock(spec=Request)
    mock_request.method = "POST"
    mock_request.url.path = "/api/v1/attempts"
    mock_request.headers = {"idempotency-key": "reused-key-12345678"}
    mock_request.body = AsyncMock(return_value=b'{"param":"A"}')

    async def mock_call_next(req: Request) -> Response:
        return JSONResponse(status_code=200, content={"ok": True})

    # Initial call
    await handler.handle_or_execute(mock_request, user, mock_call_next)

    # Subsequent call with same key but DIFFERENT body: raises 422
    mock_request_diff = AsyncMock(spec=Request)
    mock_request_diff.method = "POST"
    mock_request_diff.url.path = "/api/v1/attempts"
    mock_request_diff.headers = {"idempotency-key": "reused-key-12345678"}
    mock_request_diff.body = AsyncMock(return_value=b'{"param":"DIFFERENT"}')

    with pytest.raises(ApiError) as exc_info:
        await handler.handle_or_execute(mock_request_diff, user, mock_call_next)
    assert exc_info.value.code == "IDEMPOTENCY_KEY_MISMATCH"
    assert exc_info.value.status_code == 422


@pytest.mark.anyio
async def test_idempotency_handler_rejects_short_key() -> None:
    repo = InMemoryTelemetryRepository()
    handler = IdempotencyHandler(repo)  # type: ignore[arg-type]
    user = create_user_session()

    mock_request = AsyncMock(spec=Request)
    mock_request.method = "POST"
    mock_request.headers = {"idempotency-key": "short"}  # < 8 chars

    with pytest.raises(ApiError) as exc_info:
        await handler.handle_or_execute(mock_request, user, AsyncMock())
    assert exc_info.value.code == "INVALID_IDEMPOTENCY_KEY"
    assert exc_info.value.status_code == 400
