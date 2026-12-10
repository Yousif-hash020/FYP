"""Isolated fail-closed AI gateway. No media retrieval or model execution yet.

Construct with owning scope/registry ports. No default permissive principal,
in-memory production registry, public API mount, model download or fake detection.
"""

import asyncio
import hashlib
import hmac
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal, Protocol
from uuid import UUID

from fastapi import FastAPI, Request
from pydantic import SecretStr, ValidationError
from starlette.responses import JSONResponse

from neuroproctor.common.body_limit import RequestBodyLimitMiddleware
from neuroproctor.modules.analysis.contracts import AnalysisRequest, NotAnalyzed


@dataclass(frozen=True)
class ServicePrincipal:
    name: str
    secret: SecretStr = field(repr=False)
    institutions: frozenset[UUID]


class ScopeAuthority(Protocol):
    async def authorize(self, principal: ServicePrincipal, work: AnalysisRequest) -> bool:
        """Recheck current attempt/policy/source and every segment/digest binding."""
        ...


class AcceptedModelCatalog(Protocol):
    async def accepted_revision(self, work: AnalysisRequest) -> UUID | None:
        """Return only a currently accepted exact task/tenant/revision, never experimental."""
        ...


@dataclass(frozen=True)
class GatewaySettings:
    environment: Literal["development", "test", "staging", "production"] = "development"
    test_mode: bool = False
    concurrency: int = 2
    queue_capacity: int = 4
    timeout_seconds: float = 2.0
    requests_per_minute: int = 60
    replay_capacity: int = 4096

    def __post_init__(self) -> None:
        if self.environment not in {"development", "test", "staging", "production"}:
            raise ValueError("Unknown AI gateway environment")
        if self.test_mode and self.environment != "test":
            raise ValueError("TEST_MODE is restricted to the explicit test environment")
        if not (
            1 <= self.concurrency <= 4
            and 0 <= self.queue_capacity <= 16
            and 0 < self.timeout_seconds <= 10
            and 1 <= self.requests_per_minute <= 120
            and 1 <= self.replay_capacity <= 4096
        ):
            raise ValueError("AI gateway limits are outside the supported local budget")


def sign(secret: SecretStr, principal: str, timestamp: str, nonce: str, body: bytes) -> str:
    message = "\n".join(
        ("POST", "/private/analyze", principal, timestamp, nonce, hashlib.sha256(body).hexdigest())
    )
    return hmac.new(
        secret.get_secret_value().encode(), message.encode(), hashlib.sha256
    ).hexdigest()


