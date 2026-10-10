"""Durable session revocation watermark; reactivation never revives old cookies."""

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "authz_principals",
        sa.Column(
            "sessions_revoked_before_ms",
            sa.BigInteger(),
            nullable=False,
            server_default="0",
        ),
    )


def downgrade() -> None:
    op.drop_column("authz_principals", "sessions_revoked_before_ms")
