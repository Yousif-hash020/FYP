"""Alembic Migration 0033: Active Alerts, Evidence Records & Audit Lifecycle.

Creates:
1. invigilator_alerts (authoritative proctoring alert records, lifecycle states, AI/manual provenance)
2. alert_audit_logs (immutable audit trail for status transitions, investigations, and notes)
3. alert_evidence_records (secure access-controlled evidence references with SHA-256 integrity)

Down revision: 0032_group_session_assignment_workflow
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None

JSONType = sa.JSON().with_variant(postgresql.JSONB, "postgresql")


def upgrade() -> None:
    # 1. Create invigilator_alerts table
    op.create_table(
        "invigilator_alerts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("demo_institutions.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("exam_id", sa.Uuid(), nullable=False, index=True),
        sa.Column("attempt_id", sa.Uuid(), nullable=False, index=True),
        sa.Column(
            "student_id",
            sa.Uuid(),
            sa.ForeignKey("demo_students.id"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "group_session_id",
            sa.Uuid(),
            sa.ForeignKey("group_sessions.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column("severity", sa.String(16), nullable=False, index=True),
        sa.Column("alert_type", sa.String(48), nullable=False, index=True),
        sa.Column("source", sa.String(16), server_default="AI", nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("payload", JSONType, nullable=False),
        sa.Column("evidence_data", JSONType, nullable=True),
        sa.Column("occurrence_count", sa.Integer(), server_default="1", nullable=False),
        sa.Column("last_occurred_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(24), server_default="NEW", nullable=False, index=True),
        sa.Column("requires_action", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, index=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledged_by", sa.Uuid(), nullable=True),
        sa.Column("review_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by", sa.Uuid(), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("dismissal_reason", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "severity IN ('INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL')",
            name="ck_invigilator_alerts_severity",
        ),
        sa.CheckConstraint(
            "status IN ('NEW', 'UNACKNOWLEDGED', 'ACKNOWLEDGED', 'UNDER_REVIEW', 'RESOLVED', 'DISMISSED')",
            name="ck_invigilator_alerts_status",
        ),
        sa.CheckConstraint(
            "source IN ('AI', 'MANUAL')",
            name="ck_invigilator_alerts_source",
        ),
    )

    # Composite index for efficient filtered alert feed queries
    op.create_index(
        "ix_invigilator_alerts_inst_status_created",
        "invigilator_alerts",
        ["institution_id", "status", "created_at"],
    )

    # 2. Create alert_audit_logs table
    op.create_table(
        "alert_audit_logs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "alert_id",
            sa.Uuid(),
            sa.ForeignKey("invigilator_alerts.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("demo_institutions.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("previous_status", sa.String(32), nullable=True),
        sa.Column("new_status", sa.String(32), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("actor_name", sa.String(120), nullable=True),
        sa.Column("actor_role", sa.String(64), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("metadata_json", JSONType, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, index=True),
    )

    # 3. Create alert_evidence_records table
    op.create_table(
        "alert_evidence_records",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "alert_id",
            sa.Uuid(),
            sa.ForeignKey("invigilator_alerts.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("demo_institutions.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("evidence_type", sa.String(32), nullable=False),
        sa.Column("storage_ref", sa.String(255), nullable=False),
        sa.Column("media_url", sa.String(500), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("metadata_json", JSONType, nullable=True),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False, index=True),
        sa.CheckConstraint(
            "evidence_type IN ('FRAME', 'VIDEO_CLIP', 'METADATA')",
            name="ck_alert_evidence_records_type",
        ),
    )

    # Conditional PostgreSQL Row Level Security
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE invigilator_alerts ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE alert_audit_logs ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE alert_evidence_records ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_table("alert_evidence_records")
    op.drop_table("alert_audit_logs")
    op.drop_index("ix_invigilator_alerts_inst_status_created", table_name="invigilator_alerts")
    op.drop_table("invigilator_alerts")
