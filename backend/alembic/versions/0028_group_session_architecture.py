"""Additive migration for Group-Based Examination Session Architecture.

Revision ID: 0028
Revises: 0027
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None

GROUP_TABLES = (
    "student_session_events",
    "session_participants",
    "group_sessions",
)


def upgrade() -> None:
    # 1. group_sessions
    op.create_table(
        "group_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("demo_institutions.id"),
            index=True,
            nullable=False,
        ),
        sa.Column("session_code", sa.String(32), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column(
            "exam_id",
            sa.Uuid(),
            sa.ForeignKey("demo_exams.id"),
            index=True,
            nullable=False,
        ),
        sa.Column("exam_title", sa.String(120), nullable=False),
        sa.Column(
            "course_id",
            sa.Uuid(),
            sa.ForeignKey("demo_courses.id"),
            nullable=False,
        ),
        sa.Column("course_code", sa.String(32), nullable=False),
        sa.Column(
            "primary_invigilator_id",
            sa.Uuid(),
            sa.ForeignKey("demo_invigilators.id"),
            nullable=False,
        ),
        sa.Column("primary_invigilator_name", sa.String(120), nullable=False),
        sa.Column("scheduled_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("scheduled_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actual_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actual_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(32), default="SCHEDULED", nullable=False),
        sa.Column("is_demo", sa.Boolean(), default=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("institution_id", "session_code", name="uq_group_session_code"),
    )

    # 2. session_participants
    op.create_table(
        "session_participants",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("demo_institutions.id"),
            index=True,
            nullable=False,
        ),
        sa.Column(
            "group_session_id",
            sa.Uuid(),
            sa.ForeignKey("group_sessions.id", ondelete="CASCADE"),
            index=True,
            nullable=False,
        ),
        sa.Column(
            "student_id",
            sa.Uuid(),
            sa.ForeignKey("demo_students.id"),
            index=True,
            nullable=False,
        ),
        sa.Column("student_name", sa.String(120), nullable=False),
        sa.Column("student_number", sa.String(32), nullable=False),
        sa.Column("join_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("leave_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attendance_status", sa.String(32), default="SCHEDULED", nullable=False),
        sa.Column("individual_monitoring_status", sa.String(32), default="ACTIVE", nullable=False),
        sa.Column(
            "individual_report_id",
            sa.Uuid(),
            sa.ForeignKey("demo_reports.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("individual_report_code", sa.String(64), nullable=True),
        sa.Column("compliance_score", sa.Float(), default=1.0, nullable=False),
        sa.Column("total_events", sa.Integer(), default=0, nullable=False),
        sa.Column("critical_events", sa.Integer(), default=0, nullable=False),
        sa.Column("is_demo", sa.Boolean(), default=True, nullable=False),
        sa.UniqueConstraint("group_session_id", "student_id", name="uq_group_participant_student"),
    )

    # 3. student_session_events
    op.create_table(
        "student_session_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("demo_institutions.id"),
            index=True,
            nullable=False,
        ),
        sa.Column(
            "group_session_id",
            sa.Uuid(),
            sa.ForeignKey("group_sessions.id", ondelete="CASCADE"),
            index=True,
            nullable=False,
        ),
        sa.Column(
            "participant_id",
            sa.Uuid(),
            sa.ForeignKey("session_participants.id", ondelete="CASCADE"),
            index=True,
            nullable=False,
        ),
        sa.Column(
            "student_id",
            sa.Uuid(),
            sa.ForeignKey("demo_students.id"),
            index=True,
            nullable=False,
        ),
        sa.Column("event_code", sa.String(64), nullable=False),
        sa.Column("timestamp_offset_seconds", sa.Float(), nullable=False),
        sa.Column("wall_clock_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("bounding_box", sa.JSON(), nullable=True),
        sa.Column("description", sa.String(500), nullable=False),
        sa.Column("evidence_frame_url", sa.String(500), nullable=True),
        sa.Column("is_demo", sa.Boolean(), default=True, nullable=False),
        sa.UniqueConstraint("institution_id", "event_code", name="uq_student_session_event_code"),
    )


def downgrade() -> None:
    for table in GROUP_TABLES:
        op.drop_table(table)
