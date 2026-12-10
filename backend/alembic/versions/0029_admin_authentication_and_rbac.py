"""Additive migration for Secure Admin Authentication & RBAC Foundation.

Revision ID: 0029
Revises: 0028
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

import sqlalchemy as sa
from alembic import op

from neuroproctor.modules.identity.passwords import hash_password

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None

ADMIN_TABLES = (
    "admin_audit_logs",
    "admin_credentials",
)

DEMO_INSTITUTION_ID = UUID("00000000-0000-0000-0000-000000000001")


def upgrade() -> None:
    # 1. admin_credentials
    op.create_table(
        "admin_credentials",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            index=True,
            nullable=False,
        ),
        sa.Column("email", sa.String(255), unique=True, index=True, nullable=False),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("staff_number", sa.String(32), nullable=False),
        sa.Column("password_hash", sa.String(512), nullable=False),
        sa.Column("role", sa.String(32), server_default="university_admin", nullable=False),
        sa.Column("status", sa.String(16), server_default="active", nullable=False),
        sa.Column("failed_login_attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    # 2. admin_audit_logs
    op.create_table(
        "admin_audit_logs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), index=True, nullable=True),
        sa.Column("actor_id", sa.Uuid(), index=True, nullable=True),
        sa.Column("actor_email", sa.String(255), nullable=True),
        sa.Column("action", sa.String(64), index=True, nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("client_ip", sa.String(64), nullable=True),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    # 3. Seed initial admin credentials
    bind = op.get_bind()
    now = datetime.now(UTC)

    # Query existing demo administrators if available
    try:
        admins = bind.execute(
            sa.text(
                "SELECT id, institution_id, staff_number, full_name, email, role FROM demo_administrators"
            )
        ).fetchall()
    except Exception:
        admins = []

    seeded_records = []
    default_passwords = {
        "admin.samina@demo.neuroproctor.edu": "AdminSamina@2026!",
        "admin.kamran@demo.neuroproctor.edu": "AdminKamran@2026!",
        "admin.asma@demo.neuroproctor.edu": "AdminAsma@2026!",
        "admin.junaid@demo.neuroproctor.edu": "AdminJunaid@2026!",
        "admin.nadia@demo.neuroproctor.edu": "AdminNadia@2026!",
    }

    if admins:
        for adm in admins:
            raw_id, inst_id, staff_no, full_name, email, role = adm
            uid = UUID(str(raw_id)) if not isinstance(raw_id, UUID) else raw_id
            inst_uid = UUID(str(inst_id)) if not isinstance(inst_id, UUID) else inst_id
            pw = default_passwords.get(email, "AdminDemo@2026!")
            pw_hash = hash_password(pw)
            seeded_records.append({
                "id": uid,
                "institution_id": inst_uid,
                "email": email.lower().strip(),
                "full_name": full_name,
                "staff_number": staff_no,
                "password_hash": pw_hash,
                "role": role or "university_admin",
                "status": "active",
                "failed_login_attempts": 0,
                "locked_until": None,
                "last_login_at": None,
                "created_at": now,
                "updated_at": now,
            })
    else:
        # Default bootstrap superadmin
        seeded_records.append({
            "id": uuid4(),
            "institution_id": DEMO_INSTITUTION_ID,
            "email": "admin@demo.neuroproctor.edu",
            "full_name": "System Administrator",
            "staff_number": "ADM-001",
            "password_hash": hash_password("AdminNeuro@2026!"),
            "role": "university_admin",
            "status": "active",
            "failed_login_attempts": 0,
            "locked_until": None,
            "last_login_at": None,
            "created_at": now,
            "updated_at": now,
        })

    # Ensure admin@demo.neuroproctor.edu is always present as well
    if not any(r["email"] == "admin@demo.neuroproctor.edu" for r in seeded_records):
        seeded_records.append({
            "id": uuid4(),
            "institution_id": DEMO_INSTITUTION_ID,
            "email": "admin@demo.neuroproctor.edu",
            "full_name": "System Administrator",
            "staff_number": "ADM-000",
            "password_hash": hash_password("AdminNeuro@2026!"),
            "role": "university_admin",
            "status": "active",
            "failed_login_attempts": 0,
            "locked_until": None,
            "last_login_at": None,
            "created_at": now,
            "updated_at": now,
        })

    table_admin = sa.table(
        "admin_credentials",
        sa.column("id", sa.Uuid),
        sa.column("institution_id", sa.Uuid),
        sa.column("email", sa.String),
        sa.column("full_name", sa.String),
        sa.column("staff_number", sa.String),
        sa.column("password_hash", sa.String),
        sa.column("role", sa.String),
        sa.column("status", sa.String),
        sa.column("failed_login_attempts", sa.Integer),
        sa.column("locked_until", sa.DateTime),
        sa.column("last_login_at", sa.DateTime),
        sa.column("created_at", sa.DateTime),
        sa.column("updated_at", sa.DateTime),
    )

    for rec in seeded_records:
        bind.execute(table_admin.insert().values(rec))


def downgrade() -> None:
    for table in ADMIN_TABLES:
        op.drop_table(table)