def create_analysis_app(
    settings: GatewaySettings,
    principals: tuple[ServicePrincipal, ...],
    authority: ScopeAuthority,
    catalog: AcceptedModelCatalog,
    *,
    clock: Callable[[], float] = time.time,
) -> FastAPI:
    if not principals or len(principals) > 64:
        raise ValueError("Configure between one and 64 service principals")
    accounts = {p.name: p for p in principals}
    if len(accounts) != len(principals) or any(
        re.fullmatch(r"[a-z0-9_-]{1,64}", p.name) is None
        or len(p.secret.get_secret_value().encode()) < 32
        or not p.institutions
        or len(p.institutions) > 64
        for p in principals
    ):
        raise ValueError("Invalid service principal configuration")
    app = FastAPI(title="NeuroProctor private AI contract gateway", docs_url=None, redoc_url=None)
    app.add_middleware(RequestBodyLimitMiddleware, max_bytes=32_768)
    seen: dict[tuple[str, str], float] = {}
    rates: dict[tuple[str, UUID], tuple[int, int]] = {}
    slots = asyncio.Semaphore(settings.concurrency)
    outstanding = 0

    def denied(code: str, status: int) -> JSONResponse:
        return JSONResponse(
            {"code": code}, status_code=status, headers={"Cache-Control": "no-store"}
        )

    @app.get("/health/live", include_in_schema=False)
    async def live() -> dict[str, str]:
        return {"status": "AI_CONTRACT_ONLY", "models": "NO_RUNTIME_CONFIGURED"}

    @app.post(
        "/private/analyze",
        response_model=NotAnalyzed,
        openapi_extra={
            "requestBody": {
                "required": True,
                "content": {
                    "application/json": {"schema": {"$ref": "#/components/schemas/AnalysisRequest"}}
                },
            }
        },
    )
    async def analyze(request: Request) -> JSONResponse:
        nonlocal outstanding
        body = await request.body()
        name = request.headers.get("x-ai-principal", "")
        timestamp = request.headers.get("x-ai-time", "")
        nonce = request.headers.get("x-ai-nonce", "")
        signature = request.headers.get("x-ai-signature", "")
        principal = accounts.get(name)
        now = clock()
        if (
            principal is None
            or re.fullmatch(r"[0-9]{10}", timestamp) is None
            or abs(now - int(timestamp)) > 10
            or re.fullmatch(r"[0-9a-f]{32}", nonce) is None
            or re.fullmatch(r"[0-9a-f]{64}", signature) is None
            or not hmac.compare_digest(
                sign(principal.secret, name, timestamp, nonce, body), signature
            )
        ):
            return denied("SERVICE_AUTHENTICATION_REQUIRED", 401)
        expired = [key for key, expires in seen.items() if expires <= now]
        for key in expired:
            del seen[key]
        # Request ID and transport nonce are both single-use for the service account.
        try:
            work = AnalysisRequest.model_validate_json(body)
        except ValidationError:
            return denied("ANALYSIS_SCHEMA_INVALID", 422)
        nonce_key, request_key = (name, nonce), (name, str(work.request_id))
        if nonce_key in seen or request_key in seen:
            return denied("ANALYSIS_REPLAY_REJECTED", 409)
        if len(seen) + 2 > settings.replay_capacity:
            return denied("ANALYSIS_BACKPRESSURE", 429)
        seen[nonce_key] = seen[request_key] = now + 30
        if work.institution_id not in principal.institutions:
            return denied("ANALYSIS_SCOPE_DENIED", 403)
        remaining = work.deadline.timestamp() - now
        if not 0 < remaining <= 10 or work.captured_at.timestamp() > now + 1:
            return denied("ANALYSIS_DEADLINE_INVALID", 422)
        minute = int(now) // 60
        rate_key = (name, work.institution_id)
        window, count = rates.get(rate_key, (minute, 0))
        count = count if window == minute else 0
        if count >= settings.requests_per_minute:
            return denied("ANALYSIS_RATE_LIMITED", 429)
        rates[rate_key] = (minute, count + 1)
        if outstanding >= settings.concurrency + settings.queue_capacity:
            return denied("ANALYSIS_BACKPRESSURE", 429)
        outstanding += 1
        try:
            async with asyncio.timeout(min(settings.timeout_seconds, remaining)):
                async with slots:
                    if not await authority.authorize(principal, work):
                        return denied("ANALYSIS_SCOPE_DENIED", 403)
                    accepted = await catalog.accepted_revision(work)
                    if accepted is not None and (
                        work.model_revision is not None and accepted != work.model_revision
                    ):
                        return denied("ANALYSIS_MODEL_BINDING_INVALID", 503)
                    # Even an accepted registry entry cannot imply an installed runtime.
                    result = NotAnalyzed(
                        request_id=work.request_id,
                        institution_id=work.institution_id,
                        attempt_id=work.attempt_id,
                        recording_id=work.recording_id,
                        task=work.task,
                        source=work.source,
                        model_revision=accepted,
                        reason="MODEL_NOT_CONFIGURED"
                        if accepted is None
                        else "MODEL_RUNTIME_UNAVAILABLE",
                        captured_at=datetime.fromtimestamp(work.captured_at.timestamp(), UTC),
                        frames=work.frames,
                    )
                    return JSONResponse(
                        result.model_dump(mode="json"), headers={"Cache-Control": "no-store"}
                    )
        except TimeoutError:
            return denied("ANALYSIS_TIMEOUT", 504)
        except Exception:
            # Do not leak port exceptions, service credentials or private artifact paths.
            return denied("ANALYSIS_UNAVAILABLE", 503)
        finally:
            outstanding -= 1

    # Authenticate raw bytes before model parsing while retaining a typed OpenAPI body.
    document = app.openapi()
    request_schema = AnalysisRequest.model_json_schema(ref_template="#/components/schemas/{model}")
    definitions = request_schema.pop("$defs", {})
    document["components"]["schemas"].update(definitions)
    document["components"]["schemas"]["AnalysisRequest"] = request_schema
    app.openapi_schema = document
    return app
