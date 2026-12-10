"""SQLAlchemy persistence models for visual proctoring observation infrastructure."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, Boolean, DateTime, Float, Integer, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from neuroproctor.common.database import Base


def now() -> datetime:
    return datetime.now(UTC)


class ObservationSessionRow(Base):
    """Active or finalized video observation stream session."""

    __tablename__ = "observation_sessions"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    attempt_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    exam_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    recording_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ACTIVE")
    last_pts: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    frame_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Server-owned only. Public session DTOs and request contracts omit this key.
    worker_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)


class ObservationFrameRow(Base):
    """Immutable per-frame proctoring observation record."""

    __tablename__ = "observation_frames"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    institution_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    attempt_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    segment_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    pts: Mapped[int] = mapped_column(BigInteger, nullable=False)
    timebase_num: Mapped[int] = mapped_column(Integer, nullable=False)
    timebase_den: Mapped[int] = mapped_column(Integer, nullable=False)
    frame_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    person_count: Mapped[int] = mapped_column(Integer, nullable=False)
    primary_present: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    multiple_persons: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    phone_detected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    phone_ownership: Mapped[str] = mapped_column(String(24), nullable=False, default="NONE")
    gaze_direction: Mapped[str] = mapped_column(String(16), nullable=False, default="FORWARD")
    pose_yaw: Mapped[float | None] = mapped_column(Float, nullable=True)
    pose_pitch: Mapped[float | None] = mapped_column(Float, nullable=True)
    pose_roll: Mapped[float | None] = mapped_column(Float, nullable=True)
    uncertainty: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="OBSERVED")
    model_revision: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    details: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, nullable=False
    )
