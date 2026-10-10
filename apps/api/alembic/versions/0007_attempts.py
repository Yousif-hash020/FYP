"""Attempts, exact-policy acknowledgements and append-only workflow/retry records."""

import sqlalchemy as sa

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None
TABLES = ("attempts_attempts", "attempts_acknowledgements", "attempts_events", "attempts_receipts")


def upgrade() -> None:
    op.create_table(
        "attempts_attempts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("exam_id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("resume_state", sa.String(16), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("lease_generation", sa.Integer(), nullable=False),
        sa.Column("device_id", sa.Uuid(), nullable=True),
        sa.Column("session_fingerprint", sa.String(64), nullable=True),
        sa.Column("path", sa.String(16), nullable=False),
        sa.Column("alternative_approved", sa.Boolean(), nullable=False),
        sa.Column("acknowledged_policy_version", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("institution_id", "id"),
        sa.UniqueConstraint("institution_id", "id", "exam_id", "student_id"),
        sa.UniqueConstraint("institution_id", "exam_id", "student_id"),
        sa.ForeignKeyConstraint(
            ["institution_id", "exam_id"], ["exams_exams.institution_id", "exams_exams.id"]
        ),
        sa.ForeignKeyConstraint(
            ["institution_id", "student_id"],
            ["authz_principals.institution_id", "authz_principals.id"],
        ),
        sa.ForeignKeyConstraint(
            ["institution_id", "exam_id", "acknowledged_policy_version"],
            ["exams_policies.institution_id", "exams_policies.exam_id", "exams_policies.version"],
        ),
        sa.CheckConstraint(
            "state IN ('CREATED','CHECK_IN','READY','ACTIVE','DISCONNECTED',"
            "'INTERRUPTED','SUBMITTED','ENDED')"
        ),
        sa.CheckConstraint("resume_state IN ('CHECK_IN','READY','ACTIVE')"),
        sa.CheckConstraint("path IN ('standard','supervised')"),
        sa.CheckConstraint("revision > 0 AND lease_generation > 0"),
        sa.CheckConstraint("started_at IS NULL OR started_at >= created_at"),
        sa.CheckConstraint("ended_at IS NULL OR ended_at >= created_at"),
        sa.CheckConstraint("state NOT IN ('SUBMITTED','ENDED') OR ended_at IS NOT NULL"),
        sa.CheckConstraint("state <> 'ACTIVE' OR started_at IS NOT NULL"),
        sa.CheckConstraint("(device_id IS NULL) = (session_fingerprint IS NULL)"),
    )
    for field in ("institution_id", "exam_id", "student_id"):
        op.create_index(f"ix_attempts_attempts_{field}", "attempts_attempts", [field])
    op.create_table(
        "attempts_acknowledgements",
        sa.Column("institution_id", sa.Uuid(), primary_key=True),
        sa.Column("attempt_id", sa.Uuid(), primary_key=True),
        sa.Column("policy_version", sa.Integer(), primary_key=True),
        sa.Column("exam_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["institution_id", "attempt_id", "exam_id", "actor_id"],
            [
                "attempts_attempts.institution_id",
                "attempts_attempts.id",
                "attempts_attempts.exam_id",
                "attempts_attempts.student_id",
            ],
        ),
        sa.ForeignKeyConstraint(
            ["institution_id", "exam_id", "policy_version"],
            ["exams_policies.institution_id", "exams_policies.exam_id", "exams_policies.version"],
        ),
        sa.ForeignKeyConstraint(
            ["institution_id", "actor_id"],
            ["authz_principals.institution_id", "authz_principals.id"],
        ),
        sa.CheckConstraint("policy_version > 0"),
    )
    op.create_table(
        "attempts_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_id", sa.Uuid(), nullable=False),
        sa.Column("from_state", sa.String(16), nullable=False),
        sa.Column("to_state", sa.String(16), nullable=False),
        sa.Column("reason", sa.String(40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["institution_id", "attempt_id"],
            ["attempts_attempts.institution_id", "attempts_attempts.id"],
        ),
    )
    for field in ("institution_id", "attempt_id"):
        op.create_index(f"ix_attempts_events_{field}", "attempts_events", [field])
    op.create_table(
        "attempts_receipts",
        sa.Column("institution_id", sa.Uuid(), primary_key=True),
        sa.Column("attempt_id", sa.Uuid(), primary_key=True),
        sa.Column("command_id", sa.Uuid(), primary_key=True),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["institution_id", "attempt_id"],
            ["attempts_attempts.institution_id", "attempts_attempts.id"],
        ),
        sa.ForeignKeyConstraint(
            ["institution_id", "actor_id"],
            ["authz_principals.institution_id", "authz_principals.id"],
        ),
    )
    op.execute(
        sa.text("""
        CREATE FUNCTION np_immutable_attempt_record() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION 'Attempt history is append-only'; END $$
    """)
    )
    for table in TABLES:
        predicate = "institution_id::text = current_setting('np.institution_id', true)"
        op.execute(sa.text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"))
        op.execute(sa.text(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY"))
        op.execute(
            sa.text(
                f"CREATE POLICY tenant_scope ON {table} USING ({predicate}) "
                f"WITH CHECK ({predicate})"
            )
        )
        if table != "attempts_attempts":
            op.execute(
                sa.text(
                    f"CREATE TRIGGER immutable_attempt_record BEFORE UPDATE OR DELETE ON {table} "
                    "FOR EACH ROW EXECUTE FUNCTION np_immutable_attempt_record()"
                )
            )
    op.execute(
        sa.text("""
        CREATE FUNCTION np_guard_attempt() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF OLD.state IN ('SUBMITTED','ENDED') OR
             (NEW.institution_id, NEW.id, NEW.exam_id, NEW.student_id, NEW.created_at)
             IS DISTINCT FROM
             (OLD.institution_id, OLD.id, OLD.exam_id, OLD.student_id, OLD.created_at)
          THEN RAISE EXCEPTION 'Attempt anchors and final states are immutable'; END IF;
          RETURN NEW;
        END $$
    """)
    )
    op.execute(
        sa.text("""
        CREATE TRIGGER guard_attempt BEFORE UPDATE ON attempts_attempts
        FOR EACH ROW EXECUTE FUNCTION np_guard_attempt()
    """)
    )


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_table(table)
    op.execute(sa.text("DROP FUNCTION np_immutable_attempt_record()"))
    op.execute(sa.text("DROP FUNCTION np_guard_attempt()"))
