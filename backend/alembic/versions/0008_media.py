"""Opaque attempt rooms and short-lived session-bound signaling capabilities."""

import sqlalchemy as sa

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "media_rooms",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("institution_id", "id", "attempt_id"),
        sa.UniqueConstraint("institution_id", "attempt_id"),
        sa.ForeignKeyConstraint(
            ["institution_id", "attempt_id"],
            ["attempts_attempts.institution_id", "attempts_attempts.id"],
        ),
    )
    op.create_table(
        "media_grants",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_id", sa.Uuid(), nullable=False),
        sa.Column("room_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("purpose", sa.String(16), nullable=False),
        sa.Column("command_id", sa.Uuid(), nullable=False),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("session_fingerprint", sa.String(64), nullable=False),
        sa.Column("device_id", sa.Uuid(), nullable=True),
        sa.Column("lease_generation", sa.Integer(), nullable=False),
        sa.Column("policy_version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("institution_id", "id"),
        sa.UniqueConstraint("institution_id", "actor_id", "command_id"),
        sa.ForeignKeyConstraint(
            ["institution_id", "room_id", "attempt_id"],
            ["media_rooms.institution_id", "media_rooms.id", "media_rooms.attempt_id"],
        ),
        sa.ForeignKeyConstraint(
            ["institution_id", "actor_id"],
            ["authz_principals.institution_id", "authz_principals.id"],
        ),
        sa.CheckConstraint("purpose IN ('student','invigilator')"),
        sa.CheckConstraint("status IN ('ISSUED','REVOKED')"),
        sa.CheckConstraint("lease_generation > 0 AND policy_version > 0"),
        sa.CheckConstraint("length(session_fingerprint) = 64 AND length(payload_hash) = 64"),
        sa.CheckConstraint(
            "expires_at > created_at AND expires_at <= created_at + interval '60 seconds'"
        ),
        sa.CheckConstraint("(purpose = 'student') = (device_id IS NOT NULL)"),
    )
    op.execute(
        sa.text("""
        CREATE FUNCTION np_guard_media_record() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF TG_TABLE_NAME = 'media_rooms' OR TG_OP = 'DELETE' THEN
            RAISE EXCEPTION 'Media anchors are immutable';
          END IF;
          IF OLD.status <> 'ISSUED' OR NEW.status <> 'REVOKED' OR
             (to_jsonb(NEW) - 'status') IS DISTINCT FROM (to_jsonb(OLD) - 'status')
          THEN RAISE EXCEPTION 'Media grant anchors are immutable'; END IF;
          RETURN NEW;
        END $$
    """)
    )
    for table in ("media_rooms", "media_grants"):
        op.create_index(f"ix_{table}_institution_id", table, ["institution_id"])
        if table == "media_grants":
            op.create_index("ix_media_grants_attempt_id", table, ["attempt_id"])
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
            sa.text(
                f"CREATE TRIGGER guard_media_record BEFORE UPDATE OR DELETE ON {table} "
                "FOR EACH ROW EXECUTE FUNCTION np_guard_media_record()"
            )
        )


def downgrade() -> None:
    op.drop_table("media_grants")
    op.drop_table("media_rooms")
    op.execute(sa.text("DROP FUNCTION np_guard_media_record()"))
