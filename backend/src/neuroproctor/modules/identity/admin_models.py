"""SQLAlchemy and Pydantic models for Admin Credentials and Authentication Audit."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field
from sqlalchemy import (
    BigInteger,
    DateTime,
    Integer,
    JSON,
    String,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from neuroproctor.common.database import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


def _to_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


class AdminCredential(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID
    email: str
    full_name: str
    staff_number: str
    role: str = "university_admin"
    status: str = "active"
    failed_login_attempts: int = 0
    locked_until: datetime | None = None
    last_login_at: datetime | None = None
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class AdminCredentialRow(Base):
    """Persistent storage for administrator authentication credentials."""

    __tablename__ = "admin_credentials"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(Uuid, index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    staff_number: Mapped[str] = mapped_column(String(32), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="university_admin", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    def to_pydantic(self) -> AdminCredential:
        return AdminCredential(
            id=self.id,
            institution_id=self.institution_id,
            email=self.email,
            full_name=self.full_name,
            staff_number=self.staff_number,
            role=self.role,
            status=self.status,
            failed_login_attempts=self.failed_login_attempts,
            locked_until=_to_utc(self.locked_until),
            last_login_at=_to_utc(self.last_login_at),
            created_at=_to_utc(self.created_at) or utcnow(),
            updated_at=_to_utc(self.updated_at) or utcnow(),
        )


class AdminAuditLogRow(Base):
    """Persistent audit trail for authentication, authorization, and RBAC events."""

    __tablename__ = "admin_audit_logs"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID | None] = mapped_column(Uuid, index=True, nullable=True)
    actor_id: Mapped[UUID | None] = mapped_column(Uuid, index=True, nullable=True)
    actor_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    action: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)  # SUCCESS, FAILURE, LOCKED, DENIED
    client_ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AuthSessionRow(Base):
    """Persistent multi-worker shared session store backed by relational database."""

    __tablename__ = "auth_sessions"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    session_id_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    session_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    issuer: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    subject: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    institution_id: Mapped[UUID | None] = mapped_column(Uuid, index=True, nullable=True)
    expires_at: Mapped[int] = mapped_column(BigInteger, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

