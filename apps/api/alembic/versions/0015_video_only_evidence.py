"""Reject new non-video evidence while preserving immutable historical rows."""

import sqlalchemy as sa

from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        sa.text("""
      CREATE FUNCTION np_guard_video_recording_insert() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN
        IF NEW.source NOT IN ('camera','screen_share') THEN
          RAISE EXCEPTION 'Only video recording sources are permitted';
        END IF;
        RETURN NEW;
      END; $$
    """)
    )
    op.execute(
        sa.text("""
      CREATE TRIGGER video_recording_insert_guard BEFORE INSERT ON evidence_recordings
        FOR EACH ROW EXECUTE FUNCTION np_guard_video_recording_insert()
    """)
    )
    op.execute(
        sa.text("""
      CREATE FUNCTION np_guard_video_segment_insert() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN
        IF NOT COALESCE(
          jsonb_typeof(NEW.manifest)='object'
          AND NEW.manifest->>'source' IN ('camera','screen_share')
          AND NEW.manifest->>'media_type'='video/webm', false) THEN
          RAISE EXCEPTION 'Only video recording segments are permitted';
        END IF;
        RETURN NEW;
      END; $$
    """)
    )
    op.execute(
        sa.text("""
      CREATE TRIGGER video_segment_insert_guard BEFORE INSERT ON evidence_segments
        FOR EACH ROW EXECUTE FUNCTION np_guard_video_segment_insert()
    """)
    )


def downgrade() -> None:
    for statement in (
        "DROP TRIGGER video_segment_insert_guard ON evidence_segments",
        "DROP TRIGGER video_recording_insert_guard ON evidence_recordings",
        "DROP FUNCTION np_guard_video_segment_insert()",
        "DROP FUNCTION np_guard_video_recording_insert()",
    ):
        op.execute(sa.text(statement))
