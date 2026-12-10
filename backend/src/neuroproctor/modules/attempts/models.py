from __future__ import annotations

import unicodedata
from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from neuroproctor.common.database import Base
from neuroproctor.modules.exams.models import Exam


def now() -> datetime:
    return datetime.now(UTC)


class State(StrEnum):
    CREATED = "CREATED"
    CHECK_IN = "CHECK_IN"
    READY = "READY"
    ACTIVE = "ACTIVE"
    DISCONNECTED = "DISCONNECTED"
    INTERRUPTED = "INTERRUPTED"
    SUBMITTED = "SUBMITTED"
    ENDED = "ENDED"


FINAL = {State.SUBMITTED, State.ENDED}


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Command(StrictModel):
    command_id: UUID
    expected_revision: int = Field(ge=1, strict=True)


class JoinRequest(StrictModel):
    pass


class StudentCommand(Command):
    device_id: UUID
    lease_generation: int = Field(ge=1, strict=True)
    policy_version: int | None = Field(default=None, ge=1, strict=True)
    path: Literal["standard", "supervised"] | None = None


class Attempt(StrictModel):
    id: UUID
    institution_id: UUID
    exam_id: UUID
    student_id: UUID
    state: State
    effective_state: State
    revision: int
    lease_generation: int
    path: Literal["standard", "supervised"]
    alternative_approved: bool
    acknowledged_policy_version: int | None
    current_policy_version: int
    acknowledgement_current: bool
    created_at: datetime
    started_at: datetime | None
    ended_at: datetime | None
    last_seen_at: datetime | None
    server_time: datetime
    exam: Exam
    coverage: Literal["NOT_ANALYZED"] = "NOT_ANALYZED"
    identity_verification: Literal["NOT_IMPLEMENTED"] = "NOT_IMPLEMENTED"
    media_capture: Literal["NOT_IMPLEMENTED"] = "NOT_IMPLEMENTED"


class AttemptPage(StrictModel):
    items: list[Attempt]
    offset: int
    limit: int


class Event(StrictModel):
    id: UUID
    from_state: State
    to_state: State
    reason: str
    created_at: datetime


class EventPage(StrictModel):
    items: list[Event]
    offset: int
    limit: int


