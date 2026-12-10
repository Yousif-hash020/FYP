from __future__ import annotations

import unicodedata
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from neuroproctor.common.database import Base


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


Text = Annotated[str, Field(min_length=1, max_length=120)]


def safe_text(value: str) -> str:
    if any(unicodedata.category(c).startswith("C") for c in value):
        raise ValueError("Control characters are not permitted")
    return value


class VerificationSettings(StrictModel):
    """Owning exam policy metadata; enabling this supplies no capture/model capability."""

    enabled: bool = Field(default=False, strict=True)
    notice_text: str = Field(min_length=20, max_length=4000)
    basis_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    approved_until: AwareDatetime | None = None
    cadence_seconds: int = Field(default=300, strict=True, ge=30, le=3600)
    cooldown_seconds: int = Field(default=15, strict=True, ge=1, le=300)
    max_attempts: int = Field(default=3, strict=True, ge=1, le=3)
    request_ttl_seconds: int = Field(default=30, strict=True, ge=5, le=60)

    _notice = field_validator("notice_text")(safe_text)

    @field_validator("approved_until", mode="before")
    @classmethod
    def explicit_expiry(cls, value: object) -> object:
        if value is not None and not isinstance(value, (str, datetime)):
            raise ValueError("An explicit aware expiry is required")
        return value

    @field_validator("approved_until")
    @classmethod
    def expiry_utc(cls, value: datetime | None) -> datetime | None:
        return value.astimezone(UTC) if value is not None else None

    @model_validator(mode="after")
    def enabled_basis(self) -> VerificationSettings:
        if self.enabled and (self.basis_sha256 is None or self.approved_until is None):
            raise ValueError("Verification requires a declared processing basis and expiry")
        return self


class PadSettings(StrictModel):
    """Separate PAD metadata declaration; it supplies no media or model capability."""

    enabled: bool = Field(default=False, strict=True)
    notice_text: str = Field(min_length=20, max_length=4000)
    basis_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    approved_until: AwareDatetime | None = None

    _notice = field_validator("notice_text")(safe_text)

    @field_validator("approved_until", mode="before")
    @classmethod
    def explicit_expiry(cls, value: object) -> object:
        if value is not None and not isinstance(value, (str, datetime)):
            raise ValueError("An explicit aware expiry is required")
        return value

    @field_validator("approved_until")
    @classmethod
    def expiry_utc(cls, value: datetime | None) -> datetime | None:
        return value.astimezone(UTC) if value is not None else None

    @model_validator(mode="after")
    def enabled_basis(self) -> PadSettings:
        if self.enabled and (self.basis_sha256 is None or self.approved_until is None):
            raise ValueError("PAD metadata requires a declared processing basis and expiry")
        return self


class MonitoringPolicy(StrictModel):
    schema_version: Literal["1.0"] = "1.0"
    camera_required: bool = Field(default=True, strict=True)
    screen_required: bool = Field(default=False, strict=True)
    live_requests_allowed: bool = Field(default=False, strict=True)
    recording_allowed: bool = Field(default=False, strict=True)
    recording_notice: str | None = Field(default=None, min_length=1, max_length=500)
    recording_retention_days: int = Field(default=7, strict=True, ge=1, le=30)
    supervised_alternative: bool = Field(default=True, strict=True)
    allowed_tools: list[Text] = Field(default_factory=list, max_length=20)
    coverage_notice: str = Field(min_length=1, max_length=500)
    verification: VerificationSettings | None = None
    presentation_attack: PadSettings | None = None

    _notice = field_validator("coverage_notice")(safe_text)

    @field_validator("recording_notice")
    @classmethod
    def recording_text(cls, value: str | None) -> str | None:
        return safe_text(value) if value is not None else None

    @model_validator(mode="after")
    def recording_disclosure(self) -> MonitoringPolicy:
        if self.recording_allowed and not self.recording_notice:
            raise ValueError("Recording requires a conspicuous disclosed notice")
        return self

    @field_validator("supervised_alternative")
    @classmethod
    def alternative_required(cls, value: bool) -> bool:
        if not value:
            raise ValueError("A supervised alternative must remain available")
        return value

    @field_validator("allowed_tools")
    @classmethod
    def tools(cls, values: list[str]) -> list[str]:
        if len({v.casefold() for v in values}) != len(values):
            raise ValueError("Duplicate tools are not permitted")
        return [safe_text(v) for v in values]


def stored_monitoring_policy(value: dict[str, Any]) -> MonitoringPolicy:
    """Read immutable pre-removal policy history without reviving audio authority.

    New request contracts remain extra-forbid. Only the owning persistence read
    boundary discards the retired field; rows and accepted evidence stay intact.
    """
    return MonitoringPolicy.model_validate(
        {key: item for key, item in value.items() if key != "microphone_required"}
    )


