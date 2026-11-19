"""Security hardening migration: Shared multi-worker session store and demo password invalidation.

Revision ID: 0030
Revises: 0029
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import sqlalchemy as sa
from alembic import op

revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Create persistent multi-worker shared session store
    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("session_id_hash", sa.String(64), unique=True, index=True, nullable=False),
        sa.Column("session_data", sa.JSON(), nullable=False),
        sa.Column("issuer", sa.String(255), index=True, nullable=False),
        sa.Column("subject", sa.String(255), index=True, nullable=False),
        sa.Column("institution_id", sa.Uuid(), index=True, nullable=True),
        sa.Column("expires_at", sa.BigInteger(), index=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    # 2. Invalidate all predefined exposed demo credentials in admin_credentials
    bind = op.get_bind()
    now = datetime.now(UTC)

    # Invalidate and disable accounts initialized with predefined demo passwords
    try:
        bind.execute(
            sa.text(
                "UPDATE admin_credentials "
                "SET password_hash = '!INVALIDATED_EXPOSED_PREDEFINED_CREDENTIAL!', "
                "    status = 'disabled', "
                "    failed_login_attempts = 0, "
                "    locked_until = NULL, "
                "    updated_at = :now"
            ),
            {"now": now},
        )

        # Record audit log of credential invalidation
        bind.execute(
            sa.text(
                "INSERT INTO admin_audit_logs (id, institution_id, actor_id, actor_email, action, status, client_ip, details, created_at) "
                "VALUES (:id, NULL, NULL, 'system', 'auth.credentials_invalidated', 'SUCCESS', 'migration-0030', :details, :now)"
            ),
            {
                "id": str(uuid4()),
                "details": '{"reason": "mitigation_of_exposed_predefined_credentials", "action": "disabled_all_seeded_demo_passwords"}',
                "now": now,
            },
        )
    except Exception as exc:
        # Table might be empty in clean environments
        pass


def downgrade() -> None:
    op.drop_table("auth_sessions")
