"""Tenant-scoped immutable live requests and owner acknowledgement timestamps."""

import sqlalchemy as sa

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "attempts_live_requests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("command_id", sa.Uuid(), nullable=False),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("message", sa.String(500), nullable=False),
        sa.Column("policy_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(
            ["institution_id", "attempt_id"],
            ["attempts_attempts.institution_id", "attempts_attempts.id"],
        ),
        sa.ForeignKeyConstraint(
            ["institution_id", "actor_id"],
            ["authz_principals.institution_id", "authz_principals.id"],
        ),
        sa.UniqueConstraint("institution_id", "attempt_id", "actor_id", "command_id"),
        sa.CheckConstraint("kind IN ('message','reverification')"),
        sa.CheckConstraint("length(message) BETWEEN 1 AND 500"),
        sa.CheckConstraint("policy_version > 0 AND length(payload_hash) = 64"),
        sa.CheckConstraint("expires_at > created_at"),
        sa.CheckConstraint("acknowledged_at IS NULL OR acknowledged_at >= created_at"),
    )
    for column in ("institution_id", "attempt_id"):
        op.create_index(f"ix_attempts_live_requests_{column}", "attempts_live_requests", [column])
    predicate = "institution_id::text = current_setting('np.institution_id', true)"
    op.execute(sa.text("ALTER TABLE attempts_live_requests ENABLE ROW LEVEL SECURITY"))
    op.execute(sa.text("ALTER TABLE attempts_live_requests FORCE ROW LEVEL SECURITY"))
    op.execute(
        sa.text(
            f"CREATE POLICY tenant_scope ON attempts_live_requests USING ({predicate}) "
            f"WITH CHECK ({predicate})"
        )
    )
    op.execute(
        sa.text("""
        CREATE FUNCTION np_guard_live_request() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF TG_OP = 'DELETE' THEN RAISE EXCEPTION 'Live request anchors are immutable'; END IF;
          IF OLD.acknowledged_at IS NOT NULL OR NEW.acknowledged_at IS NULL OR
             (to_jsonb(NEW) - 'acknowledged_at') IS DISTINCT FROM
             (to_jsonb(OLD) - 'acknowledged_at')
          THEN RAISE EXCEPTION 'Live request anchors are immutable'; END IF;
          RETURN NEW;
        END $$
    """)
    )
    op.execute(
        sa.text(
            "CREATE TRIGGER guard_live_request BEFORE UPDATE OR DELETE ON attempts_live_requests "
            "FOR EACH ROW EXECUTE FUNCTION np_guard_live_request()"
        )
    )


def downgrade() -> None:
    op.drop_table("attempts_live_requests")
    op.execute(sa.text("DROP FUNCTION np_guard_live_request()"))
