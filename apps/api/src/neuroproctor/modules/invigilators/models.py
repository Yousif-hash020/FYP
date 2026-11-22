"""Database models and Pydantic schemas for Invigilator Account Management."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from neuroproctor.common.database import Base


# =============================================================================
# 1. SQLAlchemy ORM Models
# =============================================================================

class InvigilatorCredentialRow(Base):
    """Persistent Invigilator credential, lifecycle status, and security state."""

    __tablename__ = "invigilator_credentials"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    invigilator_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("demo_invigilators.id", ondelete="SET NULL"), nullable=True, index=True
    )
    institution_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_institutions.id"), index=True, nullable=False
    )
    staff_number: Mapped[str] = mapped_column(String(64), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    department: Mapped[str | None] = mapped_column(String(120), nullable=True)
    role: Mapped[str] = mapped_column(String(32), default="invigilator", nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="INVITED", nullable=False
    )  # INVITED, PENDING_ACTIVATION, ACTIVE, DISABLED, SUSPENDED
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("institution_id", "email", name="uq_invig_inst_email"),
        UniqueConstraint("institution_id", "staff_number", name="uq_invig_inst_staff_number"),
    )

    def to_pydantic(self, assigned_sessions_count: int = 0) -> InvigilatorProfile:
        return InvigilatorProfile(
            id=self.id,
            invigilator_id=self.invigilator_id,
            institution_id=self.institution_id,
            staff_number=self.staff_number,
            email=self.email,
            full_name=self.full_name,
            department=self.department,
            role=self.role,
            status=self.status,
            assigned_sessions_count=assigned_sessions_count,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )


class InvigilatorInvitationRow(Base):
    """Secure invitation tokens for invigilator account onboarding."""

    __tablename__ = "invigilator_invitations"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    invigilator_credential_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("invigilator_credentials.id", ondelete="CASCADE"), index=True, nullable=False
    )
    institution_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_institutions.id"), index=True, nullable=False
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="PENDING", nullable=False
    )  # PENDING, ACCEPTED, EXPIRED, REVOKED
    created_by: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# =============================================================================
# 2. Pydantic Schemas
# =============================================================================

class InvigilatorProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    invigilator_id: UUID | None = None
    institution_id: UUID
    staff_number: str
    email: str
    full_name: str
    department: str | None = None
    role: str = "invigilator"
    status: str
    assigned_sessions_count: int = 0
    created_at: datetime
    updated_at: datetime


class CreateInvigilatorRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=255)
    email: str = Field(min_length=5, max_length=255)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    staff_number: str | None = Field(default=None, max_length=64)
    department: str | None = Field(default=None, max_length=120)


class UpdateInvigilatorRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    department: str | None = Field(default=None, max_length=120)
    staff_number: str | None = Field(default=None, min_length=2, max_length=64)


class SetInvigilatorStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ACTIVE", "DISABLED", "SUSPENDED"]


class AcceptInvitationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=16, max_length=128)
    password: str = Field(min_length=12, max_length=128)


class InvitationDetailsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str
    full_name: str
    institution_id: UUID
    expires_at: datetime
    status: str


class ChangePasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=12, max_length=128)


class AdminResetInvigilatorPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    new_password: str = Field(min_length=12, max_length=128)


class InvigilatorPageResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[InvigilatorProfile]
    total: int
    offset: int
    limit: int


class InvigilatorCreateResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile: InvigilatorProfile
    message: str
    invitation_token: str | None = None


class InvigilatorReinviteResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile: InvigilatorProfile
    message: str
    invitation_token: str | None = None

