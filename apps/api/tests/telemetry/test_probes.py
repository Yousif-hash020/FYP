"""Measured readiness, failure bounds, cancellation and safe health messages."""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from redis.exceptions import AuthenticationError

from neuroproctor.modules.telemetry import probes
from neuroproctor.modules.telemetry.models import SubsystemStatus


@pytest.mark.anyio
@pytest.mark.parametrize("status", [200, 302, 503])
async def test_sfu_requires_success_without_redirects_or_response_disclosure(
    monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    calls: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return httpx.Response(
            status,
            headers={"location": "https://untrusted.invalid"},
            text="synthetic sensitive upstream response",
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(respond), follow_redirects=False)
    monkeypatch.setattr(
        "neuroproctor.modules.telemetry.probes.httpx.AsyncClient", lambda **kwargs: client
    )
    result = await probes.SFUSubsystemProbe("http://sfu.invalid:7880").probe()
    assert calls == ["http://sfu.invalid:7880"]
    assert (result.status == SubsystemStatus.HEALTHY) is (status == 200)
    assert (result.latency_ms is not None) is (status == 200)
    assert "sensitive" not in result.model_dump_json()
    assert client.is_closed


@pytest.mark.anyio
@pytest.mark.parametrize("address", [None, "http://user:fixture@sfu.invalid", "file:///tmp/sfu"])
async def test_sfu_absent_or_invalid_configuration_does_not_contact_network(
    monkeypatch: pytest.MonkeyPatch, address: str | None
) -> None:
    factory = MagicMock(side_effect=AssertionError("Network must remain untouched"))
    monkeypatch.setattr("neuroproctor.modules.telemetry.probes.httpx.AsyncClient", factory)
    result = await probes.SFUSubsystemProbe(address).probe()
    assert result.status == SubsystemStatus.UNAVAILABLE
    assert result.latency_ms is None
    factory.assert_not_called()


@pytest.mark.anyio
async def test_sfu_invalid_port_reports_unavailable() -> None:
    result = await probes.SFUSubsystemProbe("http://sfu.invalid:invalid").probe()
    assert result.status == SubsystemStatus.UNAVAILABLE


@pytest.mark.anyio
async def test_sfu_stalled_endpoint_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    async def stalled(request: httpx.Request) -> httpx.Response:
        await asyncio.Event().wait()
        raise AssertionError("Unreachable")

    client = httpx.AsyncClient(transport=httpx.MockTransport(stalled))
    monkeypatch.setattr(
        "neuroproctor.modules.telemetry.probes.httpx.AsyncClient", lambda **kwargs: client
    )
    monkeypatch.setattr(probes, "PROBE_TIMEOUT_SECONDS", 0.02)
    async with asyncio.timeout(1):
        result = await probes.SFUSubsystemProbe("http://sfu.invalid").probe()
    assert result.status == SubsystemStatus.UNAVAILABLE
    assert client.is_closed


@pytest.mark.anyio
@pytest.mark.parametrize("outcome", [True, False, AuthenticationError("private-value")])
async def test_redis_checks_ping_and_sanitizes_errors(
    monkeypatch: pytest.MonkeyPatch, outcome: bool | AuthenticationError
) -> None:
    client = MagicMock()
    client.__aenter__.return_value = client
    client.ping = AsyncMock(
        return_value=outcome if isinstance(outcome, bool) else None,
        side_effect=outcome if isinstance(outcome, AuthenticationError) else None,
    )
    factory = MagicMock(return_value=client)
    monkeypatch.setattr("neuroproctor.modules.telemetry.probes.Redis.from_url", factory)
    address = "rediss://user:private-value@cache.invalid:6380/4"
    result = await probes.RedisSubsystemProbe(address).probe()
    assert (result.status == SubsystemStatus.HEALTHY) is (outcome is True)
    assert "private-value" not in result.model_dump_json()
    assert "cache.invalid" not in result.model_dump_json()
    assert factory.call_args.args == (address,)
    client.ping.assert_awaited_once()
    client.__aexit__.assert_awaited_once()


@pytest.mark.anyio
async def test_redis_stall_is_bounded_and_request_cancellation_propagates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def stalled() -> bool:
        await asyncio.Event().wait()
        return True

    client = MagicMock()
    client.__aenter__.return_value = client
    client.ping = AsyncMock(side_effect=stalled)
    monkeypatch.setattr(
        "neuroproctor.modules.telemetry.probes.Redis.from_url", MagicMock(return_value=client)
    )
    monkeypatch.setattr(probes, "PROBE_TIMEOUT_SECONDS", 0.02)
    async with asyncio.timeout(1):
        result = await probes.RedisSubsystemProbe("redis://cache.invalid/0").probe()
    assert result.status == SubsystemStatus.UNAVAILABLE
    client.__aexit__.assert_awaited_once()
    client.ping = AsyncMock(side_effect=asyncio.CancelledError)
    with pytest.raises(asyncio.CancelledError):
        await probes.RedisSubsystemProbe("redis://cache.invalid/0").probe()


@pytest.mark.anyio
async def test_measured_slow_success_is_degraded(monkeypatch: pytest.MonkeyPatch) -> None:
    ticks = iter((10.0, 10.3))
    monkeypatch.setattr(
        "neuroproctor.modules.telemetry.probes.time.perf_counter", lambda: next(ticks)
    )
    result = probes.responsive("Fixture", 10.0, "Measured")
    # One perf_counter call computes the elapsed time.
    assert result.status == SubsystemStatus.HEALTHY
    result = probes.responsive("Fixture", 10.0, "Measured")
    assert result.status == SubsystemStatus.DEGRADED
    assert result.latency_ms == 300.0
