"""Private recording metadata; no audiovisual payloads in PostgreSQL."""

import sqlalchemy as sa

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        sa.text("""
      CREATE TABLE evidence_recordings (
        id uuid PRIMARY KEY, institution_id uuid NOT NULL, attempt_id uuid NOT NULL,
        exam_id uuid NOT NULL, student_id uuid NOT NULL, actor_id uuid NOT NULL,
        command_id uuid NOT NULL, payload_hash varchar(64) NOT NULL,
        owner_session bytea NOT NULL, source varchar(16) NOT NULL,
        policy_version integer NOT NULL, state varchar(16) NOT NULL,
        revision integer NOT NULL, duration_seconds integer NOT NULL,
        legal_hold boolean NOT NULL, created_at timestamptz NOT NULL,
        started_at timestamptz, ended_at timestamptz, deadline timestamptz NOT NULL,
        retention_until timestamptz NOT NULL, error_code varchar(40),
        UNIQUE(institution_id,id), UNIQUE(institution_id,actor_id,command_id),
        FOREIGN KEY(institution_id,attempt_id,exam_id,student_id) REFERENCES
          attempts_attempts(institution_id,id,exam_id,student_id),
        FOREIGN KEY(institution_id,actor_id) REFERENCES authz_principals(institution_id,id),
        CHECK(source IN ('camera','microphone','screen_share')),
        CHECK(state IN ('REQUESTED','RECORDING','COMPLETE','PARTIAL','FAILED',
                        'DELETING','DELETED')),
        CHECK(revision>0 AND policy_version>0 AND duration_seconds BETWEEN 2 AND 60),
        CHECK(length(payload_hash)=64),
        CHECK(retention_until>created_at AND deadline>created_at)
      )
    """)
    )
    op.execute(
        sa.text("""
      CREATE TABLE evidence_segments (
        id uuid PRIMARY KEY, institution_id uuid NOT NULL, recording_id uuid NOT NULL,
        manifest jsonb NOT NULL, signature varchar(64) NOT NULL, created_at timestamptz NOT NULL,
        UNIQUE(institution_id,id,recording_id),
        FOREIGN KEY(institution_id,recording_id) REFERENCES evidence_recordings(institution_id,id)
      )
    """)
    )
    op.execute(
        sa.text("""
      CREATE TABLE evidence_replay_grants (
        id uuid PRIMARY KEY, institution_id uuid NOT NULL, recording_id uuid NOT NULL,
        segment_id uuid NOT NULL, actor_id uuid NOT NULL, session_fingerprint varchar(64) NOT NULL,
        created_at timestamptz NOT NULL, expires_at timestamptz NOT NULL,
        FOREIGN KEY(institution_id,segment_id,recording_id)
          REFERENCES evidence_segments(institution_id,id,recording_id),
        FOREIGN KEY(institution_id,actor_id) REFERENCES authz_principals(institution_id,id),
        CHECK(length(session_fingerprint)=64),
        CHECK(expires_at>created_at AND expires_at<=created_at+interval '60 seconds')
      )
    """)
    )
    op.execute(
        sa.text("""
      CREATE TABLE evidence_receipts (
        institution_id uuid NOT NULL, actor_id uuid NOT NULL, command_id uuid NOT NULL,
        recording_id uuid NOT NULL, payload_hash varchar(64) NOT NULL,
        PRIMARY KEY(institution_id,actor_id,command_id),
        FOREIGN KEY(institution_id,recording_id) REFERENCES evidence_recordings(institution_id,id),
        FOREIGN KEY(institution_id,actor_id) REFERENCES authz_principals(institution_id,id)
      )
    """)
    )
    predicate = "institution_id::text = current_setting('np.institution_id', true)"
    for table in (
        "evidence_recordings",
        "evidence_segments",
        "evidence_replay_grants",
        "evidence_receipts",
    ):
        op.execute(sa.text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"))
        op.execute(sa.text(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY"))
        op.execute(
            sa.text(
                f"CREATE POLICY tenant_scope ON {table} USING ({predicate}) "
                f"WITH CHECK ({predicate})"
            )
        )
    for table, columns in (
        ("evidence_recordings", ("institution_id", "attempt_id")),
        ("evidence_segments", ("institution_id", "recording_id")),
        ("evidence_replay_grants", ("institution_id",)),
    ):
        for column in columns:
            op.create_index(f"ix_{table}_{column}", table, [column])
    op.execute(
        sa.text("""
      CREATE UNIQUE INDEX evidence_one_active_source ON evidence_recordings
        (institution_id,attempt_id,source) WHERE state IN ('REQUESTED','RECORDING')
    """)
    )
    op.execute(
        sa.text("""
      CREATE FUNCTION np_guard_evidence() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN
        IF TG_OP='DELETE' OR TG_TABLE_NAME<>'evidence_recordings' THEN
          RAISE EXCEPTION 'Evidence anchors are immutable';
        END IF;
        IF (to_jsonb(NEW)-ARRAY['state','revision','legal_hold','started_at',
                              'ended_at','error_code','owner_session'])
          IS DISTINCT FROM
           (to_jsonb(OLD)-ARRAY['state','revision','legal_hold','started_at',
                               'ended_at','error_code','owner_session'])
          OR NEW.revision<>OLD.revision+1
        THEN RAISE EXCEPTION 'Evidence anchors are immutable'; END IF;
        RETURN NEW;
      END $$
    """)
    )
    for table in (
        "evidence_recordings",
        "evidence_segments",
        "evidence_replay_grants",
        "evidence_receipts",
    ):
        op.execute(
            sa.text(
                f"CREATE TRIGGER guard_evidence BEFORE UPDATE OR DELETE ON {table} "
                "FOR EACH ROW EXECUTE FUNCTION np_guard_evidence()"
            )
        )


def downgrade() -> None:
    for table in (
        "evidence_receipts",
        "evidence_replay_grants",
        "evidence_segments",
        "evidence_recordings",
    ):
        op.drop_table(table)
    op.execute(sa.text("DROP FUNCTION np_guard_evidence()"))
