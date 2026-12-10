"""SQLAlchemy models for durable invigilator alerts, lifecycle state tracking, and evidence queues."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, Float, Integer, JSON, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from neuroproctor.common.database import Base


def now() -> datetime:
    return datetime.now(UTC)


JSONType = JSON().with_variant(JSONB, "postgresql")


class InvigilatorAlertRow(Base):
    """Authoritative proctoring alert record for examination sessions."""

    __tablename__ = "invigilator_alerts"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    exam_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    attempt_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    student_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True, index=True)
    group_session_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True, index=True)

    severity: Mapped[str] = mapped_column(String(16), nullable=False)  # LOW, MEDIUM, HIGH, CRITICAL
    alert_type: Mapped[str] = mapped_column(String(48), nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="AI")  # "AI" or "MANUAL"
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    source_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    payload: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    evidence_data: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    occurrence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    last_occurred_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    status: Mapped[str] = mapped_column(String(24), nullable=False, default="NEW")  # NEW, ACKNOWLEDGED, UNDER_REVIEW, RESOLVED, DISMISSED
    requires_action: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, nullable=False
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    acknowledged_by: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)

    review_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)

    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_by: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    dismissal_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class AlertAuditLogRow(Base):
    """Immutable audit trail for every alert state transition and investigation note."""

    __tablename__ = "alert_audit_logs"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    alert_id: Mapped[UUID] = mapped_column(Uuid, index=True, nullable=False)
    institution_id: Mapped[UUID] = mapped_column(Uuid, index=True, nullable=False)
    previous_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    actor_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    actor_role: Mapped[str | None] = mapped_column(String(64), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, nullable=False
    )


class AlertEvidenceRow(Base):
    """Secure evidence references for proctoring alerts."""

    __tablename__ = "alert_evidence_records"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    alert_id: Mapped[UUID] = mapped_column(Uuid, index=True, nullable=False)
    institution_id: Mapped[UUID] = mapped_column(Uuid, index=True, nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(32), nullable=False)  # "FRAME", "VIDEO_CLIP", "METADATA"
    storage_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    media_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, nullable=False
    )
