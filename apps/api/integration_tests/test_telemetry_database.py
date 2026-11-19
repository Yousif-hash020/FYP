"""Real PostgreSQL probe and authenticated health-route regression."""

import asyncio
import os
import tempfile
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr

from integration_tests.test_authorization_database import stack
from neuroproctor.common.config import Settings
from neuroproctor.main import create_app


def test_app_database_probe_uses_async_engine_and_keeps_staff_boundary() -> None:
    async def scenario() -> None:
        async with stack() as s:
            app = create_app(
                Settings(
                    _env_file=None,
                    environment="test",
                    authorization_database_url=SecretStr(
                        os.environ["NP_TEST_RUNTIME_DATABASE_URL"]
                    ),
                ),
                identity_service=s.app.state.identity_service,
            )
            async with (
                app.router.lifespan_context(app),
                httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://localhost:5173"
                ) as client,
            ):
                route = "/api/v1/telemetry/health/deep"
                assert (await client.get(route)).status_code == 401
                for label, expected in (("student", 403), ("university_admin", 200)):
                    response = await client.get(
                        route, cookies={"np_session": s.sessions[label].session_id}
                    )
                    assert response.status_code == expected, response.text
                    if expected == 200:
                        database = next(
                            item
                            for item in response.json()["subsystems"]
                            if item["name"] == "PostgreSQL Database"
                        )
                        assert database["status"] in {"HEALTHY", "DEGRADED"}
                        assert database["latency_ms"] is not None
                        assert database["message"] == "Connected and responsive"

    asyncio.run(scenario())


@pytest.mark.parametrize("condition", ["ready", "refused", "bad_auth"])
def test_configured_sfu_and_redis_probes_report_real_service_results(condition: str) -> None:
    async def scenario() -> None:
        async with stack() as s:
            with tempfile.TemporaryDirectory(prefix="np-health-") as directory:
                redis_url = "redis://127.0.0.1:6379/0"
                if condition == "refused":
                    redis_url = "redis://127.0.0.1:1/0"
                elif condition == "bad_auth":
                    redis_url = "redis://np-health-absent-user:synthetic-invalid-credential@127.0.0.1:6379/0"
                app = create_app(
                    Settings(
                        _env_file=None,
                        environment="test",
                        authorization_database_url=SecretStr(
                            os.environ["NP_TEST_RUNTIME_DATABASE_URL"]
                        ),
                        redis_url=redis_url,
                        media_enabled=True,
                        livekit_url="http://127.0.0.1:1"
                        if condition == "refused"
                        else "http://127.0.0.1:7880",
                        livekit_api_key=os.environ["NP_TEST_LIVEKIT_KEY"],
                        livekit_api_secret=SecretStr(os.environ["NP_TEST_LIVEKIT_SECRET"]),
                        media_guard_path=str(Path(directory) / "guard.sqlite"),
                    ),
                    identity_service=s.app.state.identity_service,
                )
                async with (
                    app.router.lifespan_context(app),
                    httpx.AsyncClient(
                        transport=httpx.ASGITransport(app=app), base_url="http://localhost:5173"
                    ) as client,
                    asyncio.timeout(8),
                ):
                    response = await client.get(
                        "/api/v1/telemetry/health/deep",
                        headers={
                            "Cookie": f"np_session={s.sessions['university_admin'].session_id}"
                        },
                    )
                    assert response.status_code == 200, response.text
                    results = {item["name"]: item for item in response.json()["subsystems"]}
                    for name, available in (
                        ("LiveKit SFU", condition != "refused"),
                        ("Redis Cache", condition == "ready"),
                    ):
                        result = results[name]
                        assert (result["status"] in {"HEALTHY", "DEGRADED"}) is available
                        assert (result["latency_ms"] is not None) is available
                    assert "synthetic-invalid-credential" not in response.text
                    if condition != "ready":
                        assert response.json()["overall_status"] == "UNAVAILABLE"

    asyncio.run(scenario())
