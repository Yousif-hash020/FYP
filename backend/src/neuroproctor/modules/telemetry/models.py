"""Telemetry domain models, pydantic schemas, and SQLAlchemy rows."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from neuroproctor.common.database import Base


class AlarmSeverity(StrEnum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class AlarmCode(StrEnum):
    ALARM_API_ERROR_SPIKE = "ALARM_API_ERROR_SPIKE"
    ALARM_API_LATENCY_P95 = "ALARM_API_LATENCY_P95"
    ALARM_AUTH_DENIAL_SPIKE = "ALARM_AUTH_DENIAL_SPIKE"
    ALARM_QUEUE_BACKPRESSURE = "ALARM_QUEUE_BACKPRESSURE"
    ALARM_MEDIA_QOS_DEGRADED = "ALARM_MEDIA_QOS_DEGRADED"
    ALARM_RECORDER_FAILURE = "ALARM_RECORDER_FAILURE"


class SubsystemStatus(StrEnum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNAVAILABLE = "UNAVAILABLE"


class SnapshotType(StrEnum):
    PERIODIC_ROLLUP = "PERIODIC_ROLLUP"
    ALARM_INCIDENT = "ALARM_INCIDENT"
    CAPACITY_DRILL = "CAPACITY_DRILL"
    DISASTER_RECOVERY_DRILL = "DISASTER_RECOVERY_DRILL"


class TraceContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trace_id: str
    span_id: str | None = None
    parent_span_id: str | None = None
    sampled: bool = True


class ApiLatencyMetric(BaseModel):
    model_config = ConfigDict(extra="forbid")

    endpoint: str
    method: str
    count: int
    p50_ms: float
    p90_ms: float
    p95_ms: float
    p99_ms: float
    error_rate: float


class AiInferenceMetric(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pipeline_name: str
    device: Literal["CPU", "GPU"]
    batch_size: int
    avg_duration_ms: float
    p95_duration_ms: float
    queue_wait_ms: float
    timeouts: int


class MediaQoSMetric(BaseModel):
    model_config = ConfigDict(extra="forbid")

    room_id: str
    attempt_id: str
    packet_loss_pct: float
    jitter_ms: float
    bitrate_kbps: float
    quality_score: float


class QueueMetric(BaseModel):
    model_config = ConfigDict(extra="forbid")

    queue_name: str
    depth: int
    enqueued_rate: float
    processing_ms: float
    dead_letters: int


class AuthDenialMetric(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str
    count: int
    sample_endpoint: str
    last_denied_at: datetime


class RecorderFailureMetric(BaseModel):
    model_config = ConfigDict(extra="forbid")

    failure_type: str
    count: int
    last_failed_at: datetime
    recovered: bool


class AlarmRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: AlarmCode
    severity: AlarmSeverity
    message: str
    triggered_at: datetime
    threshold: float
    current_value: float


class TelemetryReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    institution_id: uuid.UUID
    period_start: datetime
    period_end: datetime
    api_latencies: list[ApiLatencyMetric]
    ai_latencies: list[AiInferenceMetric]
    media_qos: list[MediaQoSMetric]
    queues: list[QueueMetric]
    auth_denials: list[AuthDenialMetric]
    recorder_failures: list[RecorderFailureMetric]
    active_alarms: list[AlarmRecord]


class SubsystemHealth(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    status: SubsystemStatus
    latency_ms: float | None = None
    message: str | None = None


class DeepHealthReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overall_status: SubsystemStatus
    timestamp: datetime
    subsystems: list[SubsystemHealth]
    active_alarms: list[AlarmRecord]
    capacity_headroom_pct: float


class CapacityEstimateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidate_count: int = Field(ge=1, le=5000)
    exam_duration_hours: float = Field(ge=0.25, le=12.0, default=2.0)
    video_quality: Literal["720p", "480p", "360p"] = "480p"
    ai_inference_interval_sec: float = Field(ge=0.5, le=30.0, default=2.0)
    concurrent_invigilators: int = Field(ge=1, le=50, default=2)


class CapacityEstimateResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidate_count: int
    exam_duration_hours: float
    network_ingress_mbps: float
    network_egress_mbps: float
    cpu_core_recommendation: float
    gpu_vram_mb_required: float
    gpu_vram_4gb_compliant: bool
    gpu_max_sustainable_candidates: int
    storage_total_gb_required: float
    bottlenecks: list[str]
    recommendations: list[str]


class ClientQoSEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    attempt_id: uuid.UUID
    room_id: str
    packet_loss_pct: float = Field(ge=0.0, le=100.0)
    jitter_ms: float = Field(ge=0.0)
    bitrate_kbps: float = Field(ge=0.0)


class IdempotencyRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    institution_id: uuid.UUID
    idempotency_key: str
    request_path: str
    request_hash: str
    response_status: int
    response_body: str
    created_at: datetime
    expires_at: datetime


class IdempotencyRecordRow(Base):
    __tablename__ = "telemetry_idempotency_records"
    __table_args__ = (
        UniqueConstraint("institution_id", "idempotency_key", name="uq_idempotency_inst_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_path: Mapped[str] = mapped_column(String(255), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    response_status: Mapped[int] = mapped_column(Integer, nullable=False)
    response_body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class TelemetrySnapshotRow(Base):
    __tablename__ = "telemetry_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    snapshot_type: Mapped[str] = mapped_column(String(32), nullable=False)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    alarms_active: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
