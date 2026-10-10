from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, model_validator
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Role(StrEnum):
    STUDENT = "student"
    INVIGILATOR = "invigilator"
    REVIEWER = "reviewer"
    EXAM_ADMIN = "exam_admin"
    UNIVERSITY_ADMIN = "university_admin"


class ScopeType(StrEnum):
    INSTITUTION = "institution"
    EXAM = "exam"
    ATTEMPT = "attempt"


class PrincipalStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"


def identity_key(issuer: str, subject: str) -> str:
    return hashlib.sha256(f"{issuer}\0{subject}".encode()).hexdigest()


def utcnow() -> datetime:
    return datetime.now(UTC)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Principal(StrictModel):
    id: UUID
    institution_id: UUID
    status: PrincipalStatus


class Assignment(StrictModel):
    id: UUID
    principal_id: UUID
    institution_id: UUID
    role: Role
    scope_type: ScopeType
    scope_id: UUID


class GrantRequest(StrictModel):
    principal_id: UUID
    role: Role
    scope_type: ScopeType
    scope_id: UUID

    @model_validator(mode="after")
    def admin_scope(self) -> GrantRequest:
        if self.role == Role.UNIVERSITY_ADMIN and self.scope_type != ScopeType.INSTITUTION:
            raise ValueError("university administration requires institution scope")
        return self


class StatusRequest(StrictModel):
    status: PrincipalStatus


class AuthorizationContext(StrictModel):
    schema_version: str = "1.0"
    principal: Principal
    assignments: list[Assignment]


class AssignmentPage(StrictModel):
    items: list[Assignment]
    offset: int
    limit: int


class AuditRecord(StrictModel):
    id: UUID
    institution_id: UUID
    actor_id: UUID | None
    action: str
    object_id: UUID
    request_id: UUID
    created_at: datetime


class AuditPage(StrictModel):
    items: list[AuditRecord]
    offset: int
    limit: int


class Base(DeclarativeBase):
    pass


class TenantRow(Base):
    __tablename__ = "authz_tenants"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PrincipalRow(Base):
    __tablename__ = "authz_principals"
    __table_args__ = (
        UniqueConstraint("institution_id", "id"),
        CheckConstraint("status IN ('active', 'disabled')", name="principal_status"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(ForeignKey("authz_tenants.id"), index=True)
    identity_key: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[str] = mapped_column(String(16), default=PrincipalStatus.ACTIVE)
    sessions_revoked_before_ms: Mapped[int] = mapped_column(BigInteger, default=0)
    sessions_epoch: Mapped[int] = mapped_column(BigInteger, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AssignmentRow(Base):
    __tablename__ = "authz_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["institution_id", "principal_id"],
            ["authz_principals.institution_id", "authz_principals.id"],
        ),
        UniqueConstraint("institution_id", "principal_id", "role", "scope_type", "scope_id"),
        CheckConstraint(
            "role IN ('student','invigilator','reviewer','exam_admin','university_admin')",
            name="assignment_role",
        ),
        CheckConstraint("scope_type IN ('institution','exam','attempt')", name="scope_type"),
        CheckConstraint(
            "scope_type <> 'institution' OR scope_id = institution_id", name="tenant_scope"
        ),
        CheckConstraint(
            "role <> 'university_admin' OR scope_type = 'institution'", name="admin_scope"
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(ForeignKey("authz_tenants.id"), index=True)
    principal_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    role: Mapped[str] = mapped_column(String(24))
    scope_type: Mapped[str] = mapped_column(String(16))
    scope_id: Mapped[UUID] = mapped_column(Uuid)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditRow(Base):
    __tablename__ = "authz_audit"
    __table_args__ = (
        ForeignKeyConstraint(
            ["institution_id", "actor_id"],
            ["authz_principals.institution_id", "authz_principals.id"],
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(ForeignKey("authz_tenants.id"), index=True)
    actor_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    action: Mapped[str] = mapped_column(String(64))
    object_id: Mapped[UUID] = mapped_column(Uuid)
    request_id: Mapped[UUID] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
