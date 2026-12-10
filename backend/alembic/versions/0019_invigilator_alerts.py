"""Assigned invigilator alerts, delivery queues, and durable audit logs."""

import sqlalchemy as sa

from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def execute(sql: str) -> None:
    op.execute(sa.text(sql))


def upgrade() -> None:
    execute("""
      CREATE TABLE invigilator_alerts (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL,
        exam_id uuid NOT NULL,
        attempt_id uuid NOT NULL,
        student_id uuid NOT NULL,
        severity varchar(16) NOT NULL,
        alert_type varchar(32) NOT NULL,
        title varchar(120) NOT NULL,
        message text NOT NULL,
        source_id uuid,
        payload jsonb NOT NULL,
        status varchar(24) NOT NULL DEFAULT 'UNACKNOWLEDGED',
        requires_action boolean NOT NULL DEFAULT true,
        created_at timestamptz NOT NULL,
        acknowledged_at timestamptz,
        acknowledged_by uuid,
        FOREIGN KEY(institution_id, attempt_id)
          REFERENCES attempts_attempts(institution_id, id),
        FOREIGN KEY(institution_id, exam_id)
          REFERENCES exams_exams(institution_id, id),
        CHECK(severity IN ('INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
        CHECK(alert_type IN ('TEMPORAL_SIGNAL', 'INCIDENT_FLAG', 'CONTINUITY_GAP',
          'MANUAL_PROCTOR_DISPATCH')),
        CHECK(status IN ('UNACKNOWLEDGED', 'ACKNOWLEDGED', 'DISMISSED')),
        CHECK(jsonb_typeof(payload) = 'object' AND octet_length(payload::text) <= 32768)
      )
    """)
    execute(
        "CREATE INDEX ix_invigilator_alerts_exam ON "
        "invigilator_alerts(institution_id, exam_id, created_at DESC)"
    )
    execute(
        "CREATE INDEX ix_invigilator_alerts_attempt ON "
        "invigilator_alerts(institution_id, attempt_id, created_at DESC)"
    )

    predicate = "institution_id::text = current_setting('np.institution_id', true)"
    execute("ALTER TABLE invigilator_alerts ENABLE ROW LEVEL SECURITY")
    execute("ALTER TABLE invigilator_alerts FORCE ROW LEVEL SECURITY")
    execute(
        f"CREATE POLICY tenant_scope ON invigilator_alerts "
        f"USING ({predicate}) WITH CHECK ({predicate})"
    )


def downgrade() -> None:
    op.drop_table("invigilator_alerts")
