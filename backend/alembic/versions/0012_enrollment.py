"""Tenant-scoped consent, assisted alternatives and erasable encrypted references."""

import sqlalchemy as sa

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def execute(sql: str) -> None:
    op.execute(sa.text(sql))


def upgrade() -> None:
    execute("""
      CREATE TABLE enrollment_policies (
        id uuid PRIMARY KEY, institution_id uuid NOT NULL REFERENCES authz_tenants(id),
        version integer NOT NULL CHECK(version>0), body jsonb NOT NULL,
        notice_sha256 varchar(64) NOT NULL, command_id uuid NOT NULL,
        payload_sha256 varchar(64) NOT NULL, created_by uuid NOT NULL,
        created_at timestamptz NOT NULL, UNIQUE(institution_id,id),
        UNIQUE(institution_id,version), UNIQUE(institution_id,command_id),
        FOREIGN KEY(institution_id,created_by) REFERENCES authz_principals(institution_id,id),
        CHECK(length(notice_sha256)=64 AND length(payload_sha256)=64)
      )
    """)
    execute("""
      CREATE TABLE enrollment_records (
        institution_id uuid NOT NULL, student_id uuid NOT NULL,
        revision integer NOT NULL CHECK(revision>0), policy_id uuid, choice varchar(16),
        choice_expires_at timestamptz, withdrawn_at timestamptz,
        assistance_state varchar(16) NOT NULL, assistance_reason varchar(32),
        assistance_requested_at timestamptz, reference_generation integer NOT NULL,
        PRIMARY KEY(institution_id,student_id),
        FOREIGN KEY(institution_id,student_id) REFERENCES directory_people(institution_id,id),
        FOREIGN KEY(institution_id,policy_id) REFERENCES enrollment_policies(institution_id,id),
        CHECK(choice IS NULL OR choice IN ('BIOMETRIC','ASSISTED','DECLINED')),
        CHECK(assistance_state IN ('NONE','REQUESTED','APPROVED','DECLINED')),
        CHECK(reference_generation>=0)
      )
    """)
    execute("""
      CREATE TABLE enrollment_references (
        id uuid PRIMARY KEY, institution_id uuid NOT NULL, student_id uuid NOT NULL,
        policy_id uuid NOT NULL, policy_version integer NOT NULL, version integer NOT NULL,
        model_revision uuid NOT NULL, expires_at timestamptz NOT NULL,
        created_at timestamptz NOT NULL, state varchar(16) NOT NULL,
        nonce bytea, ciphertext bytea, ended_at timestamptz,
        UNIQUE(institution_id,id), UNIQUE(institution_id,student_id,version),
        FOREIGN KEY(institution_id,student_id)
          REFERENCES enrollment_records(institution_id,student_id),
        FOREIGN KEY(institution_id,policy_id) REFERENCES enrollment_policies(institution_id,id),
        FOREIGN KEY(institution_id,model_revision) REFERENCES analysis_models(institution_id,id),
        CHECK(version>0 AND policy_version>0 AND expires_at>created_at),
        CHECK(state IN ('ACTIVE','REVOKED','EXPIRED','DELETED')),
        CHECK((state='ACTIVE' AND octet_length(nonce)=12 AND nonce IS NOT NULL
               AND ciphertext IS NOT NULL AND octet_length(ciphertext) BETWEEN 80 AND 8208)
          OR (state<>'ACTIVE' AND nonce IS NULL AND ciphertext IS NULL))
      )
    """)
    execute("""
      CREATE UNIQUE INDEX enrollment_one_active_reference ON enrollment_references
        (institution_id,student_id) WHERE state='ACTIVE'
    """)
    execute("""
      CREATE TABLE enrollment_events (
        id uuid PRIMARY KEY, institution_id uuid NOT NULL, student_id uuid NOT NULL,
        actor_id uuid NOT NULL, command_id uuid NOT NULL, action varchar(32) NOT NULL,
        payload_sha256 varchar(64) NOT NULL, revision integer NOT NULL, object_id uuid,
        created_at timestamptz NOT NULL, UNIQUE(institution_id,actor_id,command_id),
        FOREIGN KEY(institution_id,student_id)
          REFERENCES enrollment_records(institution_id,student_id),
        FOREIGN KEY(institution_id,actor_id) REFERENCES authz_principals(institution_id,id),
        FOREIGN KEY(institution_id,object_id) REFERENCES enrollment_references(institution_id,id),
        CHECK(revision>0 AND length(payload_sha256)=64)
      )
    """)
    predicate = "institution_id::text = current_setting('np.institution_id', true)"
    for table in (
        "enrollment_policies",
        "enrollment_records",
        "enrollment_references",
        "enrollment_events",
    ):
        execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        execute(
            f"CREATE POLICY tenant_scope ON {table} USING ({predicate}) WITH CHECK ({predicate})"
        )
    execute("""
      CREATE FUNCTION np_guard_enrollment_history() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN RAISE EXCEPTION 'Enrollment history is immutable'; END; $$
    """)
    for table in ("enrollment_policies", "enrollment_events"):
        execute(
            f"CREATE TRIGGER enrollment_immutable BEFORE UPDATE OR DELETE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION np_guard_enrollment_history()"
        )
    execute("""
      CREATE FUNCTION np_guard_enrollment_record() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN
        IF TG_OP='DELETE' OR NEW.institution_id<>OLD.institution_id
          OR NEW.student_id<>OLD.student_id OR NEW.revision<>OLD.revision+1
          OR NEW.reference_generation<OLD.reference_generation THEN
          RAISE EXCEPTION 'Invalid enrollment revision';
        END IF;
        RETURN NEW;
      END; $$
    """)
    execute("""
      CREATE TRIGGER enrollment_record_guard BEFORE UPDATE OR DELETE ON enrollment_records
        FOR EACH ROW EXECUTE FUNCTION np_guard_enrollment_record()
    """)
    execute("""
      CREATE FUNCTION np_guard_enrollment_reference() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN
        IF TG_OP='DELETE' OR OLD.state<>'ACTIVE'
          OR NEW.state NOT IN ('REVOKED','EXPIRED','DELETED')
          OR NEW.nonce IS NOT NULL OR NEW.ciphertext IS NOT NULL
          OR (to_jsonb(NEW)-ARRAY['state','nonce','ciphertext','ended_at'])
            IS DISTINCT FROM (to_jsonb(OLD)-ARRAY['state','nonce','ciphertext','ended_at']) THEN
          RAISE EXCEPTION 'Reference anchors are immutable and erased bytes cannot return';
        END IF;
        RETURN NEW;
      END; $$
    """)
    execute("""
      CREATE TRIGGER enrollment_reference_guard BEFORE UPDATE OR DELETE ON enrollment_references
        FOR EACH ROW EXECUTE FUNCTION np_guard_enrollment_reference()
    """)


def downgrade() -> None:
    for table in (
        "enrollment_events",
        "enrollment_references",
        "enrollment_records",
        "enrollment_policies",
    ):
        op.drop_table(table)
    for function in (
        "np_guard_enrollment_reference",
        "np_guard_enrollment_record",
        "np_guard_enrollment_history",
    ):
        execute(f"DROP FUNCTION {function}()")
