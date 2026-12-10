"""Idempotency key processing, request hashing, and replay recovery."""

from __future__ import annotations

import hashlib
import json
from typing import Any, cast

from fastapi import Request, Response
from fastapi.responses import JSONResponse

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.telemetry.repository import TelemetryRepository


def hash_request_payload(method: str, path: str, body: bytes) -> str:
    """Computes deterministic SHA-256 digest of canonical request method, path, and payload."""
    hasher = hashlib.sha256()
    hasher.update(method.upper().encode("utf-8"))
    hasher.update(b":")
    hasher.update(path.encode("utf-8"))
    hasher.update(b":")
    hasher.update(body)
    return hasher.hexdigest()


class IdempotencyHandler:
    """Manages check-and-record lifecycle for mutating HTTP requests bearing Idempotency-Key."""

    def __init__(self, repository: TelemetryRepository) -> None:
        self.repository = repository

    async def handle_or_execute(
        self,
        request: Request,
        current: UserSession,
        call_next: Any,
    ) -> Response:
        idempotency_key = request.headers.get("idempotency-key")
        if not idempotency_key or request.method in {"GET", "HEAD", "OPTIONS"}:
            return cast(Response, await call_next(request))

        # Validate idempotency key format (8 to 128 characters)
        clean_key = idempotency_key.strip()
        if len(clean_key) < 8 or len(clean_key) > 128:
            raise ApiError(
                code="INVALID_IDEMPOTENCY_KEY",
                message="Idempotency-Key header must be between 8 and 128 characters",
                status_code=400,
            )

        body = await request.body()
        req_hash = hash_request_payload(request.method, request.url.path, body)

        # 1. Lookup existing record
        existing = await self.repository.lookup_idempotency(current, clean_key)
        if existing:
            if existing.request_hash != req_hash:
                raise ApiError(
                    code="IDEMPOTENCY_KEY_MISMATCH",
                    message="Idempotency-Key was previously used with a different request payload",
                    status_code=422,
                )
            # Replay stored response
            try:
                content = json.loads(existing.response_body)
            except Exception:
                content = existing.response_body
            return JSONResponse(
                status_code=existing.response_status,
                content=content,
                headers={"X-Cache-Lookup": "HIT-IDEMPOTENT"},
            )

        # 2. Execute new request
        response = await call_next(request)

        # 3. Only cache successful or intentional client error responses (2xx, 4xx except 5xx)
        if response.status_code < 500:
            resp_body_bytes = getattr(response, "body", b"")
            resp_body_str = (
                resp_body_bytes.decode("utf-8", errors="replace")
                if isinstance(resp_body_bytes, bytes)
                else str(resp_body_bytes)
            )
            await self.repository.record_idempotency(
                current=current,
                key=clean_key,
                path=request.url.path,
                request_hash=req_hash,
                status=response.status_code,
                body=resp_body_str,
            )

        return cast(Response, response)
