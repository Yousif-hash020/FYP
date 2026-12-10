from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Integer,
    LargeBinary,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from neuroproctor.common.database import Base
from neuroproctor.modules.attempts.evidence_access import RecordingSource

RecordingState = Literal[
    "REQUESTED", "RECORDING", "COMPLETE", "PARTIAL", "FAILED", "DELETING", "DELETED"
]


def now() -> datetime:
    return datetime.now(UTC)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class RecordingCreate(StrictModel):
    command_id: UUID
    policy_version: int = Field(strict=True, ge=1)
    source: RecordingSource
    duration_seconds: int = Field(default=20, strict=True, ge=2, le=60)


class RecordingCommand(StrictModel):
    command_id: UUID
    expected_revision: int = Field(strict=True, ge=1)


class RecordingHold(RecordingCommand):
    held: bool = Field(strict=True)


class Recording(StrictModel):
    id: UUID
    attempt_id: UUID
    exam_id: UUID
    source: Literal["camera", "screen_share", "retired"]
    state: RecordingState
    revision: int
    policy_version: int
    created_at: datetime
    started_at: datetime | None
    ended_at: datetime | None
    deadline: datetime
    retention_until: datetime
    legal_hold: bool
    duration_seconds: int
    error_code: str | None
    segment_count: int
    authenticity: Literal["NOT_ATTESTED"] = "NOT_ATTESTED"
    analysis: Literal["NOT_ANALYZED"] = "NOT_ANALYZED"


class RecordingPage(StrictModel):
    items: list[Recording]
    offset: int
    limit: int


class RecordingNotice(StrictModel):
    source: RecordingSource
    state: RecordingState
    deadline: datetime


class EvidenceSegment(StrictModel):
    id: UUID
    recording_id: UUID
    media_type: Literal["video/webm"]
    start_ms: int
    end_ms: int
    captured_at: datetime
    bytes: int
    sha256: str


class ReplayGrant(StrictModel):
    id: UUID
    expires_at: datetime
    path: str


class RecordingRow(Base):
    __tablename__ = "evidence_recordings"
    __table_args__ = (
        UniqueConstraint("institution_id", "id"),
        UniqueConstraint("institution_id", "actor_id", "command_id"),
        ForeignKeyConstraint(
            ["institution_id", "attempt_id", "exam_id", "student_id"],
            [
                "attempts_attempts.institution_id",
                "attempts_attempts.id",
                "attempts_attempts.exam_id",
                "attempts_attempts.student_id",
            ],
        ),
        ForeignKeyConstraint(
            ["institution_id", "actor_id"],
            ["authz_principals.institution_id", "authz_principals.id"],
        ),
        CheckConstraint("source IN ('camera','microphone','screen_share')"),
        CheckConstraint(
            "state IN ('REQUESTED','RECORDING','COMPLETE','PARTIAL','FAILED','DELETING','DELETED')"
        ),
        CheckConstraint(
            "revision > 0 AND policy_version > 0 AND duration_seconds BETWEEN 2 AND 60"
        ),
        CheckConstraint("length(payload_hash) = 64"),
        CheckConstraint("retention_until > created_at AND deadline > created_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    attempt_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    exam_id: Mapped[UUID] = mapped_column(Uuid)
    student_id: Mapped[UUID] = mapped_column(Uuid)
    actor_id: Mapped[UUID] = mapped_column(Uuid)
    command_id: Mapped[UUID] = mapped_column(Uuid)
    payload_hash: Mapped[str] = mapped_column(String(64))
    owner_session: Mapped[bytes] = mapped_column(LargeBinary)
    source: Mapped[str] = mapped_column(String(16))
    policy_version: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(16), default="REQUESTED")
    revision: Mapped[int] = mapped_column(Integer, default=1)
    duration_seconds: Mapped[int] = mapped_column(Integer)
    legal_hold: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    retention_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    error_code: Mapped[str | None] = mapped_column(String(40), nullable=True)


class SegmentRow(Base):
    __tablename__ = "evidence_segments"
    __table_args__ = (
        UniqueConstraint("institution_id", "id", "recording_id"),
        ForeignKeyConstraint(
            ["institution_id", "recording_id"],
            ["evidence_recordings.institution_id", "evidence_recordings.id"],
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    recording_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    manifest: Mapped[dict[str, object]] = mapped_column(JSONB)
    signature: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ReplayRow(Base):
    __tablename__ = "evidence_replay_grants"
    __table_args__ = (
        ForeignKeyConstraint(
            ["institution_id", "segment_id", "recording_id"],
            [
                "evidence_segments.institution_id",
                "evidence_segments.id",
                "evidence_segments.recording_id",
            ],
        ),
        ForeignKeyConstraint(
            ["institution_id", "actor_id"],
            ["authz_principals.institution_id", "authz_principals.id"],
        ),
        CheckConstraint("length(session_fingerprint) = 64"),
        CheckConstraint(
            "expires_at > created_at AND expires_at <= created_at + interval '60 seconds'"
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    recording_id: Mapped[UUID] = mapped_column(Uuid)
    segment_id: Mapped[UUID] = mapped_column(Uuid)
    actor_id: Mapped[UUID] = mapped_column(Uuid)
    session_fingerprint: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ReceiptRow(Base):
    __tablename__ = "evidence_receipts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["institution_id", "recording_id"],
            ["evidence_recordings.institution_id", "evidence_recordings.id"],
        ),
        ForeignKeyConstraint(
            ["institution_id", "actor_id"],
            ["authz_principals.institution_id", "authz_principals.id"],
        ),
    )
    institution_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    actor_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    command_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    recording_id: Mapped[UUID] = mapped_column(Uuid)
    payload_hash: Mapped[str] = mapped_column(String(64))
