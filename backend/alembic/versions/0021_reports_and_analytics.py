"""Access-controlled reports, operational analytics, and secure verifiable exports."""

import sqlalchemy as sa

from alembic import op

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None


def execute(sql: str) -> None:
    op.execute(sa.text(sql))


def upgrade() -> None:
    predicate = "institution_id::text = current_setting('np.institution_id', true)"

    # 1. report_exports
    execute("""
      CREATE TABLE report_exports (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL,
        requested_by_id uuid NOT NULL,
        report_type varchar(32) NOT NULL,
        export_format varchar(16) NOT NULL,
        status varchar(32) NOT NULL,
        payload_bytes bytea,
        manifest_sha256 varchar(64) NOT NULL,
        file_size_bytes integer NOT NULL DEFAULT 0,
        download_count integer NOT NULL DEFAULT 0,
        expires_at timestamptz NOT NULL,
        created_at timestamptz NOT NULL,
        CHECK(export_format IN ('JSON', 'CSV')),
        CHECK(status IN ('PENDING', 'COMPLETED', 'EXPIRED', 'FAILED')),
        CHECK(report_type IN ('EXAM', 'ATTEMPT', 'INSTITUTION_ANALYTICS')),
        CHECK(file_size_bytes >= 0 AND download_count >= 0),
        CHECK(length(manifest_sha256) = 64)
      )
    """)
    execute(
        "CREATE INDEX ix_report_exports_inst_requested ON "
        "report_exports(institution_id, requested_by_id, created_at DESC)"
    )
    execute("CREATE INDEX ix_report_exports_expires ON report_exports(expires_at)")
    execute("ALTER TABLE report_exports ENABLE ROW LEVEL SECURITY")
    execute("ALTER TABLE report_exports FORCE ROW LEVEL SECURITY")
    execute(
        f"CREATE POLICY tenant_scope ON report_exports USING ({predicate}) WITH CHECK ({predicate})"
    )

    # 2. report_download_audits
    execute("""
      CREATE TABLE report_download_audits (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL,
        export_id uuid NOT NULL,
        downloaded_by_id uuid NOT NULL,
        downloaded_at timestamptz NOT NULL,
        client_ip varchar(64),
        FOREIGN KEY(export_id) REFERENCES report_exports(id)
      )
    """)
    execute(
        "CREATE INDEX ix_report_download_audits_export ON "
        "report_download_audits(institution_id, export_id, downloaded_at DESC)"
    )
    execute("ALTER TABLE report_download_audits ENABLE ROW LEVEL SECURITY")
    execute("ALTER TABLE report_download_audits FORCE ROW LEVEL SECURITY")
    execute(
        f"CREATE POLICY tenant_scope ON report_download_audits "
        f"USING ({predicate}) WITH CHECK ({predicate})"
    )


def downgrade() -> None:
    op.drop_table("report_download_audits")
    op.drop_table("report_exports")
