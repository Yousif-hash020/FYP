"""Permit locking tenant anchors without permitting identity changes."""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""CREATE FUNCTION authz_no_tenant_identity_change() RETURNS trigger
        LANGUAGE plpgsql AS $$ BEGIN
        IF NEW.id IS DISTINCT FROM OLD.id THEN
            RAISE EXCEPTION 'tenant identity is immutable';
        END IF;
        RETURN NEW;
        END; $$""")
    op.execute(
        "CREATE TRIGGER authz_tenant_id_immutable BEFORE UPDATE OF id ON authz_tenants "
        "FOR EACH ROW EXECUTE FUNCTION authz_no_tenant_identity_change()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER authz_tenant_id_immutable ON authz_tenants")
    op.execute("DROP FUNCTION authz_no_tenant_identity_change()")
