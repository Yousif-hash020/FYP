"""Exam schedules, immutable policy versions and tenant-scoped assignments."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None
TABLES = ("exams_exams", "exams_policies", "exams_enrollments", "exams_invigilators")


def upgrade() -> None:
    op.create_table(
        "exams_exams",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), sa.ForeignKey("authz_tenants.id"), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("course", sa.String(120), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("policy_version", sa.Integer(), nullable=False),
        sa.UniqueConstraint("institution_id", "id"),
        sa.CheckConstraint("status IN ('draft','published','closed')"),
        sa.CheckConstraint("revision > 0 AND policy_version > 0"),
        sa.CheckConstraint(
            "end_at >= start_at + interval '1 minute' AND end_at <= start_at + interval '8 hours'"
        ),
    )
    op.create_index("ix_exams_exams_institution_id", "exams_exams", ["institution_id"])
    op.create_table(
        "exams_policies",
        sa.Column("institution_id", sa.Uuid(), primary_key=True),
        sa.Column("exam_id", sa.Uuid(), primary_key=True),
        sa.Column("version", sa.Integer(), primary_key=True),
        sa.Column("policy", JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["institution_id", "exam_id"], ["exams_exams.institution_id", "exams_exams.id"]
        ),
        sa.CheckConstraint("version > 0"),
    )
    for table in ("exams_enrollments", "exams_invigilators"):
        op.create_table(
            table,
            sa.Column("institution_id", sa.Uuid(), primary_key=True),
            sa.Column("exam_id", sa.Uuid(), primary_key=True),
            sa.Column("principal_id", sa.Uuid(), primary_key=True),
            sa.ForeignKeyConstraint(
                ["institution_id", "exam_id"], ["exams_exams.institution_id", "exams_exams.id"]
            ),
            sa.ForeignKeyConstraint(
                ["institution_id", "principal_id"],
                ["authz_principals.institution_id", "authz_principals.id"],
            ),
        )
        op.create_index(f"ix_{table}_participant", table, ["institution_id", "principal_id"])
    op.create_foreign_key(
        "fk_exams_current_policy",
        "exams_exams",
        "exams_policies",
        ["institution_id", "id", "policy_version"],
        ["institution_id", "exam_id", "version"],
        deferrable=True,
        initially="DEFERRED",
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
    op.execute(
        sa.text("""
        CREATE FUNCTION np_immutable_exam_policy() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION 'Exam policy history is append-only'; END $$
    """)
    )
    op.execute(
        sa.text("""
        CREATE TRIGGER immutable_exam_policy BEFORE UPDATE OR DELETE ON exams_policies
        FOR EACH ROW EXECUTE FUNCTION np_immutable_exam_policy()
    """)
    )


def downgrade() -> None:
    op.drop_constraint("fk_exams_current_policy", "exams_exams", type_="foreignkey")
    for table in reversed(TABLES):
        op.drop_table(table)
    op.execute(sa.text("DROP FUNCTION np_immutable_exam_policy()"))
