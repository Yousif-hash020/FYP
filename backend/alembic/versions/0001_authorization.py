"""Authorization tenant anchors, principals, scoped assignments and immutable audit.

Revision ID: 0001
Revises: none
"""

import sqlalchemy as sa

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "authz_tenants",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "authz_principals",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), sa.ForeignKey("authz_tenants.id"), nullable=False),
        sa.Column("identity_key", sa.String(64), nullable=False, unique=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("institution_id", "id"),
        sa.CheckConstraint("status IN ('active','disabled')", name="principal_status"),
    )
    op.create_index("ix_authz_principals_institution_id", "authz_principals", ["institution_id"])
    op.create_table(
        "authz_assignments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), sa.ForeignKey("authz_tenants.id"), nullable=False),
        sa.Column("principal_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(24), nullable=False),
        sa.Column("scope_type", sa.String(16), nullable=False),
        sa.Column("scope_id", sa.Uuid(), nullable=False),
        sa.Column("revoked", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["institution_id", "principal_id"],
            ["authz_principals.institution_id", "authz_principals.id"],
        ),
        sa.UniqueConstraint("institution_id", "principal_id", "role", "scope_type", "scope_id"),
        sa.CheckConstraint(
            "role IN ('student','invigilator','reviewer','exam_admin','university_admin')",
            name="assignment_role",
        ),
        sa.CheckConstraint("scope_type IN ('institution','exam','attempt')", name="scope_type"),
        sa.CheckConstraint(
            "scope_type <> 'institution' OR scope_id = institution_id", name="tenant_scope"
        ),
        sa.CheckConstraint(
            "role <> 'university_admin' OR scope_type = 'institution'", name="admin_scope"
        ),
    )
    for column in ("institution_id", "principal_id"):
        op.create_index(f"ix_authz_assignments_{column}", "authz_assignments", [column])
    op.create_table(
        "authz_audit",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), sa.ForeignKey("authz_tenants.id"), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("object_id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["institution_id", "actor_id"],
            ["authz_principals.institution_id", "authz_principals.id"],
        ),
    )
    op.create_index("ix_authz_audit_institution_id", "authz_audit", ["institution_id"])
    tenant = "institution_id::text = current_setting('np.institution_id', true)"
    for table in ("authz_tenants", "authz_principals", "authz_assignments", "authz_audit"):
        op.execute(sa.text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"))
        op.execute(sa.text(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY"))
        predicate = (
            "id::text = current_setting('np.institution_id', true)"
            if table == "authz_tenants"
            else tenant
        )
        op.execute(
            sa.text(
                f"CREATE POLICY tenant_scope ON {table} USING ({predicate}) "
                f"WITH CHECK ({predicate})"
            )
        )
    op.execute(
        "CREATE POLICY identity_lookup ON authz_principals FOR SELECT "
        "USING (identity_key = current_setting('np.identity_key', true))"
    )
    op.execute("""CREATE FUNCTION authz_no_audit_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION 'security audit is append-only'; END; $$""")
    op.execute(
        "CREATE TRIGGER authz_audit_immutable BEFORE UPDATE OR DELETE ON authz_audit "
        "FOR EACH ROW EXECUTE FUNCTION authz_no_audit_mutation()"
    )


def downgrade() -> None:
    op.drop_table("authz_audit")
    op.execute("DROP FUNCTION authz_no_audit_mutation()")
    op.drop_table("authz_assignments")
    op.drop_table("authz_principals")
    op.drop_table("authz_tenants")
