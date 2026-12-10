"""University SIS/LMS integration configurations, sync jobs, and audit logs."""

import sqlalchemy as sa

from alembic import op

revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None


def execute(sql: str) -> None:
    op.execute(sa.text(sql))


def upgrade() -> None:
    predicate = "institution_id::text = current_setting('np.institution_id', true)"

    # 1. integration_configs
    execute("""
      CREATE TABLE integration_configs (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL REFERENCES authz_tenants(id) ON DELETE CASCADE,
        provider_type varchar(32) NOT NULL,
        name varchar(120) NOT NULL,
        base_url varchar(500) NOT NULL,
        client_id varchar(120) NOT NULL,
        client_secret_hash varchar(64) NOT NULL,
        is_active boolean NOT NULL DEFAULT true,
        grade_passback_enabled boolean NOT NULL DEFAULT false,
        sync_schedule_cron varchar(64),
        created_at timestamptz NOT NULL,
        updated_at timestamptz NOT NULL,
        CHECK (provider_type IN ('SANDBOX', 'CANVAS', 'MOODLE', 'LTI_1_3', 'GENERIC_REST')),
        CHECK (length(trim(name)) >= 2 AND length(name) <= 120),
        CHECK (length(trim(base_url)) >= 8 AND length(base_url) <= 500),
        CHECK (length(client_secret_hash) = 64),
        CONSTRAINT uq_integration_config_inst_name UNIQUE (institution_id, name)
      )
    """)
    execute(
        "CREATE INDEX ix_integration_configs_inst_provider "
        "ON integration_configs(institution_id, provider_type)"
    )
    execute("ALTER TABLE integration_configs ENABLE ROW LEVEL SECURITY")
    execute("ALTER TABLE integration_configs FORCE ROW LEVEL SECURITY")
    execute(
        f"CREATE POLICY tenant_scope ON integration_configs "
        f"USING ({predicate}) WITH CHECK ({predicate})"
    )

    # 2. integration_sync_audits
    execute("""
      CREATE TABLE integration_sync_audits (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL REFERENCES authz_tenants(id) ON DELETE CASCADE,
        config_id uuid NOT NULL REFERENCES integration_configs(id) ON DELETE CASCADE,
        idempotency_key uuid NOT NULL,
        status varchar(32) NOT NULL DEFAULT 'PENDING',
        entity_types jsonb NOT NULL,
        records_processed integer NOT NULL DEFAULT 0,
        records_succeeded integer NOT NULL DEFAULT 0,
        records_failed integer NOT NULL DEFAULT 0,
        conflicts jsonb NOT NULL DEFAULT '[]'::jsonb,
        error_details jsonb,
        dry_run boolean NOT NULL DEFAULT false,
        initiated_by uuid NOT NULL,
        created_at timestamptz NOT NULL,
        completed_at timestamptz,
        CHECK (status IN ('PENDING', 'IN_PROGRESS', 'COMPLETED', 'PARTIAL_SUCCESS', 'FAILED',
          'ROLLED_BACK')),
        CHECK (records_processed >= 0 AND records_succeeded >= 0 AND records_failed >= 0),
        CHECK (jsonb_typeof(entity_types) = 'array'),
        CHECK (jsonb_typeof(conflicts) = 'array'),
        CONSTRAINT uq_integration_sync_idempotency UNIQUE (institution_id, idempotency_key)
      )
    """)
    execute(
        "CREATE INDEX ix_integration_sync_inst_created ON "
        "integration_sync_audits(institution_id, created_at DESC)"
    )
    execute(
        "CREATE INDEX ix_integration_sync_config ON "
        "integration_sync_audits(institution_id, config_id)"
    )
    execute("ALTER TABLE integration_sync_audits ENABLE ROW LEVEL SECURITY")
    execute("ALTER TABLE integration_sync_audits FORCE ROW LEVEL SECURITY")
    execute(
        f"CREATE POLICY tenant_scope ON integration_sync_audits "
        f"USING ({predicate}) WITH CHECK ({predicate})"
    )


def downgrade() -> None:
    op.drop_table("integration_sync_audits")
    op.drop_table("integration_configs")
