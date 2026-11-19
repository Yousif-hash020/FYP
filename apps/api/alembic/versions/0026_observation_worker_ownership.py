"""Protect camera-worker observation streams from browser ingestion."""

import sqlalchemy as sa

from alembic import op

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("observation_sessions", sa.Column("worker_id", sa.Uuid(), nullable=True))
    op.create_unique_constraint(
        "uq_observation_worker", "observation_sessions", ["institution_id", "worker_id"]
    )
    op.create_check_constraint(
        "ck_observation_worker_camera",
        "observation_sessions",
        "worker_id IS NULL OR source='camera'",
    )
    op.execute(
        sa.text("""
      CREATE FUNCTION np_guard_observation_worker_scope() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN
        IF NEW.worker_id IS DISTINCT FROM OLD.worker_id THEN
          RAISE EXCEPTION 'Observation worker binding is immutable';
        END IF;
        RETURN NEW;
      END; $$
    """)
    )
    op.execute(
        sa.text("""
      CREATE TRIGGER observation_worker_guard BEFORE UPDATE ON observation_sessions
        FOR EACH ROW EXECUTE FUNCTION np_guard_observation_worker_scope()
    """)
    )


def downgrade() -> None:
    op.execute(sa.text("DROP TRIGGER observation_worker_guard ON observation_sessions"))
    op.execute(sa.text("DROP FUNCTION np_guard_observation_worker_scope()"))
    op.drop_constraint("ck_observation_worker_camera", "observation_sessions", type_="check")
    op.drop_constraint("uq_observation_worker", "observation_sessions", type_="unique")
    op.drop_column("observation_sessions", "worker_id")