class ExamSchedule(StrictModel):
    title: Text
    course: Text
    start_at: datetime
    end_at: datetime

    _names = field_validator("title", "course")(safe_text)

    @field_validator("start_at", "end_at", mode="before")
    @classmethod
    def explicit_datetime(cls, value: object) -> object:
        if not isinstance(value, (str, datetime)):
            raise ValueError("An explicit timezone datetime is required")
        return value

    @field_validator("start_at", "end_at")
    @classmethod
    def utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("An explicit timezone is required")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def interval(self) -> ExamSchedule:
        if not timedelta(minutes=1) <= self.end_at - self.start_at <= timedelta(hours=8):
            raise ValueError("Exam duration must be between one minute and eight hours")
        return self


def require_current_verification_basis(policy: MonitoringPolicy) -> None:
    settings = policy.verification
    if (
        settings
        and settings.enabled
        and (settings.approved_until is None or settings.approved_until <= datetime.now(UTC))
    ):
        raise ValueError("New enabled verification policies require a current declared basis")


def require_current_pad_basis(policy: MonitoringPolicy) -> None:
    settings = policy.presentation_attack
    if (
        settings
        and settings.enabled
        and (settings.approved_until is None or settings.approved_until <= datetime.now(UTC))
    ):
        raise ValueError("New enabled PAD policies require a current declared basis")


class ExamCreate(ExamSchedule):
    policy: MonitoringPolicy

    @model_validator(mode="after")
    def current_verification_basis(self) -> ExamCreate:
        require_current_verification_basis(self.policy)
        require_current_pad_basis(self.policy)
        return self


class ExamUpdate(ExamSchedule):
    expected_revision: int = Field(ge=1, strict=True)


class RevisionRequest(StrictModel):
    expected_revision: int = Field(ge=1, strict=True)


class PolicyWrite(RevisionRequest):
    policy: MonitoringPolicy

    @model_validator(mode="after")
    def current_verification_basis(self) -> PolicyWrite:
        require_current_verification_basis(self.policy)
        require_current_pad_basis(self.policy)
        return self


class RosterEnrollment(RevisionRequest):
    roster_id: UUID


class PolicyVersion(StrictModel):
    version: int
    policy: MonitoringPolicy
    created_at: datetime


class Exam(ExamSchedule):
    id: UUID
    institution_id: UUID
    status: Literal["draft", "published", "closed"]
    revision: int
    policy_version: int
    policy: MonitoringPolicy
    invigilator_id: UUID | None = None
    invigilator_name: str | None = None
    timezone: str | None = None
    participant_count: int | None = None


class ExamPage(StrictModel):
    items: list[Exam]
    offset: int
    limit: int


class PolicyPage(StrictModel):
    items: list[PolicyVersion]
    offset: int
    limit: int


class ParticipantPage(StrictModel):
    principal_ids: list[UUID]
    offset: int
    limit: int


def now() -> datetime:
    return datetime.now(UTC)


class ExamRow(Base):
    __tablename__ = "exams_exams"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(ForeignKey("authz_tenants.id"), index=True)
    title: Mapped[str] = mapped_column(String(120))
    course: Mapped[str] = mapped_column(String(120))
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), default="draft")
    revision: Mapped[int] = mapped_column(Integer, default=1)
    policy_version: Mapped[int] = mapped_column(Integer, default=1)
    __table_args__ = (
        UniqueConstraint("institution_id", "id"),
        ForeignKeyConstraint(
            ["institution_id", "id", "policy_version"],
            ["exams_policies.institution_id", "exams_policies.exam_id", "exams_policies.version"],
            name="fk_exams_current_policy",
            use_alter=True,
            deferrable=True,
            initially="DEFERRED",
        ),
        CheckConstraint("status IN ('draft','published','closed')"),
        CheckConstraint("revision > 0 AND policy_version > 0"),
        CheckConstraint(
            "end_at >= start_at + interval '1 minute' AND end_at <= start_at + interval '8 hours'"
        ),
    )


class PolicyRow(Base):
    __tablename__ = "exams_policies"
    institution_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    exam_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    policy: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (
        ForeignKeyConstraint(
            ["institution_id", "exam_id"], ["exams_exams.institution_id", "exams_exams.id"]
        ),
        CheckConstraint("version > 0"),
    )


class EnrollmentRow(Base):
    __tablename__ = "exams_enrollments"
    institution_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    exam_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    principal_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    __table_args__ = (
        ForeignKeyConstraint(
            ["institution_id", "exam_id"], ["exams_exams.institution_id", "exams_exams.id"]
        ),
        ForeignKeyConstraint(
            ["institution_id", "principal_id"],
            ["authz_principals.institution_id", "authz_principals.id"],
        ),
    )


class InvigilatorRow(Base):
    __tablename__ = "exams_invigilators"
    institution_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    exam_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    principal_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    __table_args__ = (
        ForeignKeyConstraint(
            ["institution_id", "exam_id"], ["exams_exams.institution_id", "exams_exams.id"]
        ),
        ForeignKeyConstraint(
            ["institution_id", "principal_id"],
            ["authz_principals.institution_id", "authz_principals.id"],
        ),
    )
