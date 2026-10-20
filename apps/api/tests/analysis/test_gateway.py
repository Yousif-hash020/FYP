"""Core positive/negative contract cases; these fixtures are not model evaluations."""

import asyncio
import json
import secrets
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from neuroproctor.modules.analysis.contracts import AnalysisRequest, ModelManifest
from neuroproctor.modules.analysis.gateway import (
    GatewaySettings,
    ServicePrincipal,
    create_analysis_app,
    sign,
)

TENANT = uuid4()
PRINCIPAL = ServicePrincipal("recorder", SecretStr("x" * 32), frozenset({TENANT}))


def work() -> dict[str, Any]:
    now = datetime.now(UTC)
    return {
        "schema_version": "1",
        "request_id": str(uuid4()),
        "institution_id": str(TENANT),
        "attempt_id": str(uuid4()),
        "recording_id": str(uuid4()),
        "policy_version": 1,
        "task": "person_objects",
        "source": "camera",
        "captured_at": now.isoformat(),
        "deadline": (now + timedelta(seconds=8)).isoformat(),
        "frames": [
            {
                "segment_id": str(uuid4()),
                "pts": 9000,
                "timebase": {"numerator": 1, "denominator": 90000},
                "sha256": "a" * 64,
            }
        ],
    }


def headers(
    body: bytes, *, nonce: str | None = None, timestamp: str | None = None
) -> dict[str, str]:
    timestamp = timestamp or str(int(time.time()))
    nonce = nonce or secrets.token_hex(16)
    return {
        "Content-Type": "application/json",
        "X-AI-Principal": PRINCIPAL.name,
        "X-AI-Time": timestamp,
        "X-AI-Nonce": nonce,
        "X-AI-Signature": sign(PRINCIPAL.secret, PRINCIPAL.name, timestamp, nonce, body),
    }


class Authority:
    def __init__(self) -> None:
        self.allowed = True
        self.calls = 0
        self.entered = asyncio.Event()
        self.release: asyncio.Event | None = None

    async def authorize(self, principal: ServicePrincipal, request: AnalysisRequest) -> bool:
        assert principal == PRINCIPAL
        assert request.institution_id == TENANT
        self.calls += 1
        self.entered.set()
        if self.release is not None:
            await self.release.wait()
        return self.allowed


class Catalog:
    def __init__(self, revision: UUID | None = None) -> None:
        self.revision = revision
        self.calls = 0

    async def accepted_revision(self, request: AnalysisRequest) -> UUID | None:
        del request
        self.calls += 1
        return self.revision


def test_missing_and_uninstalled_models_preserve_exact_pts_without_fake_predictions() -> None:
    async def scenario() -> None:
        authority, catalog = Authority(), Catalog()
        app = create_analysis_app(GatewaySettings(), (PRINCIPAL,), authority, catalog)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url="http://ai"
        ) as client:
            request = work()
            body = json.dumps(request).encode()
            response = await client.post("/private/analyze", content=body, headers=headers(body))
            assert response.status_code == 200
            result = response.json()
            assert result["status"] == "NOT_ANALYZED"
            assert result["reason"] == "MODEL_NOT_CONFIGURED"
            assert result["frames"] == request["frames"]
            assert "predictions" not in result and "confidence" not in result
            assert response.headers["cache-control"] == "no-store"
            catalog.revision = uuid4()
            body = json.dumps(work()).encode()
            response = await client.post("/private/analyze", content=body, headers=headers(body))
            assert response.json()["reason"] == "MODEL_RUNTIME_UNAVAILABLE"
            assert response.json()["model_revision"] == str(catalog.revision)
            assert (await client.get("/health/live")).json()["status"] == "AI_CONTRACT_ONLY"
            assert (await client.get("/docs")).status_code == 404
            document = (await client.get("/openapi.json")).json()
            operation = document["paths"]["/private/analyze"]["post"]
            assert operation["requestBody"]["content"]["application/json"]["schema"] == {
                "$ref": "#/components/schemas/AnalysisRequest"
            }
            assert "FrameReference" in document["components"]["schemas"]

    asyncio.run(scenario())


def test_unsigned_tampered_stale_replay_and_tenant_denials() -> None:
    async def scenario() -> None:
        authority, catalog = Authority(), Catalog()
        app = create_analysis_app(GatewaySettings(), (PRINCIPAL,), authority, catalog)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url="http://ai"
        ) as client:
            body = json.dumps(work()).encode()
            assert (await client.post("/private/analyze", content=body)).status_code == 401
            signed = headers(body)
            assert (
                await client.post("/private/analyze", content=body + b" ", headers=signed)
            ).status_code == 401
            stale = headers(body, timestamp=str(int(time.time()) - 60))
            assert (
                await client.post("/private/analyze", content=body, headers=stale)
            ).status_code == 401
            assert (
                await client.post("/private/analyze", content=body, headers=signed)
            ).status_code == 200
            assert (
                await client.post("/private/analyze", content=body, headers=signed)
            ).status_code == 409
            assert (
                await client.post("/private/analyze", content=body, headers=headers(body))
            ).status_code == 409
            other = work()
            other["institution_id"] = str(uuid4())
            body = json.dumps(other).encode()
            assert (
                await client.post("/private/analyze", content=body, headers=headers(body))
            ).status_code == 403
            authority.allowed = False
            body = json.dumps(work()).encode()
            assert (
                await client.post("/private/analyze", content=body, headers=headers(body))
            ).status_code == 403
            assert catalog.calls == 1
            assert authority.calls == 2

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "mutation",
    [
        {"pts": -1},
        {"pts": True},
        {"pts": 0.5},
        {"timebase": {"numerator": 1, "denominator": 0}},
        {"pts": 9007199254740992},
        {"sha256": "bad"},
        {"url": "http://private/"},
    ],
)
def test_invalid_pts_and_external_media_paths_are_rejected(mutation: dict[str, Any]) -> None:
    request = work()
    request["frames"][0].update(mutation)
    with pytest.raises(ValidationError):
        AnalysisRequest.model_validate(request)


