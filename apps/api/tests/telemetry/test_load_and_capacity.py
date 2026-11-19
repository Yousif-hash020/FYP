"""Synthetic bounded concurrent load and latency distribution test suite."""

import asyncio
import time
import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from neuroproctor.common.config import Settings
from neuroproctor.main import create_app


@pytest.mark.anyio
async def test_bounded_synthetic_concurrent_load() -> None:
    settings = Settings(environment="test")
    app = create_app(settings)

    # Pre-populate custom mock session or verify health/meta endpoints under concurrent load
    telemetry_engine = getattr(app.state, "telemetry_engine", None)
    assert telemetry_engine is not None, "TelemetryEngine must be mounted on app.state"

    transport = ASGITransport(app=app)
    concurrency = 50  # 50 simulated concurrent candidates

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        start_time = time.perf_counter()

        async def simulate_candidate(i: int) -> tuple[int, float]:
            req_start = time.perf_counter()
            resp = await client.get("/api/v1/meta", headers={"X-Request-ID": str(uuid.uuid4())})
            dur_ms = (time.perf_counter() - req_start) * 1000.0
            return resp.status_code, dur_ms

        tasks = [simulate_candidate(i) for i in range(concurrency)]
        results = await asyncio.gather(*tasks)

        total_duration = time.perf_counter() - start_time

    status_codes = [status for status, _ in results]
    durations_ms = [dur for _, dur in results]

    # Verify zero errors
    assert all(code == 200 for code in status_codes), "All concurrent requests must return 200 OK"

    # Compute measured percentiles
    sorted_durs = sorted(durations_ms)
    p50 = sorted_durs[int(concurrency * 0.50)]
    p90 = sorted_durs[int(concurrency * 0.90)]
    p95 = sorted_durs[int(concurrency * 0.95)]
    p99 = sorted_durs[min(int(concurrency * 0.99), concurrency - 1)]

    # Honest concurrency measurements
    print(
        f"\n[Load Test Report] 50 Concurrent Candidates:\n"
        f"  Total time: {total_duration * 1000:.2f}ms\n"
        f"  P50 latency: {p50:.2f}ms\n"
        f"  P90 latency: {p90:.2f}ms\n"
        f"  P95 latency: {p95:.2f}ms\n"
        f"  P99 latency: {p99:.2f}ms\n"
        f"  Throughput: {concurrency / total_duration:.1f} req/sec"
    )

    # Assert bounded latency thresholds (matching operational SLO: P95 < 500ms, P50 < 250ms)
    assert p95 < 500.0, f"P95 latency {p95:.2f}ms exceeded 500ms target"
    assert p50 < 250.0, f"P50 latency {p50:.2f}ms exceeded 250ms target"
