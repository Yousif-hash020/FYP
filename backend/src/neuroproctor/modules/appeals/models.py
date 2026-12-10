"""SQLAlchemy persistence models for review decisions, counterevidence, and appeals."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from neuroproctor.common.database import Base


def now() -> datetime:
    return datetime.now(UTC)


class ReviewDecisionRow(Base):
    """Authoritative review decision issued by an assigned human reviewer."""

    __tablename__ = "review_decisions"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    incident_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("incidents.id"), nullable=False)
    reviewer_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    benign_category: Mapped[str | None] = mapped_column(String(48), nullable=True)
    policy_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    findings: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, nullable=False
    )


class StudentCounterevidenceRow(Base):
    """Student-submitted statement and attached evidence items."""

    __tablename__ = "student_counterevidence"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    incident_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("incidents.id"), nullable=False)
    student_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    attachments: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, nullable=False
    )


class IncidentAppealRow(Base):
    """Formal appeal against a confirmed infraction or escalation."""

    __tablename__ = "incident_appeals"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    incident_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("incidents.id"), nullable=False)
    student_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    requested_relief: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="SUBMITTED")
    supervisory_reviewer_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    supervisory_verdict: Mapped[str | None] = mapped_column(String(32), nullable=True)
    supervisory_rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    supervisory_decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, nullable=False
    )