def test_source_timebase_duplicate_pts_and_frame_count_are_bounded() -> None:
    for change in ("source", "duplicate", "count", "segment", "timebase", "duration", "timezone"):
        request = work()
        if change == "source":
            request["source"] = "microphone"
        elif change == "duplicate":
            request["frames"] *= 2
        elif change == "count":
            request["frames"] *= 33
        elif change in {"segment", "timebase"}:
            second = dict(request["frames"][0], pts=18000)
            if change == "segment":
                second["segment_id"] = str(uuid4())
            else:
                second["timebase"] = {"numerator": 1, "denominator": 1000}
            request["frames"].append(second)
        elif change == "duration":
            request["frames"][0]["pts"] = 90000 * 86401
        else:
            request["captured_at"] = "2026-10-20T00:00:00"
        with pytest.raises(ValidationError):
            AnalysisRequest.model_validate(request)


def test_backpressure_timeout_and_capacity_recovery() -> None:
    async def scenario() -> None:
        authority = Authority()
        authority.release = asyncio.Event()
        config = GatewaySettings(concurrency=1, queue_capacity=1, timeout_seconds=0.1)
        app = create_analysis_app(config, (PRINCIPAL,), authority, Catalog())
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url="http://ai"
        ) as client:

            async def send() -> httpx.Response:
                body = json.dumps(work()).encode()
                return await client.post("/private/analyze", content=body, headers=headers(body))

            first = asyncio.create_task(send())
            await asyncio.wait_for(authority.entered.wait(), 1)
            second = asyncio.create_task(send())
            await asyncio.sleep(0.01)
            assert (await send()).json()["code"] == "ANALYSIS_BACKPRESSURE"
            assert [r.status_code for r in await asyncio.gather(first, second)] == [504, 504]
            authority.release.set()
            assert (await send()).status_code == 200

    asyncio.run(scenario())


def test_rate_size_deadline_and_exact_model_binding() -> None:
    async def scenario() -> None:
        authority, catalog = Authority(), Catalog(uuid4())
        app = create_analysis_app(
            GatewaySettings(requests_per_minute=1), (PRINCIPAL,), authority, catalog
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url="http://ai"
        ) as client:
            large = b"x" * 32769
            assert (await client.post("/private/analyze", content=large)).status_code == 413
            request = work()
            request["deadline"] = (datetime.now(UTC) + timedelta(minutes=1)).isoformat()
            body = json.dumps(request).encode()
            assert (
                await client.post("/private/analyze", content=body, headers=headers(body))
            ).status_code == 422
            request = work()
            request["model_revision"] = str(uuid4())
            body = json.dumps(request).encode()
            assert (
                await client.post("/private/analyze", content=body, headers=headers(body))
            ).json()["code"] == "ANALYSIS_MODEL_BINDING_INVALID"
            body = json.dumps(work()).encode()
            assert (
                await client.post("/private/analyze", content=body, headers=headers(body))
            ).json()["code"] == "ANALYSIS_RATE_LIMITED"

    asyncio.run(scenario())


def test_test_mode_and_weak_or_duplicate_service_keys_are_refused() -> None:
    for environment in ("development", "staging", "production"):
        with pytest.raises(ValueError, match="TEST_MODE"):
            GatewaySettings(environment=environment, test_mode=True)
    for principals in ((PRINCIPAL, PRINCIPAL), (replace(PRINCIPAL, secret=SecretStr("weak")),)):
        with pytest.raises(ValueError):
            create_analysis_app(GatewaySettings(), principals, Authority(), Catalog())


def test_registry_manifest_rejects_pickle_and_incomplete_provenance() -> None:
    manifest = {
        "schema_version": "1",
        "revision": str(uuid4()),
        "task": "person_objects",
        "format": "safetensors",
        "artifact_sha256": "a" * 64,
        "artifact_bytes": 123,
        "config_sha256": "b" * 64,
        "dataset_manifest_sha256": "c" * 64,
        "license_expression": "Apache-2.0",
        "provenance_sha256": "d" * 64,
        "labels": ["person", "phone"],
    }
    assert ModelManifest.model_validate(manifest).format == "safetensors"
    for mutation in (
        {"format": "pickle"},
        {"artifact_bytes": 268435457},
        {"labels": ["x", "x"]},
        {
            "provenance_sha256": "missing",
        },
    ):
        with pytest.raises(ValidationError):
            ModelManifest.model_validate({**manifest, **mutation})
