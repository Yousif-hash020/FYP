"""Reviewable incident records, legal hold protection, and cryptographic chain of custody."""

import sqlalchemy as sa

from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def execute(sql: str) -> None:
    op.execute(sa.text(sql))


def upgrade() -> None:
    execute("""
      CREATE TABLE incidents (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL,
        attempt_id uuid NOT NULL,
        exam_id uuid NOT NULL,
        student_id uuid NOT NULL,
        incident_type varchar(32) NOT NULL,
        severity varchar(16) NOT NULL,
        status varchar(24) NOT NULL DEFAULT 'DETECTED',
        legal_hold boolean NOT NULL DEFAULT false,
        title varchar(120) NOT NULL,
        summary text NOT NULL,
        start_pts bigint,
        end_pts bigint,
        evidence_data jsonb NOT NULL,
        assigned_reviewer_id uuid,
        created_at timestamptz NOT NULL,
        updated_at timestamptz NOT NULL,
        FOREIGN KEY(institution_id, attempt_id)
          REFERENCES attempts_attempts(institution_id, id),
        FOREIGN KEY(institution_id, exam_id)
          REFERENCES exams_exams(institution_id, id),
        CHECK(incident_type IN ('MULTIPLE_PERSONS', 'PHONE_DETECTED', 'PERSISTENT_ABSENCE',
          'SUSTAINED_GAZE_AWAY', 'STREAM_INTERRUPTION', 'MANUAL_PROCTOR_FLAG')),
        CHECK(severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
        CHECK(status IN ('DETECTED', 'UNDER_REVIEW', 'VERIFIED_ANOMALY', 'DISMISSED', 'ESCALATED')),
        CHECK(jsonb_typeof(evidence_data) = 'object' AND octet_length(evidence_data::text) <= 32768)
      )
    """)
    execute("""
      CREATE TABLE incident_actions (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL,
        incident_id uuid NOT NULL,
        actor_id uuid NOT NULL,
        action_type varchar(32) NOT NULL,
        from_status varchar(24),
        to_status varchar(24),
        notes text NOT NULL DEFAULT '',
        prev_hash varchar(64) NOT NULL,
        event_sha256 varchar(64) NOT NULL,
        created_at timestamptz NOT NULL,
        FOREIGN KEY(incident_id) REFERENCES incidents(id),
        CHECK(action_type IN ('CREATE', 'ASSIGN', 'STATUS_CHANGE', 'ADD_NOTE', 'APPLY_HOLD',
          'RELEASE_HOLD', 'ESCALATE')),
        CHECK(prev_hash ~ '^[0-9a-f]{64}$'),
        CHECK(event_sha256 ~ '^[0-9a-f]{64}$')
      )
    """)
    predicate = "institution_id::text = current_setting('np.institution_id', true)"
    for table in ("incidents", "incident_actions"):
        execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        execute(
            f"CREATE POLICY tenant_scope ON {table} USING ({predicate}) WITH CHECK ({predicate})"
        )
    execute("""
      CREATE FUNCTION np_guard_incident_action_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN RAISE EXCEPTION 'Incident chain of custody actions are immutable'; END; $$
    """)
    execute("""
      CREATE TRIGGER incident_action_immutable BEFORE UPDATE OR DELETE ON incident_actions
        FOR EACH ROW EXECUTE FUNCTION np_guard_incident_action_immutable()
    """)


def downgrade() -> None:
    execute("DROP TRIGGER IF EXISTS incident_action_immutable ON incident_actions")
    execute("DROP FUNCTION IF EXISTS np_guard_incident_action_immutable()")
    for table in ("incident_actions", "incidents"):
        op.drop_table(table)
