"""Privacy and biometric/evidence lifecycle governance, legal holds, DSRs, and destruction logs."""

import sqlalchemy as sa

from alembic import op

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None


def execute(sql: str) -> None:
    op.execute(sa.text(sql))


def upgrade() -> None:
    predicate = "institution_id::text = current_setting('np.institution_id', true)"

    # 1. privacy_policies
    execute("""
      CREATE TABLE privacy_policies (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL REFERENCES authz_tenants(id) ON DELETE CASCADE,
        version integer NOT NULL,
        name varchar(120) NOT NULL,
        retention_days_recording integer NOT NULL DEFAULT 30,
        retention_days_biometrics integer NOT NULL DEFAULT 90,
        retention_days_telemetry integer NOT NULL DEFAULT 180,
        retention_days_metadata integer NOT NULL DEFAULT 365,
        non_biometric_alternative_available boolean NOT NULL DEFAULT true,
        consent_notice_text text NOT NULL,
        is_active boolean NOT NULL DEFAULT true,
        effective_at timestamptz NOT NULL,
        created_at timestamptz NOT NULL,
        CHECK (version > 0),
        CHECK (length(trim(name)) >= 2 AND length(name) <= 120),
        CHECK (retention_days_recording >= 1 AND retention_days_recording <= 3650),
        CHECK (retention_days_biometrics >= 1 AND retention_days_biometrics <= 3650),
        CHECK (retention_days_telemetry >= 1 AND retention_days_telemetry <= 3650),
        CHECK (retention_days_metadata >= 1 AND retention_days_metadata <= 3650),
        CHECK (length(trim(consent_notice_text)) >= 20),
        CONSTRAINT uq_privacy_policy_inst_version UNIQUE (institution_id, version)
      )
    """)
    execute("CREATE INDEX ix_privacy_policies_inst ON privacy_policies(institution_id, is_active)")
    execute("ALTER TABLE privacy_policies ENABLE ROW LEVEL SECURITY")
    execute("ALTER TABLE privacy_policies FORCE ROW LEVEL SECURITY")
    execute(
        f"CREATE POLICY tenant_scope ON privacy_policies "
        f"USING ({predicate}) WITH CHECK ({predicate})"
    )

    # 2. privacy_legal_holds
    execute("""
      CREATE TABLE privacy_legal_holds (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL REFERENCES authz_tenants(id) ON DELETE CASCADE,
        target_type varchar(32) NOT NULL,
        target_id uuid NOT NULL,
        case_reference varchar(120) NOT NULL,
        reason text NOT NULL,
        placed_by uuid NOT NULL,
        is_active boolean NOT NULL DEFAULT true,
        created_at timestamptz NOT NULL,
        released_at timestamptz,
        released_by uuid,
        CHECK (target_type IN ('attempt', 'person', 'exam')),
        CHECK (length(trim(case_reference)) >= 2 AND length(case_reference) <= 120),
        CHECK (length(trim(reason)) >= 5)
      )
    """)
    execute(
        "CREATE INDEX ix_privacy_holds_inst_target ON "
        "privacy_legal_holds(institution_id, target_type, target_id)"
    )
    execute(
        "CREATE INDEX ix_privacy_holds_active ON privacy_legal_holds(institution_id, is_active)"
    )
    execute("ALTER TABLE privacy_legal_holds ENABLE ROW LEVEL SECURITY")
    execute("ALTER TABLE privacy_legal_holds FORCE ROW LEVEL SECURITY")
    execute(
        f"CREATE POLICY tenant_scope ON privacy_legal_holds "
        f"USING ({predicate}) WITH CHECK ({predicate})"
    )

    # 3. privacy_dsr_requests
    execute("""
      CREATE TABLE privacy_dsr_requests (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL REFERENCES authz_tenants(id) ON DELETE CASCADE,
        subject_id uuid NOT NULL,
        request_type varchar(32) NOT NULL,
        status varchar(32) NOT NULL DEFAULT 'PENDING',
        details jsonb NOT NULL DEFAULT '{}'::jsonb,
        rejection_reason text,
        export_data jsonb,
        requested_by uuid NOT NULL,
        processed_by uuid,
        requested_at timestamptz NOT NULL,
        completed_at timestamptz,
        CHECK (request_type IN ('EXPORT', 'ERASURE', 'RECTIFICATION')),
        CHECK (status IN ('PENDING', 'IN_PROGRESS', 'COMPLETED', 'REJECTED')),
        CHECK (jsonb_typeof(details) = 'object')
      )
    """)
    execute(
        "CREATE INDEX ix_privacy_dsr_inst_subject ON "
        "privacy_dsr_requests(institution_id, subject_id)"
    )
    execute("CREATE INDEX ix_privacy_dsr_status ON privacy_dsr_requests(institution_id, status)")
    execute("ALTER TABLE privacy_dsr_requests ENABLE ROW LEVEL SECURITY")
    execute("ALTER TABLE privacy_dsr_requests FORCE ROW LEVEL SECURITY")
    execute(
        f"CREATE POLICY tenant_scope ON privacy_dsr_requests "
        f"USING ({predicate}) WITH CHECK ({predicate})"
    )

    # 4. privacy_destruction_logs
    execute("""
      CREATE TABLE privacy_destruction_logs (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL REFERENCES authz_tenants(id) ON DELETE CASCADE,
        dsr_id uuid REFERENCES privacy_dsr_requests(id) ON DELETE SET NULL,
        entity_type varchar(64) NOT NULL,
        entity_id uuid NOT NULL,
        destruction_method varchar(32) NOT NULL,
        key_fingerprint varchar(64) NOT NULL,
        actor_id uuid NOT NULL,
        verification_hash varchar(64) NOT NULL,
        destroyed_at timestamptz NOT NULL,
        CHECK (entity_type IN ('BIOMETRIC_REFERENCE', 'MEDIA_RECORDING', 'ATTEMPT_TELEMETRY',
          'ENROLLMENT_EMBEDDING')),
        CHECK (destruction_method IN ('CRYPTO_SHREDDING', 'ZEROIZATION', 'TOMBSTONE')),
        CHECK (length(key_fingerprint) = 64),
        CHECK (length(verification_hash) = 64)
      )
    """)
    execute(
        "CREATE INDEX ix_privacy_destruction_inst ON "
        "privacy_destruction_logs(institution_id, destroyed_at DESC)"
    )
    execute(
        "CREATE INDEX ix_privacy_destruction_entity ON "
        "privacy_destruction_logs(institution_id, entity_type, entity_id)"
    )
    execute("ALTER TABLE privacy_destruction_logs ENABLE ROW LEVEL SECURITY")
    execute("ALTER TABLE privacy_destruction_logs FORCE ROW LEVEL SECURITY")
    execute(
        f"CREATE POLICY tenant_scope ON privacy_destruction_logs "
        f"USING ({predicate}) WITH CHECK ({predicate})"
    )


def downgrade() -> None:
    op.drop_table("privacy_destruction_logs")
    op.drop_table("privacy_dsr_requests")
    op.drop_table("privacy_legal_holds")
    op.drop_table("privacy_policies")
