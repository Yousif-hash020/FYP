"""Alembic Migration 0031: Invigilator Account Management & Role Governance.

Creates tables:
1. invigilator_credentials (credentials, lifecycle status, security state)
2. invigilator_invitations (cryptographically hashed, single-use, expiring invitation tokens)

Safely links existing demo_invigilators to invigilator_credentials with status='INVITED'.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import sqlalchemy as sa
from alembic import op

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Create invigilator_credentials table
    op.create_table(
        "invigilator_credentials",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "invigilator_id",
            sa.Uuid(),
            sa.ForeignKey("demo_invigilators.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("demo_institutions.id"),
            index=True,
            nullable=False,
        ),
        sa.Column("staff_number", sa.String(64), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=True),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("department", sa.String(120), nullable=True),
        sa.Column("role", sa.String(32), default="invigilator", nullable=False),
        sa.Column("status", sa.String(32), default="INVITED", nullable=False),
        sa.Column("failed_attempts", sa.Integer(), default=0, nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("institution_id", "email", name="uq_invig_inst_email"),
        sa.UniqueConstraint("institution_id", "staff_number", name="uq_invig_inst_staff_number"),
    )

    # 2. Create invigilator_invitations table
    op.create_table(
        "invigilator_invitations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "invigilator_credential_id",
            sa.Uuid(),
            sa.ForeignKey("invigilator_credentials.id", ondelete="CASCADE"),
            index=True,
            nullable=False,
        ),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("demo_institutions.id"),
            index=True,
            nullable=False,
        ),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("token_hash", sa.String(64), unique=True, index=True, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(32), default="PENDING", nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
    )

    # 3. Data linkage: link existing demo_invigilators to invigilator_credentials
    conn = op.get_bind()
    try:
        invigs = conn.execute(
            sa.text(
                "SELECT id, institution_id, staff_number, full_name, email, department "
                "FROM demo_invigilators"
            )
        ).fetchall()

        now = datetime.now(UTC)
        for invig in invigs:
            conn.execute(
                sa.text(
                    "INSERT INTO invigilator_credentials "
                    "(id, invigilator_id, institution_id, staff_number, email, password_hash, "
                    "full_name, department, role, status, failed_attempts, created_at, updated_at) "
                    "VALUES (:id, :invig_id, :inst_id, :staff_num, :email, NULL, "
                    ":full_name, :dept, 'invigilator', 'INVITED', 0, :now, :now)"
                ),
                {
                    "id": uuid4(),
                    "invig_id": invig.id,
                    "inst_id": invig.institution_id,
                    "staff_num": invig.staff_number,
                    "email": invig.email,
                    "full_name": invig.full_name,
                    "dept": invig.department,
                    "now": now,
                },
            )
    except Exception:
        # If demo_invigilators table is empty or not yet seeded
        pass


def downgrade() -> None:
    op.drop_table("invigilator_invitations")
    op.drop_table("invigilator_credentials")
