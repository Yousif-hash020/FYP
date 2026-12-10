"""Reliability, telemetry, alarms, and durable request idempotency."""

import sqlalchemy as sa

from alembic import op

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None


def execute(sql: str) -> None:
    op.execute(sa.text(sql))


def upgrade() -> None:
    predicate = "institution_id::text = current_setting('np.institution_id', true)"

    # 1. telemetry_idempotency_records
    execute("""
      CREATE TABLE telemetry_idempotency_records (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL REFERENCES authz_tenants(id) ON DELETE CASCADE,
        idempotency_key varchar(128) NOT NULL,
        request_path varchar(255) NOT NULL,
        request_hash varchar(64) NOT NULL,
        response_status integer NOT NULL,
        response_body text NOT NULL,
        created_at timestamptz NOT NULL,
        expires_at timestamptz NOT NULL,
        CHECK (length(trim(idempotency_key)) >= 8 AND length(idempotency_key) <= 128),
        CHECK (length(trim(request_path)) >= 1 AND length(request_path) <= 255),
        CHECK (length(request_hash) = 64),
        CHECK (response_status >= 100 AND response_status <= 599),
        CHECK (expires_at > created_at),
        CONSTRAINT uq_idempotency_inst_key UNIQUE (institution_id, idempotency_key)
      )
    """)
    execute(
        "CREATE INDEX ix_telemetry_idempotency_lookup ON "
        "telemetry_idempotency_records(institution_id, idempotency_key, expires_at)"
    )
    execute("ALTER TABLE telemetry_idempotency_records ENABLE ROW LEVEL SECURITY")
    execute("ALTER TABLE telemetry_idempotency_records FORCE ROW LEVEL SECURITY")
    execute(
        f"CREATE POLICY tenant_scope ON telemetry_idempotency_records "
        f"USING ({predicate}) WITH CHECK ({predicate})"
    )

    # 2. telemetry_snapshots
    execute("""
      CREATE TABLE telemetry_snapshots (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL REFERENCES authz_tenants(id) ON DELETE CASCADE,
        snapshot_type varchar(32) NOT NULL,
        metrics jsonb NOT NULL,
        alarms_active jsonb NOT NULL,
        recorded_at timestamptz NOT NULL,
        CHECK (snapshot_type IN ('PERIODIC_ROLLUP', 'ALARM_INCIDENT', 'CAPACITY_DRILL',
          'DISASTER_RECOVERY_DRILL'))
      )
    """)
    execute(
        "CREATE INDEX ix_telemetry_snapshots_inst ON "
        "telemetry_snapshots(institution_id, recorded_at)"
    )
    execute("ALTER TABLE telemetry_snapshots ENABLE ROW LEVEL SECURITY")
    execute("ALTER TABLE telemetry_snapshots FORCE ROW LEVEL SECURITY")
    execute(
        f"CREATE POLICY tenant_scope ON telemetry_snapshots "
        f"USING ({predicate}) WITH CHECK ({predicate})"
    )


def downgrade() -> None:
    execute("DROP TABLE IF EXISTS telemetry_snapshots CASCADE")
    execute("DROP TABLE IF EXISTS telemetry_idempotency_records CASCADE")
