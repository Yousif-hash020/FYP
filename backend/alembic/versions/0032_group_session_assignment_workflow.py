"""Alembic Migration 0032: Group Examination Session & Invigilator Assignment Workflow.

Adds assignment lifecycle columns to group_sessions:
- assignment_status (PENDING, ACCEPTED, DECLINED, REVOKED)
- decline_reason
- assigned_at
- responded_at
- room_location

Creates audit table:
- group_session_assignment_history
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Add assignment workflow columns to group_sessions
    with op.batch_alter_table("group_sessions") as batch_op:
        batch_op.add_column(
            sa.Column(
                "assignment_status",
                sa.String(32),
                server_default="PENDING",
                nullable=False,
            )
        )
        batch_op.add_column(sa.Column("decline_reason", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("room_location", sa.String(120), nullable=True)
        )

    # 2. Create group_session_assignment_history audit table
    op.create_table(
        "group_session_assignment_history",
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
            "invigilator_id",
            sa.Uuid(),
            sa.ForeignKey("demo_invigilators.id"),
            index=True,
            nullable=False,
        ),
        sa.Column("invigilator_name", sa.String(120), nullable=False),
        sa.Column("assigned_by", sa.Uuid(), nullable=True),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decline_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("group_session_assignment_history")
    with op.batch_alter_table("group_sessions") as batch_op:
        batch_op.drop_column("room_location")
        batch_op.drop_column("responded_at")
        batch_op.drop_column("assigned_at")
        batch_op.drop_column("decline_reason")
        batch_op.drop_column("assignment_status")
