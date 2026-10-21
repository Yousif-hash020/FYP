"""Durable verification choices/schedules and immutable check/command metadata."""

import sqlalchemy as sa

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def execute(sql: str) -> None:
    op.execute(sa.text(sql))


def upgrade() -> None:
    execute("""
      CREATE TABLE verification_schedules (
        institution_id uuid NOT NULL, attempt_id uuid NOT NULL,
        exam_id uuid NOT NULL, student_id uuid NOT NULL,
        revision integer NOT NULL CHECK(revision>0), choice varchar(16),
        choice_policy_version integer, choice_revision integer NOT NULL CHECK(choice_revision>=0),
        choice_notice_sha256 varchar(64),
        withdrawn_at timestamptz, body jsonb, dispatch_count integer NOT NULL,
        PRIMARY KEY(institution_id,attempt_id),
        FOREIGN KEY(institution_id,attempt_id,exam_id,student_id)
          REFERENCES attempts_attempts(institution_id,id,exam_id,student_id),
        FOREIGN KEY(institution_id,exam_id,choice_policy_version)
          REFERENCES exams_policies(institution_id,exam_id,version),
        CHECK(choice IS NULL OR choice IN ('BIOMETRIC','ASSISTED','DECLINED')),
        CHECK(dispatch_count BETWEEN 0 AND 64),
        CHECK(choice_notice_sha256 IS NULL OR length(choice_notice_sha256)=64),
        CHECK(body IS NULL OR octet_length(body::text)<=262144)
      )
    """)
    execute("""
      CREATE TABLE verification_receipts (
        id uuid PRIMARY KEY, institution_id uuid NOT NULL, attempt_id uuid NOT NULL,
        actor_id uuid NOT NULL, command_id uuid NOT NULL, action varchar(32) NOT NULL,
        payload_sha256 varchar(64) NOT NULL, revision integer NOT NULL,
        created_at timestamptz NOT NULL, UNIQUE(institution_id,actor_id,command_id),
        FOREIGN KEY(institution_id,attempt_id)
          REFERENCES verification_schedules(institution_id,attempt_id),
        FOREIGN KEY(institution_id,actor_id) REFERENCES authz_principals(institution_id,id),
        CHECK(length(payload_sha256)=64 AND revision>0)
      )
    """)
    execute("""
      CREATE TABLE verification_checks (
        id uuid PRIMARY KEY, institution_id uuid NOT NULL, attempt_id uuid NOT NULL,
        kind varchar(24) NOT NULL, reason varchar(48) NOT NULL,
        request_json jsonb NOT NULL, created_at timestamptz NOT NULL,
        FOREIGN KEY(institution_id,attempt_id)
          REFERENCES verification_schedules(institution_id,attempt_id),
        CHECK(kind IN ('PRE_EXAM','CADENCE','RECONNECT','STAFF_REQUEST')),
        CHECK(octet_length(request_json::text)<=8192)
      )
    """)
    predicate = "institution_id::text = current_setting('np.institution_id', true)"
    for table in ("verification_schedules", "verification_receipts", "verification_checks"):
        execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        execute(
            f"CREATE POLICY tenant_scope ON {table} USING ({predicate}) WITH CHECK ({predicate})"
        )
    execute("""
      CREATE FUNCTION np_guard_verification_history() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN RAISE EXCEPTION 'Verification history is immutable'; END; $$
    """)
    for table in ("verification_receipts", "verification_checks"):
        execute(
            f"CREATE TRIGGER verification_immutable BEFORE UPDATE OR DELETE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION np_guard_verification_history()"
        )
    execute("""
      CREATE FUNCTION np_guard_verification_schedule() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN
        IF TG_OP='DELETE' OR NEW.institution_id<>OLD.institution_id
          OR NEW.attempt_id<>OLD.attempt_id OR NEW.exam_id<>OLD.exam_id
          OR NEW.student_id<>OLD.student_id OR NEW.revision<>OLD.revision+1
          OR NEW.dispatch_count<OLD.dispatch_count THEN
          RAISE EXCEPTION 'Invalid verification schedule revision';
        END IF;
        RETURN NEW;
      END; $$
    """)
    execute("""
      CREATE TRIGGER verification_schedule_guard BEFORE UPDATE OR DELETE ON verification_schedules
        FOR EACH ROW EXECUTE FUNCTION np_guard_verification_schedule()
    """)


def downgrade() -> None:
    for table in ("verification_checks", "verification_receipts", "verification_schedules"):
        op.drop_table(table)
    execute("DROP FUNCTION np_guard_verification_schedule()")
    execute("DROP FUNCTION np_guard_verification_history()")
