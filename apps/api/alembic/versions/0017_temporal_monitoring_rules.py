"""Versioned exam monitoring policies and immutable temporal review signals."""

import sqlalchemy as sa

from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def execute(sql: str) -> None:
    op.execute(sa.text(sql))


def upgrade() -> None:
    execute("""
      CREATE TABLE temporal_policies (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL,
        exam_id uuid NOT NULL,
        version integer NOT NULL DEFAULT 1,
        policy_data jsonb NOT NULL,
        created_at timestamptz NOT NULL,
        updated_at timestamptz NOT NULL,
        UNIQUE(institution_id, exam_id, version),
        FOREIGN KEY(institution_id, exam_id)
          REFERENCES exams_exams(institution_id, id),
        CHECK(version > 0),
        CHECK(jsonb_typeof(policy_data) = 'object' AND octet_length(policy_data::text) <= 32768)
      )
    """)
    execute("""
      CREATE TABLE temporal_signals (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL,
        attempt_id uuid NOT NULL,
        exam_id uuid NOT NULL,
        rule_type varchar(32) NOT NULL,
        severity varchar(16) NOT NULL,
        status varchar(24) NOT NULL DEFAULT 'ACTIVE',
        start_pts bigint NOT NULL,
        end_pts bigint NOT NULL,
        duration_seconds double precision NOT NULL,
        confidence double precision NOT NULL,
        frame_count integer NOT NULL,
        explanation varchar(500) NOT NULL,
        details jsonb NOT NULL,
        created_at timestamptz NOT NULL,
        FOREIGN KEY(institution_id, attempt_id)
          REFERENCES attempts_attempts(institution_id, id),
        FOREIGN KEY(institution_id, exam_id)
          REFERENCES exams_exams(institution_id, id),
        CHECK(rule_type IN ('MULTIPLE_PERSONS', 'CANDIDATE_ABSENT', 'SUSTAINED_GAZE_AWAY',
          'PHONE_DETECTED', 'STREAM_INTERRUPTION')),
        CHECK(severity IN ('INFO', 'LOW', 'MEDIUM', 'HIGH')),
        CHECK(status IN ('ACTIVE', 'RESOLVED', 'COOLDOWN_SUPPRESSED')),
        CHECK(start_pts >= 0 AND end_pts >= start_pts),
        CHECK(duration_seconds >= 0.0),
        CHECK(confidence BETWEEN 0.0 AND 1.0),
        CHECK(frame_count >= 1),
        CHECK(jsonb_typeof(details) = 'object' AND octet_length(details::text) <= 16384)
      )
    """)
    predicate = "institution_id::text = current_setting('np.institution_id', true)"
    for table in ("temporal_policies", "temporal_signals"):
        execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        execute(
            f"CREATE POLICY tenant_scope ON {table} USING ({predicate}) WITH CHECK ({predicate})"
        )
    execute("""
      CREATE FUNCTION np_guard_temporal_signal_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN RAISE EXCEPTION 'Temporal review signals are immutable'; END; $$
    """)
    execute("""
      CREATE TRIGGER temporal_signal_immutable BEFORE UPDATE OR DELETE ON temporal_signals
        FOR EACH ROW EXECUTE FUNCTION np_guard_temporal_signal_immutable()
    """)


def downgrade() -> None:
    execute("DROP TRIGGER IF EXISTS temporal_signal_immutable ON temporal_signals")
    execute("DROP FUNCTION IF EXISTS np_guard_temporal_signal_immutable()")
    for table in ("temporal_signals", "temporal_policies"):
        op.drop_table(table)
