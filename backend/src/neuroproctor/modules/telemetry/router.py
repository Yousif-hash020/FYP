"""Telemetry, capacity, health, and alarms API router."""

from __future__ import annotations

from typing import Annotated, Any, cast

from fastapi import APIRouter, Depends, Query, Request

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.router import Current, csrf_guard
from neuroproctor.modules.telemetry.capacity import CapacityCalculator
from neuroproctor.modules.telemetry.models import (
    AlarmRecord,
    CapacityEstimateRequest,
    CapacityEstimateResponse,
    ClientQoSEvent,
    DeepHealthReport,
    SnapshotType,
    TelemetryReport,
)
from neuroproctor.modules.telemetry.repository import TelemetryRepository

router = APIRouter(prefix="/api/v1/telemetry", tags=["telemetry"])


def repository(request: Request) -> TelemetryRepository:
    repo = getattr(request.app.state, "telemetry_repository", None)
    if repo is None:
        raise ApiError(
            code="TELEMETRY_UNAVAILABLE",
            message="Telemetry service is unavailable",
            status_code=503,
        )
    return cast(TelemetryRepository, repo)


Repository = Annotated[TelemetryRepository, Depends(repository)]


@router.get("/metrics", response_model=TelemetryReport)
async def get_metrics(current: Current, repo: Repository) -> TelemetryReport:
    (
        """Returns rolling aggregated telemetry metrics """
        """(latency percentiles, AI pipelines, QoS, queues)."""
    )
    return await repo.get_telemetry_report(current)


@router.get("/alarms", response_model=list[AlarmRecord])
async def get_active_alarms(current: Current, repo: Repository) -> list[AlarmRecord]:
    """Returns all currently triggered operational alarms and threshold states."""
    return await repo.get_active_alarms(current)


@router.get("/health/deep", response_model=DeepHealthReport)
async def get_deep_health(current: Current, repo: Repository) -> DeepHealthReport:
    (
        """Performs deep health and connectivity checks """
        """across subsystems and reports capacity headroom."""
    )
    return await repo.get_deep_health(current)


@router.post("/capacity/estimate", response_model=CapacityEstimateResponse)
async def estimate_capacity(
    request_data: CapacityEstimateRequest, current: Current
) -> CapacityEstimateResponse:
    (
        """Computes bounded network, CPU, dedicated GPU """
        """(4GB GTX 1650 Ti), and storage capacity bounds."""
    )
    return CapacityCalculator.estimate(request_data)


@router.post("/events", status_code=202, dependencies=[Depends(csrf_guard)])
async def ingest_client_qos(
    event: ClientQoSEvent, current: Current, repo: Repository
) -> dict[str, str]:
    """Ingests client-side WebRTC / SFU packet loss, jitter, and bitrate telemetry."""
    repo.engine.record_media_qos(
        room_id=event.room_id,
        attempt_id=str(event.attempt_id),
        packet_loss_pct=event.packet_loss_pct,
        jitter_ms=event.jitter_ms,
        bitrate_kbps=event.bitrate_kbps,
    )
    return {"status": "recorded"}


@router.post("/snapshots", status_code=201, dependencies=[Depends(csrf_guard)])
async def create_snapshot(
    current: Current,
    repo: Repository,
    snapshot_type: Annotated[SnapshotType, Query()] = SnapshotType.PERIODIC_ROLLUP,
) -> dict[str, str]:
    """Takes and persists an immutable snapshot of current telemetry and active alarms."""
    snapshot_id = await repo.save_telemetry_snapshot(current, snapshot_type)
    return {"snapshot_id": str(snapshot_id)}


@router.get("/snapshots")
async def list_snapshots(
    current: Current,
    repo: Repository,
    limit: int = Query(default=20, ge=1, le=100),
) -> list[dict[str, Any]]:
    """Lists historical telemetry snapshots for the current tenant."""
    return await repo.list_telemetry_snapshots(current, limit=limit)
