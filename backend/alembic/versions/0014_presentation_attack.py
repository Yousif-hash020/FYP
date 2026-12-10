"""Durable separate PAD choices and immutable command/check metadata."""

import sqlalchemy as sa

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def execute(sql: str) -> None:
    op.execute(sa.text(sql))


def upgrade() -> None:
    execute("""
      CREATE TABLE pad_choices (
        institution_id uuid NOT NULL, attempt_id uuid NOT NULL,
        exam_id uuid NOT NULL, student_id uuid NOT NULL,
        revision integer NOT NULL CHECK(revision>0), choice varchar(16),
        choice_policy_version integer, choice_revision integer NOT NULL CHECK(choice_revision>=0),
        choice_notice_sha256 varchar(64), choice_recorded_at timestamptz,
        withdrawn_at timestamptz, dispatch_count integer NOT NULL,
        last_checked_at timestamptz,
        PRIMARY KEY(institution_id,attempt_id),
        FOREIGN KEY(institution_id,attempt_id,exam_id,student_id)
          REFERENCES attempts_attempts(institution_id,id,exam_id,student_id),
        FOREIGN KEY(institution_id,exam_id,choice_policy_version)
          REFERENCES exams_policies(institution_id,exam_id,version),
        CHECK(choice IS NULL OR choice IN ('ALLOW_PAD','ASSISTED','DECLINED')),
        CHECK(dispatch_count BETWEEN 0 AND 64),
        CHECK(choice_notice_sha256 IS NULL OR choice_notice_sha256 ~ '^[0-9a-f]{64}$'),
        CHECK(choice_policy_version IS NULL OR choice_policy_version>0),
        CHECK(choice_revision<=revision)
      )
    """)
    execute("""
      CREATE TABLE pad_receipts (
        id uuid PRIMARY KEY, institution_id uuid NOT NULL, attempt_id uuid NOT NULL,
        actor_id uuid NOT NULL, command_id uuid NOT NULL, action varchar(32) NOT NULL,
        payload_sha256 varchar(64) NOT NULL, revision integer NOT NULL,
        created_at timestamptz NOT NULL, UNIQUE(institution_id,actor_id,command_id),
        FOREIGN KEY(institution_id,attempt_id) REFERENCES pad_choices(institution_id,attempt_id),
        FOREIGN KEY(institution_id,actor_id) REFERENCES authz_principals(institution_id,id),
        CHECK(action IN ('ALLOW_PAD','CHOOSE_ASSISTED','DECLINE','WITHDRAW','CHECK')),
        CHECK(payload_sha256 ~ '^[0-9a-f]{64}$' AND revision>0)
      )
    """)
    execute("""
      CREATE TABLE pad_checks (
        id uuid PRIMARY KEY, institution_id uuid NOT NULL, attempt_id uuid NOT NULL,
        reason varchar(48) NOT NULL, request_json jsonb NOT NULL,
        status varchar(16) NOT NULL DEFAULT 'NOT_ANALYZED', created_at timestamptz NOT NULL,
        FOREIGN KEY(institution_id,attempt_id) REFERENCES pad_choices(institution_id,attempt_id),
        CHECK(status='NOT_ANALYZED'),
        CHECK(length(reason)>0),
        CHECK(jsonb_typeof(request_json)='object' AND octet_length(request_json::text)<=8192)
      )
    """)
    predicate = "institution_id::text = current_setting('np.institution_id', true)"
    for table in ("pad_choices", "pad_receipts", "pad_checks"):
        execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        execute(
            f"CREATE POLICY tenant_scope ON {table} USING ({predicate}) WITH CHECK ({predicate})"
        )
    execute("""
      CREATE FUNCTION np_guard_pad_history() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN RAISE EXCEPTION 'PAD history is immutable'; END; $$
    """)
    for table in ("pad_receipts", "pad_checks"):
        execute(
            f"CREATE TRIGGER pad_immutable BEFORE UPDATE OR DELETE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION np_guard_pad_history()"
        )
    execute("""
      CREATE FUNCTION np_guard_pad_choice() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN
        IF TG_OP='DELETE' OR NEW.institution_id<>OLD.institution_id
          OR NEW.attempt_id<>OLD.attempt_id OR NEW.exam_id<>OLD.exam_id
          OR NEW.student_id<>OLD.student_id OR NEW.revision<>OLD.revision+1
          OR NEW.dispatch_count<OLD.dispatch_count OR NEW.choice_revision<OLD.choice_revision THEN
          RAISE EXCEPTION 'Invalid PAD choice revision';
        END IF;
        RETURN NEW;
      END; $$
    """)
    execute("""
      CREATE TRIGGER pad_choice_guard BEFORE UPDATE OR DELETE ON pad_choices
        FOR EACH ROW EXECUTE FUNCTION np_guard_pad_choice()
    """)


def downgrade() -> None:
    for table in ("pad_checks", "pad_receipts", "pad_choices"):
        op.drop_table(table)
    execute("DROP FUNCTION np_guard_pad_choice()")
    execute("DROP FUNCTION np_guard_pad_history()")
