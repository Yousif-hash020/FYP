"""Tests for telemetry API routes, access control, and response serialization."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from neuroproctor.common.errors import ApiError, api_error_handler
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.telemetry.engine import TelemetryEngine
from neuroproctor.modules.telemetry.models import SubsystemHealth, SubsystemStatus
from neuroproctor.modules.telemetry.ports import SubsystemProbePort
from neuroproctor.modules.telemetry.repository import TelemetryRepository
from neuroproctor.modules.telemetry.router import router as telemetry_router

INSTITUTION_ID = uuid4()
ADMIN_ID = uuid4()
STUDENT_ID = uuid4()


class DummyProbe(SubsystemProbePort):
    async def probe(self) -> SubsystemHealth:
        return SubsystemHealth(
            name="Test Database",
            status=SubsystemStatus.HEALTHY,
            latency_ms=2.5,
            message="Responsive",
        )


def create_session(actor_id: UUID, role: str) -> UserSession:
    return UserSession(
        session_id=f"sess_{actor_id}",
        csrf_token="test_csrf_token",  # noqa: S106 -- synthetic test value, never a credential
        issuer="https://auth.univ.edu",
        subject=str(actor_id),
        display_name=f"User {actor_id}",
        email=f"{role}@univ.edu",
        authenticated_at=1700000000,
        expires_at=2000000000,
    )


def create_test_app(
    actor_id: UUID, role: str
) -> tuple[TestClient, TelemetryRepository, TelemetryEngine]:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = actor_id
    tx.principal.role = role
    tx.assignments = [MagicMock(role=role)]
    tx.session.add = MagicMock()
    tx.session.flush = AsyncMock()

    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []
    tx.session.execute = AsyncMock(return_value=mock_result)

    access.transaction.return_value.__aenter__.return_value = tx

    engine = TelemetryEngine()
    engine.register_probe(DummyProbe())
    repo = TelemetryRepository(access, engine)

    app = FastAPI()
    app.add_exception_handler(ApiError, api_error_handler)
    app.state.telemetry_repository = repo
    app.state.telemetry_engine = engine

    # Mock user session dependency injection for Current
    session = create_session(actor_id, role)

    from neuroproctor.modules.authorization.router import csrf_guard
    from neuroproctor.modules.identity.router import _session

    app.dependency_overrides[_session] = lambda: session
    app.dependency_overrides[csrf_guard] = lambda: None

    app.include_router(telemetry_router)
    return TestClient(app, raise_server_exceptions=False), repo, engine


def test_capacity_estimate_endpoint() -> None:
    client, _, _ = create_test_app(STUDENT_ID, "student")
    payload = {
        "candidate_count": 25,
        "exam_duration_hours": 2.0,
        "video_quality": "480p",
        "ai_inference_interval_sec": 2.0,
        "concurrent_invigilators": 2,
    }
    response = client.post("/api/v1/telemetry/capacity/estimate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["candidate_count"] == 25
    assert data["gpu_vram_4gb_compliant"] is True
    assert data["network_ingress_mbps"] > 0


def test_ingest_client_qos_event() -> None:
    client, _, engine = create_test_app(STUDENT_ID, "student")
    payload = {
        "attempt_id": str(uuid4()),
        "room_id": "room-attempt-123",
        "packet_loss_pct": 2.4,
        "jitter_ms": 15.0,
        "bitrate_kbps": 480.0,
    }
    response = client.post("/api/v1/telemetry/events", json=payload)
    assert response.status_code == 202
    assert response.json()["status"] == "recorded"

    qos_metrics = engine.compile_media_qos_metrics()
    assert len(qos_metrics) == 1
    assert qos_metrics[0].packet_loss_pct == 2.4


def test_deep_health_endpoint_allowed_for_admin() -> None:
    client, _, _ = create_test_app(ADMIN_ID, "university_admin")
    response = client.get("/api/v1/telemetry/health/deep")
    assert response.status_code == 200
    data = response.json()
    assert data["overall_status"] == "HEALTHY"
    assert len(data["subsystems"]) == 1
    assert data["subsystems"][0]["name"] == "Test Database"


def test_deep_health_endpoint_denied_for_student() -> None:
    client, _, _ = create_test_app(STUDENT_ID, "student")
    response = client.get("/api/v1/telemetry/health/deep")
    assert response.status_code == 403


def test_metrics_endpoint_allowed_for_staff() -> None:
    client, _, engine = create_test_app(ADMIN_ID, "invigilator")
    engine.record_api_call("/api/v1/exams", "GET", 25.0, is_error=False)

    response = client.get("/api/v1/telemetry/metrics")
    assert response.status_code == 200
    data = response.json()
    assert "api_latencies" in data
    assert len(data["api_latencies"]) == 1
    assert data["api_latencies"][0]["endpoint"] == "/api/v1/exams"


def test_alarms_endpoint() -> None:
    client, _, engine = create_test_app(ADMIN_ID, "invigilator")
    # Trigger an alarm
    engine.record_media_qos("room-1", "attempt-1", 12.0, 50.0, 400.0)

    response = client.get("/api/v1/telemetry/alarms")
    assert response.status_code == 200
    alarms = response.json()
    assert len(alarms) >= 1
    assert alarms[0]["code"] == "ALARM_MEDIA_QOS_DEGRADED"


def test_snapshots_create_and_list() -> None:
    client, repo, _ = create_test_app(ADMIN_ID, "university_admin")
    create_resp = client.post("/api/v1/telemetry/snapshots")
    assert create_resp.status_code == 201
    assert "snapshot_id" in create_resp.json()

    list_resp = client.get("/api/v1/telemetry/snapshots")
    assert list_resp.status_code == 200
