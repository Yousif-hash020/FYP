"""Immutable model provenance, evaluations and governed active bindings."""

import sqlalchemy as sa

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

IMMUTABLE = (
    "analysis_models",
    "analysis_gates",
    "analysis_reports",
    "analysis_decisions",
    "analysis_deployments",
)
TABLES = (*IMMUTABLE, "analysis_bindings")


def execute(sql: str) -> None:
    op.execute(sa.text(sql))


def upgrade() -> None:
    execute("""
      CREATE TABLE analysis_models (
        id uuid PRIMARY KEY, institution_id uuid NOT NULL REFERENCES authz_tenants(id),
        quarantine_id uuid NOT NULL, task varchar(32) NOT NULL, manifest jsonb NOT NULL,
        manifest_sha256 varchar(64) NOT NULL, command_id uuid NOT NULL,
        payload_sha256 varchar(64) NOT NULL, created_by uuid NOT NULL,
        created_at timestamptz NOT NULL,
        UNIQUE(institution_id,id), UNIQUE(institution_id,id,task),
        UNIQUE(institution_id,command_id),
        FOREIGN KEY(institution_id,created_by) REFERENCES authz_principals(institution_id,id),
        CHECK(length(manifest_sha256)=64 AND length(payload_sha256)=64),
        CHECK(task IN ('person_objects','face_verification','presentation_attack','pose','audio'))
      )
    """)
    execute("""
      CREATE TABLE analysis_gates (
        id uuid PRIMARY KEY, institution_id uuid NOT NULL REFERENCES authz_tenants(id),
        task varchar(32) NOT NULL, policy jsonb NOT NULL, command_id uuid NOT NULL,
        payload_sha256 varchar(64) NOT NULL, created_by uuid NOT NULL,
        created_at timestamptz NOT NULL,
        UNIQUE(institution_id,id), UNIQUE(institution_id,command_id),
        FOREIGN KEY(institution_id,created_by) REFERENCES authz_principals(institution_id,id),
        CHECK(length(payload_sha256)=64),
        CHECK(task IN ('person_objects','face_verification','presentation_attack','pose','audio'))
      )
    """)
    execute("""
      CREATE TABLE analysis_reports (
        id uuid PRIMARY KEY, institution_id uuid NOT NULL, model_revision uuid NOT NULL,
        kind varchar(32) NOT NULL, report jsonb NOT NULL, signature varchar(64) NOT NULL,
        payload_sha256 varchar(64) NOT NULL, created_by uuid NOT NULL,
        created_at timestamptz NOT NULL,
        UNIQUE(institution_id,id,model_revision),
        FOREIGN KEY(institution_id,model_revision) REFERENCES analysis_models(institution_id,id),
        FOREIGN KEY(institution_id,created_by) REFERENCES authz_principals(institution_id,id),
        CHECK(kind IN ('STRUCTURAL_VALIDATION','INDEPENDENT_EVALUATION')),
        CHECK(length(signature)=64 AND length(payload_sha256)=64)
      )
    """)
    execute("""
      CREATE TABLE analysis_decisions (
        id uuid PRIMARY KEY, institution_id uuid NOT NULL, model_revision uuid NOT NULL,
        action varchar(16) NOT NULL, generation integer NOT NULL CHECK(generation>0),
        validation_report_id uuid, evaluation_report_id uuid,
        approval_basis_sha256 varchar(64) NOT NULL, command_id uuid NOT NULL,
        payload_sha256 varchar(64) NOT NULL, created_by uuid NOT NULL,
        created_at timestamptz NOT NULL,
        UNIQUE(institution_id,id), UNIQUE(institution_id,command_id),
        UNIQUE(institution_id,model_revision,generation),
        FOREIGN KEY(institution_id,model_revision) REFERENCES analysis_models(institution_id,id),
        FOREIGN KEY(institution_id,validation_report_id,model_revision)
          REFERENCES analysis_reports(institution_id,id,model_revision),
        FOREIGN KEY(institution_id,evaluation_report_id,model_revision)
          REFERENCES analysis_reports(institution_id,id,model_revision),
        FOREIGN KEY(institution_id,created_by) REFERENCES authz_principals(institution_id,id),
        CHECK(action IN ('APPROVE','REVOKE')),
        CHECK(action<>'APPROVE' OR
          (validation_report_id IS NOT NULL AND evaluation_report_id IS NOT NULL)),
        CHECK(length(approval_basis_sha256)=64 AND length(payload_sha256)=64)
      )
    """)
    execute("""
      CREATE TABLE analysis_bindings (
        institution_id uuid NOT NULL, task varchar(32) NOT NULL, model_revision uuid NOT NULL,
        revision integer NOT NULL CHECK(revision>0), PRIMARY KEY(institution_id,task),
        FOREIGN KEY(institution_id,model_revision,task)
          REFERENCES analysis_models(institution_id,id,task)
      )
    """)
    execute("""
      CREATE TABLE analysis_deployments (
        id uuid PRIMARY KEY, institution_id uuid NOT NULL, task varchar(32) NOT NULL,
        model_revision uuid NOT NULL, revision integer NOT NULL, action varchar(16) NOT NULL,
        command_id uuid NOT NULL, payload_sha256 varchar(64) NOT NULL,
        created_by uuid NOT NULL, created_at timestamptz NOT NULL,
        UNIQUE(institution_id,task,revision), UNIQUE(institution_id,command_id),
        FOREIGN KEY(institution_id,model_revision,task)
          REFERENCES analysis_models(institution_id,id,task),
        FOREIGN KEY(institution_id,created_by) REFERENCES authz_principals(institution_id,id),
        CHECK(action IN ('PROMOTE','ROLLBACK')), CHECK(revision>0 AND length(payload_sha256)=64)
      )
    """)
    predicate = "institution_id::text = current_setting('np.institution_id', true)"
    for table in TABLES:
        execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        execute(
            f"CREATE POLICY tenant_scope ON {table} USING ({predicate}) WITH CHECK ({predicate})"
        )
    execute("""
      CREATE FUNCTION np_guard_analysis_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN RAISE EXCEPTION 'Model provenance and governance history are immutable'; END; $$
    """)
    for table in IMMUTABLE:
        execute(
            f"CREATE TRIGGER immutable_analysis BEFORE UPDATE OR DELETE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION np_guard_analysis_immutable()"
        )
        op.create_index(f"ix_{table}_tenant", table, ["institution_id"])
    execute("""
      CREATE FUNCTION np_guard_analysis_binding() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN
        IF TG_OP='DELETE' OR NEW.institution_id<>OLD.institution_id OR NEW.task<>OLD.task
           OR NEW.revision<>OLD.revision+1 THEN
          RAISE EXCEPTION 'Invalid model binding revision';
        END IF;
        RETURN NEW;
      END; $$
    """)
    execute(
        "CREATE TRIGGER immutable_analysis_binding BEFORE UPDATE OR DELETE ON analysis_bindings "
        "FOR EACH ROW EXECUTE FUNCTION np_guard_analysis_binding()"
    )


def downgrade() -> None:
    for table in (
        "analysis_deployments",
        "analysis_bindings",
        "analysis_decisions",
        "analysis_reports",
        "analysis_gates",
        "analysis_models",
    ):
        op.drop_table(table)
    execute("DROP FUNCTION np_guard_analysis_binding()")
    execute("DROP FUNCTION np_guard_analysis_immutable()")
