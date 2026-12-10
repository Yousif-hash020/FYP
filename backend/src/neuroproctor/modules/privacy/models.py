from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from neuroproctor.common.database import Base


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


class DataCategory(StrEnum):
    BIOMETRIC_REFERENCE = "BIOMETRIC_REFERENCE"
    BIOMETRIC_TELEMETRY = "BIOMETRIC_TELEMETRY"
    MEDIA_RECORDING = "MEDIA_RECORDING"
    ATTEMPT_METADATA = "ATTEMPT_METADATA"
    STUDENT_IDENTIFIER = "STUDENT_IDENTIFIER"


class LegalHoldTargetType(StrEnum):
    ATTEMPT = "attempt"
    PERSON = "person"
    EXAM = "exam"


class DSRType(StrEnum):
    EXPORT = "EXPORT"
    ERASURE = "ERASURE"
    RECTIFICATION = "RECTIFICATION"


class DSRStatus(StrEnum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"


class DestructionMethod(StrEnum):
    CRYPTO_SHREDDING = "CRYPTO_SHREDDING"
    ZEROIZATION = "ZEROIZATION"
    TOMBSTONE = "TOMBSTONE"


class DestructionEntityType(StrEnum):
    BIOMETRIC_REFERENCE = "BIOMETRIC_REFERENCE"
    MEDIA_RECORDING = "MEDIA_RECORDING"
    ATTEMPT_TELEMETRY = "ATTEMPT_TELEMETRY"
    ENROLLMENT_EMBEDDING = "ENROLLMENT_EMBEDDING"


# Pydantic Schemas


class DataClassificationItem(StrictModel):
    category: DataCategory
    description: str
    default_retention_days: int
    storage_residency: str
    third_party_sharing: bool = False


class DataInventoryResponse(StrictModel):
    classifications: list[DataClassificationItem]
    residency_declared: str
    vendor_isolation_verified: bool
    non_biometric_alternative_supported: bool


class PrivacyPolicyCreate(StrictModel):
    name: Annotated[str, Field(min_length=2, max_length=120)]
    retention_days_recording: int = Field(default=30, ge=1, le=3650)
    retention_days_biometrics: int = Field(default=90, ge=1, le=3650)
    retention_days_telemetry: int = Field(default=180, ge=1, le=3650)
    retention_days_metadata: int = Field(default=365, ge=1, le=3650)
    non_biometric_alternative_available: bool = True
    consent_notice_text: Annotated[str, Field(min_length=20)]


class PrivacyPolicy(StrictModel):
    id: UUID
    institution_id: UUID
    version: int
    name: str
    retention_days_recording: int
    retention_days_biometrics: int
    retention_days_telemetry: int
    retention_days_metadata: int
    non_biometric_alternative_available: bool
    consent_notice_text: str
    is_active: bool
    effective_at: datetime
    created_at: datetime


class LegalHoldCreate(StrictModel):
    target_type: LegalHoldTargetType
    target_id: UUID
    case_reference: Annotated[str, Field(min_length=2, max_length=120)]
    reason: Annotated[str, Field(min_length=5)]


class LegalHold(StrictModel):
    id: UUID
    institution_id: UUID
    target_type: LegalHoldTargetType
    target_id: UUID
    case_reference: str
    reason: str
    placed_by: UUID
    is_active: bool
    created_at: datetime
    released_at: datetime | None
    released_by: UUID | None


class DSRCreate(StrictModel):
    request_type: DSRType
    subject_id: UUID
    details: dict[str, Any] = Field(default_factory=dict)


class DSRProcessRequest(StrictModel):
    action: str = Field(pattern=r"^(approve|reject)$")
    rejection_reason: str | None = None


class DSR(StrictModel):
    id: UUID
    institution_id: UUID
    subject_id: UUID
    request_type: DSRType
    status: DSRStatus
    details: dict[str, Any]
    rejection_reason: str | None
    export_data: dict[str, Any] | None
    requested_by: UUID
    processed_by: UUID | None
    requested_at: datetime
    completed_at: datetime | None


class DestructionLog(StrictModel):
    id: UUID
    institution_id: UUID
    dsr_id: UUID | None
    entity_type: DestructionEntityType
    entity_id: UUID
    destruction_method: DestructionMethod
    key_fingerprint: str
    actor_id: UUID
    verification_hash: str
    destroyed_at: datetime


class RetentionEvaluationResponse(StrictModel):
    records_evaluated: int
    records_expired: int
    records_held: int
    records_purged: int
    evaluated_at: datetime


# SQLAlchemy Rows


class PrivacyPolicyRow(Base):
    __tablename__ = "privacy_policies"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(
        ForeignKey("authz_tenants.id", ondelete="CASCADE"), index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    retention_days_recording: Mapped[int] = mapped_column(Integer, default=30)
    retention_days_biometrics: Mapped[int] = mapped_column(Integer, default=90)
    retention_days_telemetry: Mapped[int] = mapped_column(Integer, default=180)
    retention_days_metadata: Mapped[int] = mapped_column(Integer, default=365)
    non_biometric_alternative_available: Mapped[bool] = mapped_column(Boolean, default=True)
    consent_notice_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )

    __table_args__ = (
        UniqueConstraint("institution_id", "version", name="uq_privacy_policy_inst_version"),
    )


class PrivacyLegalHoldRow(Base):
    __tablename__ = "privacy_legal_holds"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(
        ForeignKey("authz_tenants.id", ondelete="CASCADE"), index=True
    )
    target_type: Mapped[str] = mapped_column(String(32), nullable=False)
    target_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    case_reference: Mapped[str] = mapped_column(String(120), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    placed_by: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    released_by: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)


class PrivacyDSRRequestRow(Base):
    __tablename__ = "privacy_dsr_requests"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(
        ForeignKey("authz_tenants.id", ondelete="CASCADE"), index=True
    )
    subject_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    request_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default=DSRStatus.PENDING)
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    export_data: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    requested_by: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    processed_by: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PrivacyDestructionLogRow(Base):
    __tablename__ = "privacy_destruction_logs"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(
        ForeignKey("authz_tenants.id", ondelete="CASCADE"), index=True
    )
    dsr_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("privacy_dsr_requests.id", ondelete="SET NULL"), nullable=True
    )
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    destruction_method: Mapped[str] = mapped_column(String(32), nullable=False)
    key_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    verification_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    destroyed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
