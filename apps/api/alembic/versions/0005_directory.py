"""Directory-owned profiles, restricted support, rosters and import receipts."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

TABLES = (
    "directory_institutions",
    "directory_people",
    "directory_support",
    "directory_rosters",
    "directory_roster_members",
    "directory_imports",
)


def upgrade() -> None:
    op.create_table(
        "directory_institutions",
        sa.Column("id", sa.Uuid(), sa.ForeignKey("authz_tenants.id"), primary_key=True),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.CheckConstraint("revision > 0"),
    )
    op.create_table(
        "directory_people",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("reference", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["institution_id", "id"], ["authz_principals.institution_id", "authz_principals.id"]
        ),
        sa.UniqueConstraint("institution_id", "id"),
        sa.UniqueConstraint("institution_id", "reference"),
        sa.CheckConstraint("kind IN ('student','staff')"),
        sa.CheckConstraint("status IN ('active','archived')"),
        sa.CheckConstraint("revision > 0"),
    )
    op.create_index("ix_directory_people_institution_id", "directory_people", ["institution_id"])
    op.create_table(
        "directory_support",
        sa.Column("person_id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("requires_support", sa.Boolean(), nullable=False),
        sa.Column("supervised_alternative", sa.Boolean(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["institution_id", "person_id"],
            ["directory_people.institution_id", "directory_people.id"],
        ),
        sa.CheckConstraint("revision > 0"),
    )
    op.create_table(
        "directory_rosters",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), sa.ForeignKey("authz_tenants.id"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.UniqueConstraint("institution_id", "id"),
        sa.CheckConstraint("status IN ('active','archived')"),
        sa.CheckConstraint("revision > 0"),
    )
    op.create_index("ix_directory_rosters_institution_id", "directory_rosters", ["institution_id"])
    op.create_table(
        "directory_roster_members",
        sa.Column("institution_id", sa.Uuid(), primary_key=True),
        sa.Column("roster_id", sa.Uuid(), primary_key=True),
        sa.Column("person_id", sa.Uuid(), primary_key=True),
        sa.ForeignKeyConstraint(
            ["institution_id", "roster_id"],
            ["directory_rosters.institution_id", "directory_rosters.id"],
        ),
        sa.ForeignKeyConstraint(
            ["institution_id", "person_id"],
            ["directory_people.institution_id", "directory_people.id"],
        ),
    )
    op.create_table(
        "directory_imports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), sa.ForeignKey("authz_tenants.id"), nullable=False),
        sa.Column("idempotency_key", sa.Uuid(), nullable=False),
        sa.Column("payload_sha256", sa.String(64), nullable=False),
        sa.Column("person_ids", JSONB(), nullable=False),
        sa.Column("created_count", sa.Integer(), nullable=False),
        sa.UniqueConstraint("institution_id", "idempotency_key"),
        sa.CheckConstraint("created_count BETWEEN 1 AND 50"),
    )
    for table in TABLES:
        predicate = (
            "id" if table == "directory_institutions" else "institution_id"
        ) + "::text = current_setting('np.institution_id', true)"
        op.execute(sa.text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"))
        op.execute(sa.text(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY"))
        op.execute(
            sa.text(
                f"CREATE POLICY tenant_scope ON {table} USING ({predicate}) "
                f"WITH CHECK ({predicate})"
            )
        )


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_table(table)
