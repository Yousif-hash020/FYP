"""Durable observation stream sessions and immutable frame observation receipts."""

import sqlalchemy as sa

from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def execute(sql: str) -> None:
    op.execute(sa.text(sql))


def upgrade() -> None:
    execute("""
      CREATE TABLE observation_sessions (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL,
        attempt_id uuid NOT NULL,
        exam_id uuid NOT NULL,
        recording_id uuid NOT NULL,
        source varchar(16) NOT NULL,
        status varchar(16) NOT NULL DEFAULT 'ACTIVE',
        last_pts bigint NOT NULL DEFAULT 0,
        frame_count integer NOT NULL DEFAULT 0,
        created_at timestamptz NOT NULL,
        completed_at timestamptz,
        FOREIGN KEY(institution_id, attempt_id)
          REFERENCES attempts_attempts(institution_id, id),
        FOREIGN KEY(institution_id, recording_id)
          REFERENCES evidence_recordings(institution_id, id),
        CHECK(source IN ('camera', 'screen_share')),
        CHECK(status IN ('ACTIVE', 'COMPLETED')),
        CHECK(last_pts >= 0),
        CHECK(frame_count >= 0)
      )
    """)
    execute("""
      CREATE TABLE observation_frames (
        id uuid PRIMARY KEY,
        session_id uuid NOT NULL,
        institution_id uuid NOT NULL,
        attempt_id uuid NOT NULL,
        segment_id uuid NOT NULL,
        pts bigint NOT NULL,
        timebase_num integer NOT NULL,
        timebase_den integer NOT NULL,
        frame_sha256 varchar(64) NOT NULL,
        person_count integer NOT NULL,
        primary_present boolean NOT NULL DEFAULT true,
        multiple_persons boolean NOT NULL DEFAULT false,
        phone_detected boolean NOT NULL DEFAULT false,
        phone_ownership varchar(24) NOT NULL DEFAULT 'NONE',
        gaze_direction varchar(16) NOT NULL DEFAULT 'FORWARD',
        pose_yaw double precision,
        pose_pitch double precision,
        pose_roll double precision,
        uncertainty double precision NOT NULL DEFAULT 0.0,
        status varchar(16) NOT NULL DEFAULT 'OBSERVED',
        model_revision uuid,
        details jsonb NOT NULL,
        created_at timestamptz NOT NULL,
        UNIQUE(session_id, pts),
        FOREIGN KEY(session_id) REFERENCES observation_sessions(id),
        FOREIGN KEY(institution_id) REFERENCES authz_tenants(id),
        CHECK(pts >= 0),
        CHECK(timebase_num > 0 AND timebase_den > 0),
        CHECK(frame_sha256 ~ '^[0-9a-f]{64}$'),
        CHECK(person_count >= 0),
        CHECK(phone_ownership IN ('NONE', 'UNASSOCIATED', 'NEAR_HAND', 'UNKNOWN_OWNERSHIP')),
        CHECK(gaze_direction IN ('FORWARD', 'LOOKING_LEFT', 'LOOKING_RIGHT', 'LOOKING_UP',
          'LOOKING_DOWN', 'AWAY', 'UNKNOWN')),
        CHECK(uncertainty BETWEEN 0.0 AND 1.0),
        CHECK(status IN ('OBSERVED', 'UNCERTAIN', 'NOT_ANALYZED')),
        CHECK(jsonb_typeof(details) = 'object' AND octet_length(details::text) <= 16384)
      )
    """)
    predicate = "institution_id::text = current_setting('np.institution_id', true)"
    for table in ("observation_sessions", "observation_frames"):
        execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        execute(
            f"CREATE POLICY tenant_scope ON {table} USING ({predicate}) WITH CHECK ({predicate})"
        )
    execute("""
      CREATE FUNCTION np_guard_observation_frame_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN RAISE EXCEPTION 'Observation frames are immutable'; END; $$
    """)
    execute("""
      CREATE TRIGGER observation_frame_immutable BEFORE UPDATE OR DELETE ON observation_frames
        FOR EACH ROW EXECUTE FUNCTION np_guard_observation_frame_immutable()
    """)
    execute("""
      CREATE FUNCTION np_guard_observation_session_monotonic() RETURNS trigger LANGUAGE plpgsql
        AS $$
      BEGIN
        IF TG_OP = 'DELETE' THEN
          RAISE EXCEPTION 'Observation sessions cannot be deleted';
        END IF;
        IF NEW.institution_id <> OLD.institution_id
          OR NEW.attempt_id <> OLD.attempt_id
          OR NEW.exam_id <> OLD.exam_id
          OR NEW.recording_id <> OLD.recording_id
          OR NEW.source <> OLD.source THEN
          RAISE EXCEPTION 'Observation session immutable scope bindings modified';
        END IF;
        IF NEW.last_pts < OLD.last_pts OR NEW.frame_count < OLD.frame_count THEN
          RAISE EXCEPTION 'Observation session progression must be monotonic';
        END IF;
        RETURN NEW;
      END; $$
    """)
    execute("""
      CREATE TRIGGER observation_session_guard BEFORE UPDATE OR DELETE ON observation_sessions
        FOR EACH ROW EXECUTE FUNCTION np_guard_observation_session_monotonic()
    """)


def downgrade() -> None:
    execute("DROP TRIGGER IF EXISTS observation_session_guard ON observation_sessions")
    execute("DROP FUNCTION IF EXISTS np_guard_observation_session_monotonic()")
    execute("DROP TRIGGER IF EXISTS observation_frame_immutable ON observation_frames")
    execute("DROP FUNCTION IF EXISTS np_guard_observation_frame_immutable()")
    for table in ("observation_frames", "observation_sessions"):
        op.drop_table(table)
