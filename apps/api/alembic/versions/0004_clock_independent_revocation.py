"""Database generations replace clock-dependent session revocation authority."""

import sqlalchemy as sa

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "authz_principals",
        sa.Column(
            "sessions_epoch",
            sa.BigInteger(),
            nullable=False,
            server_default="0",
        ),
    )


def downgrade() -> None:
    op.drop_column("authz_principals", "sessions_epoch")
