"""Persistent database storage for Demo University entities and RAG knowledge base.

Revision ID: 0027
Revises: 0026
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None

TABLES = (
    "rag_knowledge_chunks",
    "rag_knowledge_docs",
    "demo_reports",
    "demo_ai_events",
    "demo_sessions",
    "demo_exams",
    "demo_courses",
    "demo_administrators",
    "demo_invigilators",
    "demo_students",
    "demo_institutions",
)


def upgrade() -> None:
    # 1. demo_institutions
    op.create_table(
        "demo_institutions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("code", sa.String(32), unique=True, nullable=False),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("is_demo", sa.Boolean(), default=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    # 2. demo_students
    op.create_table(
        "demo_students",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("demo_institutions.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("student_number", sa.String(32), nullable=False),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("department", sa.String(120), nullable=False),
        sa.Column("program", sa.String(120), nullable=False),
        sa.Column("year_of_study", sa.Integer(), nullable=False),
        sa.Column("biometric_enrolled", sa.Boolean(), default=True, nullable=False),
        sa.Column("compliance_rating", sa.Float(), default=0.98, nullable=False),
        sa.Column("enrolled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_demo", sa.Boolean(), default=True, nullable=False),
        sa.UniqueConstraint("institution_id", "student_number", name="uq_demo_student_number"),
    )

    # 3. demo_invigilators
    op.create_table(
        "demo_invigilators",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("demo_institutions.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("staff_number", sa.String(32), nullable=False),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("department", sa.String(120), nullable=False),
        sa.Column("assigned_exams_count", sa.Integer(), default=0, nullable=False),
        sa.Column("is_demo", sa.Boolean(), default=True, nullable=False),
        sa.UniqueConstraint("institution_id", "staff_number", name="uq_demo_invig_staff_number"),
    )

    # 4. demo_administrators
    op.create_table(
        "demo_administrators",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("demo_institutions.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("staff_number", sa.String(32), nullable=False),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column("is_demo", sa.Boolean(), default=True, nullable=False),
        sa.UniqueConstraint("institution_id", "staff_number", name="uq_demo_admin_staff_number"),
    )

    # 5. demo_courses
    op.create_table(
        "demo_courses",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("demo_institutions.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("department", sa.String(120), nullable=False),
        sa.Column("credits", sa.Integer(), nullable=False),
        sa.Column("term", sa.String(32), nullable=False),
        sa.Column("is_demo", sa.Boolean(), default=True, nullable=False),
        sa.UniqueConstraint("institution_id", "code", name="uq_demo_course_code"),
    )

    # 6. demo_exams
    op.create_table(
        "demo_exams",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("demo_institutions.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("course_id", sa.Uuid(), sa.ForeignKey("demo_courses.id"), nullable=False),
        sa.Column("course_code", sa.String(32), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("scheduled_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("scheduled_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "invigilator_id", sa.Uuid(), sa.ForeignKey("demo_invigilators.id"), nullable=False
        ),
        sa.Column("invigilator_name", sa.String(120), nullable=False),
        sa.Column("ruleset", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("is_demo", sa.Boolean(), default=True, nullable=False),
    )

    # 7. demo_sessions
    op.create_table(
        "demo_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("demo_institutions.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("session_code", sa.String(32), nullable=False),
        sa.Column("exam_id", sa.Uuid(), sa.ForeignKey("demo_exams.id"), nullable=False),
        sa.Column("exam_title", sa.String(120), nullable=False),
        sa.Column("course_code", sa.String(32), nullable=False),
        sa.Column("student_id", sa.Uuid(), sa.ForeignKey("demo_students.id"), nullable=False),
        sa.Column("student_name", sa.String(120), nullable=False),
        sa.Column("student_number", sa.String(32), nullable=False),
        sa.Column(
            "invigilator_id", sa.Uuid(), sa.ForeignKey("demo_invigilators.id"), nullable=False
        ),
        sa.Column("invigilator_name", sa.String(120), nullable=False),
        sa.Column("scenario_type", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_seconds", sa.Float(), nullable=False),
        sa.Column("total_events", sa.Integer(), default=0, nullable=False),
        sa.Column("critical_events", sa.Integer(), default=0, nullable=False),
        sa.Column("compliance_score", sa.Float(), default=1.0, nullable=False),
        sa.Column("video_url", sa.String(500), nullable=False),
        sa.Column("video_duration_seconds", sa.Float(), nullable=False),
        sa.Column("human_review_status", sa.String(32), nullable=False),
        sa.Column("human_decision_notes", sa.String(1000), nullable=True),
        sa.Column("is_demo", sa.Boolean(), default=True, nullable=False),
        sa.UniqueConstraint("institution_id", "session_code", name="uq_demo_session_code"),
    )

    # 8. demo_ai_events
    op.create_table(
        "demo_ai_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("demo_institutions.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("event_code", sa.String(64), nullable=False),
        sa.Column(
            "session_id",
            sa.Uuid(),
            sa.ForeignKey("demo_sessions.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("timestamp_offset_seconds", sa.Float(), nullable=False),
        sa.Column("wall_clock_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("bounding_box", sa.JSON(), nullable=True),
        sa.Column("description", sa.String(500), nullable=False),
        sa.Column("evidence_frame_url", sa.String(500), nullable=True),
        sa.Column("is_demo", sa.Boolean(), default=True, nullable=False),
        sa.UniqueConstraint("institution_id", "event_code", name="uq_demo_event_code"),
    )

    # 9. demo_reports
    op.create_table(
        "demo_reports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("demo_institutions.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("report_code", sa.String(64), nullable=False),
        sa.Column(
            "session_id",
            sa.Uuid(),
            sa.ForeignKey("demo_sessions.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("student_id", sa.Uuid(), sa.ForeignKey("demo_students.id"), nullable=False),
        sa.Column("student_name", sa.String(120), nullable=False),
        sa.Column("exam_id", sa.Uuid(), sa.ForeignKey("demo_exams.id"), nullable=False),
        sa.Column("exam_title", sa.String(120), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sections", sa.JSON(), nullable=False),
        sa.Column("ai_summary", sa.Text(), nullable=False),
        sa.Column("compliance_score", sa.Float(), nullable=False),
        sa.Column("human_status", sa.String(32), nullable=False),
        sa.Column("is_demo", sa.Boolean(), default=True, nullable=False),
        sa.UniqueConstraint("institution_id", "report_code", name="uq_demo_report_code"),
    )

    # 10. rag_knowledge_docs
    op.create_table(
        "rag_knowledge_docs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("demo_institutions.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("doc_id", sa.String(64), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("scope", sa.String(32), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("last_updated", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_demo", sa.Boolean(), default=True, nullable=False),
        sa.UniqueConstraint("institution_id", "doc_id", name="uq_rag_doc_id"),
    )

    # 11. rag_knowledge_chunks
    op.create_table(
        "rag_knowledge_chunks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("demo_institutions.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("doc_id", sa.String(64), nullable=False, index=True),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("scope", sa.String(32), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", sa.JSON(), nullable=True),
        sa.Column("is_demo", sa.Boolean(), default=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("institution_id", "doc_id", "chunk_index", name="uq_rag_chunk_id"),
    )


def downgrade() -> None:
    for table in TABLES:
        op.drop_table(table)
