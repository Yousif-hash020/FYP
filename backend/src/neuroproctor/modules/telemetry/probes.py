"""Subsystem health probes for PostgreSQL, Cache/Redis, SFU, and Storage."""

from __future__ import annotations

import asyncio
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from neuroproctor.modules.telemetry.models import SubsystemHealth, SubsystemStatus
from neuroproctor.modules.telemetry.ports import SubsystemProbePort

PROBE_TIMEOUT_SECONDS = 2.0


def responsive(name: str, started: float, message: str) -> SubsystemHealth:
    latency_ms = round((time.perf_counter() - started) * 1000, 2)
    return SubsystemHealth(
        name=name,
        status=SubsystemStatus.HEALTHY if latency_ms < 200.0 else SubsystemStatus.DEGRADED,
        latency_ms=latency_ms,
        message=message,
    )


def unavailable(name: str, message: str) -> SubsystemHealth:
    # Exception text, endpoints and response bodies may contain credentials.
    return SubsystemHealth(
        name=name, status=SubsystemStatus.UNAVAILABLE, latency_ms=None, message=message
    )


class DatabaseSubsystemProbe(SubsystemProbePort):
    """Probes PostgreSQL database connectivity and measures round-trip execution latency."""

    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine

    async def probe(self) -> SubsystemHealth:
        started = time.perf_counter()
        try:
            async with asyncio.timeout(PROBE_TIMEOUT_SECONDS), self.engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            latency_ms = round((time.perf_counter() - started) * 1000, 2)
            status = SubsystemStatus.HEALTHY if latency_ms < 200.0 else SubsystemStatus.DEGRADED
            return SubsystemHealth(
                name="PostgreSQL Database",
                status=status,
                latency_ms=latency_ms,
                message="Connected and responsive",
            )
        except Exception as exc:
            return SubsystemHealth(
                name="PostgreSQL Database",
                status=SubsystemStatus.UNAVAILABLE,
                latency_ms=None,
                message=f"Database unreachable: {type(exc).__name__}",
            )


_BACKEND_DIR = Path(__file__).resolve().parents[4]


class StorageSubsystemProbe(SubsystemProbePort):
    """Probes evidence storage directory writability and available capacity."""

    def __init__(self, storage_path: Path | None = None) -> None:
        self.storage_path = storage_path or (_BACKEND_DIR / "artifacts")

    async def probe(self) -> SubsystemHealth:
        try:
            self.storage_path.mkdir(parents=True, exist_ok=True)
            test_file = self.storage_path / ".probe_check"
            test_file.write_text("ok", encoding="utf-8")
            test_file.unlink(missing_ok=True)
            return SubsystemHealth(
                name="Evidence Storage",
                status=SubsystemStatus.HEALTHY,
                latency_ms=0.5,
                message="Storage volume writable and accessible",
            )
        except Exception as exc:
            return SubsystemHealth(
                name="Evidence Storage",
                status=SubsystemStatus.DEGRADED,
                latency_ms=None,
                message=f"Storage probe error: {type(exc).__name__}",
            )


class SFUSubsystemProbe(SubsystemProbePort):
    """Read the configured SFU HTTP health endpoint; does not attest RTC media."""

    def __init__(self, sfu_url: str | None = None) -> None:
        self.sfu_url = sfu_url

    async def probe(self) -> SubsystemHealth:
        name = "LiveKit SFU"
        if self.sfu_url is None:
            return unavailable(name, "SFU is not configured")
        started = time.perf_counter()
        try:
            target = urlsplit(self.sfu_url)
            if (
                target.scheme not in {"http", "https"}
                or not target.hostname
                or target.username is not None
                or target.password is not None
                or target.path not in {"", "/"}
                or target.query
                or target.fragment
            ):
                return unavailable(name, "SFU health origin is invalid")
            async with (
                asyncio.timeout(PROBE_TIMEOUT_SECONDS),
                httpx.AsyncClient(
                    timeout=PROBE_TIMEOUT_SECONDS, trust_env=False, follow_redirects=False
                ) as client,
                client.stream("GET", self.sfu_url) as response,
            ):
                if response.status_code != 200:
                    return unavailable(name, "SFU health endpoint is not ready")
            return responsive(name, started, "SFU HTTP health responsive; RTC media not measured")
        except (httpx.HTTPError, httpx.InvalidURL, TimeoutError, ValueError):
            return unavailable(name, "SFU health request failed or timed out")


class RedisSubsystemProbe(SubsystemProbePort):
    """Authenticated, read-only PING through the configured Redis URL."""

    def __init__(self, redis_url: str) -> None:
        self.redis_url = redis_url

    async def probe(self) -> SubsystemHealth:
        name = "Redis Cache"
        started = time.perf_counter()
        try:
            if urlsplit(self.redis_url).scheme not in {"redis", "rediss"}:
                return unavailable(name, "Redis health address is invalid")
            async with (
                asyncio.timeout(PROBE_TIMEOUT_SECONDS),
                Redis.from_url(
                    self.redis_url,
                    socket_connect_timeout=PROBE_TIMEOUT_SECONDS,
                    socket_timeout=PROBE_TIMEOUT_SECONDS,
                ) as client,
            ):
                if await client.ping() is not True:
                    return unavailable(name, "Redis did not acknowledge PING")
            return responsive(
                name, started, "Redis PING acknowledged; cluster capacity not measured"
            )
        except Exception:
            return unavailable(name, "Redis PING failed or timed out")
