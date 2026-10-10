from datetime import UTC, datetime
from uuid import UUID, uuid4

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


def now() -> datetime:
    return datetime.now(UTC)


class RoomRow(Base):
    __tablename__ = "media_rooms"
    __table_args__ = (
        UniqueConstraint("institution_id", "id", "attempt_id"),
        UniqueConstraint("institution_id", "attempt_id"),
        ForeignKeyConstraint(
            ["institution_id", "attempt_id"],
            ["attempts_attempts.institution_id", "attempts_attempts.id"],
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    attempt_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class GrantRow(Base):
    __tablename__ = "media_grants"
    __table_args__ = (
        UniqueConstraint("institution_id", "id"),
        UniqueConstraint("institution_id", "actor_id", "command_id"),
        ForeignKeyConstraint(
            ["institution_id", "room_id", "attempt_id"],
            ["media_rooms.institution_id", "media_rooms.id", "media_rooms.attempt_id"],
        ),
        ForeignKeyConstraint(
            ["institution_id", "actor_id"],
            ["authz_principals.institution_id", "authz_principals.id"],
        ),
        CheckConstraint("purpose IN ('student','invigilator')"),
        CheckConstraint("status IN ('ISSUED','REVOKED')"),
        CheckConstraint("lease_generation > 0 AND policy_version > 0"),
        CheckConstraint("length(session_fingerprint) = 64 AND length(payload_hash) = 64"),
        CheckConstraint(
            "expires_at > created_at AND expires_at <= created_at + interval '60 seconds'"
        ),
        CheckConstraint("(purpose = 'student') = (device_id IS NOT NULL)"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    attempt_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    room_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    actor_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    purpose: Mapped[str] = mapped_column(String(16), nullable=False)
    command_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    session_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    device_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    lease_generation: Mapped[int] = mapped_column(Integer, nullable=False)
    policy_version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="ISSUED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
