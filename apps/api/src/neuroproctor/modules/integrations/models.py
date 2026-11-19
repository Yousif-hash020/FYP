"""SQLAlchemy Declarative persistence models for SIS/LMS integrations."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from neuroproctor.common.database import Base


def now() -> datetime:
    return datetime.now(UTC)


class IntegrationConfigRow(Base):
    """Configuration record for an external SIS / LMS connection."""

    __tablename__ = "integration_configs"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(
        ForeignKey("authz_tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    provider_type: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    base_url: Mapped[str] = mapped_column(String(500), nullable=False)
    client_id: Mapped[str] = mapped_column(String(120), nullable=False)
    client_secret_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    grade_passback_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sync_schedule_cron: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, onupdate=now, nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "provider_type IN ('SANDBOX', 'CANVAS', 'MOODLE', 'LTI_1_3', 'GENERIC_REST')",
            name="check_integration_provider_type",
        ),
        UniqueConstraint("institution_id", "name", name="uq_integration_config_inst_name"),
        Index("ix_integration_configs_inst_provider", "institution_id", "provider_type"),
    )


class IntegrationSyncAuditRow(Base):
    """Audit log of SIS / LMS data synchronization jobs, conflicts, and outcomes."""

    __tablename__ = "integration_sync_audits"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(
        ForeignKey("authz_tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    config_id: Mapped[UUID] = mapped_column(
        ForeignKey("integration_configs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    idempotency_key: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False)
    entity_types: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    records_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_succeeded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_failed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    conflicts: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, nullable=False)
    error_details: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    dry_run: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    initiated_by: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            (
                "status IN ('PENDING', 'IN_PROGRESS', 'COMPLETED', "
                "'PARTIAL_SUCCESS', 'FAILED', 'ROLLED_BACK')"
            ),
            name="check_integration_sync_status",
        ),
        CheckConstraint(
            "records_processed >= 0 AND records_succeeded >= 0 AND records_failed >= 0",
            name="check_integration_sync_counts_non_negative",
        ),
        UniqueConstraint(
            "institution_id", "idempotency_key", name="uq_integration_sync_idempotency"
        ),
        Index("ix_integration_sync_inst_created", "institution_id", "created_at"),
    )
