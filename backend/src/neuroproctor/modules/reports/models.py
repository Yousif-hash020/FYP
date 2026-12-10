"""SQLAlchemy persistence models for reports and operational analytics exports."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, LargeBinary, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from neuroproctor.common.database import Base


def now() -> datetime:
    return datetime.now(UTC)


class ReportExportRow(Base):
    """Secure generated report export artifact with cryptographic manifest."""

    __tablename__ = "report_exports"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    requested_by_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    report_type: Mapped[str] = mapped_column(String(32), nullable=False)
    export_format: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    payload_bytes: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    download_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, nullable=False
    )


class ReportDownloadAuditRow(Base):
    """Immutable access and download log for report export artifacts."""

    __tablename__ = "report_download_audits"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    export_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("report_exports.id"), nullable=False)
    downloaded_by_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    downloaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, nullable=False
    )
    client_ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
