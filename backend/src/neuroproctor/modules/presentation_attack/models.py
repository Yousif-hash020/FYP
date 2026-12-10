"""Durable PAD choices and immutable metadata receipts; no media or scores."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Integer, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from neuroproctor.common.database import Base


def now() -> datetime:
    return datetime.now(UTC)


class ChoiceRow(Base):
    __tablename__ = "pad_choices"
    institution_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    attempt_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    exam_id: Mapped[UUID] = mapped_column(Uuid)
    student_id: Mapped[UUID] = mapped_column(Uuid)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    choice: Mapped[str | None] = mapped_column(String(16), nullable=True)
    choice_policy_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    choice_revision: Mapped[int] = mapped_column(Integer, default=0)
    choice_notice_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    choice_recorded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    dispatch_count: Mapped[int] = mapped_column(Integer, default=0)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ReceiptRow(Base):
    __tablename__ = "pad_receipts"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(Uuid)
    attempt_id: Mapped[UUID] = mapped_column(Uuid)
    actor_id: Mapped[UUID] = mapped_column(Uuid)
    command_id: Mapped[UUID] = mapped_column(Uuid)
    action: Mapped[str] = mapped_column(String(32))
    payload_sha256: Mapped[str] = mapped_column(String(64))
    revision: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class CheckRow(Base):
    __tablename__ = "pad_checks"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[UUID] = mapped_column(Uuid)
    attempt_id: Mapped[UUID] = mapped_column(Uuid)
    reason: Mapped[str] = mapped_column(String(48))
    request_json: Mapped[dict[str, object]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(
        String(16), default="NOT_ANALYZED", server_default="NOT_ANALYZED"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