class AttemptRow(Base):
    __tablename__ = "attempts_attempts"
    __table_args__ = (
        UniqueConstraint("institution_id", "id"),
        UniqueConstraint("institution_id", "id", "exam_id", "student_id"),
        UniqueConstraint("institution_id", "exam_id", "student_id"),
        ForeignKeyConstraint(
            ["institution_id", "exam_id"], ["exams_exams.institution_id", "exams_exams.id"]
        ),
        ForeignKeyConstraint(
            ["institution_id", "student_id"],
            ["authz_principals.institution_id", "authz_principals.id"],
        ),
        ForeignKeyConstraint(
            ["institution_id", "exam_id", "acknowledged_policy_version"],
            ["exams_policies.institution_id", "exams_policies.exam_id", "exams_policies.version"],
        ),
        CheckConstraint(
            "state IN ('CREATED','CHECK_IN','READY','ACTIVE','DISCONNECTED',"
            "'INTERRUPTED','SUBMITTED','ENDED')"
        ),
        CheckConstraint("resume_state IN ('CHECK_IN','READY','ACTIVE')"),
        CheckConstraint("path IN ('standard','supervised')"),
        CheckConstraint("revision > 0 AND lease_generation > 0"),
        CheckConstraint("started_at IS NULL OR started_at >= created_at"),
        CheckConstraint("ended_at IS NULL OR ended_at >= created_at"),
        CheckConstraint("state NOT IN ('SUBMITTED','ENDED') OR ended_at IS NOT NULL"),
        CheckConstraint("state <> 'ACTIVE' OR started_at IS NOT NULL"),
        CheckConstraint("(device_id IS NULL) = (session_fingerprint IS NULL)"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    exam_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    student_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    state: Mapped[str] = mapped_column(String(16), default=State.CREATED)
    resume_state: Mapped[str] = mapped_column(String(16), default=State.CHECK_IN)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    lease_generation: Mapped[int] = mapped_column(Integer, default=1)
    device_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    session_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    path: Mapped[str] = mapped_column(String(16), default="standard")
    alternative_approved: Mapped[bool] = mapped_column(default=False)
    acknowledged_policy_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AckRow(Base):
    __tablename__ = "attempts_acknowledgements"
    __table_args__ = (
        ForeignKeyConstraint(
            ["institution_id", "attempt_id", "exam_id", "actor_id"],
            [
                "attempts_attempts.institution_id",
                "attempts_attempts.id",
                "attempts_attempts.exam_id",
                "attempts_attempts.student_id",
            ],
        ),
        ForeignKeyConstraint(
            ["institution_id", "exam_id", "policy_version"],
            ["exams_policies.institution_id", "exams_policies.exam_id", "exams_policies.version"],
        ),
        ForeignKeyConstraint(
            ["institution_id", "actor_id"],
            ["authz_principals.institution_id", "authz_principals.id"],
        ),
        CheckConstraint("policy_version > 0"),
    )
    institution_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    attempt_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    policy_version: Mapped[int] = mapped_column(Integer, primary_key=True)
    exam_id: Mapped[UUID] = mapped_column(Uuid)
    actor_id: Mapped[UUID] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class EventRow(Base):
    __tablename__ = "attempts_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["institution_id", "attempt_id"],
            ["attempts_attempts.institution_id", "attempts_attempts.id"],
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    attempt_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    from_state: Mapped[str] = mapped_column(String(16))
    to_state: Mapped[str] = mapped_column(String(16))
    reason: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ReceiptRow(Base):
    __tablename__ = "attempts_receipts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["institution_id", "attempt_id"],
            ["attempts_attempts.institution_id", "attempts_attempts.id"],
        ),
        ForeignKeyConstraint(
            ["institution_id", "actor_id"],
            ["authz_principals.institution_id", "authz_principals.id"],
        ),
    )
    institution_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    attempt_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    command_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    payload_hash: Mapped[str] = mapped_column(String(64))
    actor_id: Mapped[UUID] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class LiveRequestBody(StrictModel):
    command_id: UUID
    kind: Literal["message", "reverification"]
    message: str = Field(min_length=1, max_length=500)

    @field_validator("message")
    @classmethod
    def safe_message(cls, value: str) -> str:
        value = value.strip()
        if not value or any(unicodedata.category(c).startswith("C") for c in value):
            raise ValueError("A nonempty message without control characters is required")
        return value


class LiveRequest(StrictModel):
    id: UUID
    attempt_id: UUID
    kind: Literal["message", "reverification"]
    message: str
    policy_version: int
    created_at: datetime
    expires_at: datetime
    acknowledged_at: datetime | None
    identity_verification: Literal["NOT_PERFORMED"] = "NOT_PERFORMED"


class LiveRequestPage(StrictModel):
    items: list[LiveRequest]
    offset: int
    limit: int


class LiveRequestRow(Base):
    __tablename__ = "attempts_live_requests"
    __table_args__ = (
        ForeignKeyConstraint(
            ["institution_id", "attempt_id"],
            ["attempts_attempts.institution_id", "attempts_attempts.id"],
        ),
        ForeignKeyConstraint(
            ["institution_id", "actor_id"],
            ["authz_principals.institution_id", "authz_principals.id"],
        ),
        UniqueConstraint("institution_id", "attempt_id", "actor_id", "command_id"),
        CheckConstraint("kind IN ('message','reverification')"),
        CheckConstraint("length(message) BETWEEN 1 AND 500"),
        CheckConstraint("policy_version > 0 AND length(payload_hash) = 64"),
        CheckConstraint("expires_at > created_at"),
        CheckConstraint("acknowledged_at IS NULL OR acknowledged_at >= created_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    attempt_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    actor_id: Mapped[UUID] = mapped_column(Uuid)
    command_id: Mapped[UUID] = mapped_column(Uuid)
    payload_hash: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(16))
    message: Mapped[str] = mapped_column(String(500))
    policy_version: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
