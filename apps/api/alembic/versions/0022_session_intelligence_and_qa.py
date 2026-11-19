"""Evidence-grounded session intelligence cache and verifiable Q&A audit trail."""

import sqlalchemy as sa

from alembic import op

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None


def execute(sql: str) -> None:
    op.execute(sa.text(sql))


def upgrade() -> None:
    predicate = "institution_id::text = current_setting('np.institution_id', true)"

    # 1. session_summary_cache
    execute("""
      CREATE TABLE session_summary_cache (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL,
        attempt_id uuid NOT NULL,
        generation_mode varchar(32) NOT NULL,
        cache_hash varchar(64) NOT NULL,
        summary_payload jsonb NOT NULL,
        is_invalidated boolean NOT NULL DEFAULT false,
        created_at timestamptz NOT NULL,
        updated_at timestamptz NOT NULL,
        CHECK (generation_mode IN ('DETERMINISTIC_TEMPLATE', 'MODEL_ASSISTED')),
        CHECK (length(cache_hash) = 64),
        CHECK (jsonb_typeof(summary_payload) = 'object')
      )
    """)
    execute(
        "CREATE INDEX ix_session_summary_cache_attempt ON "
        "session_summary_cache(institution_id, attempt_id)"
    )
    execute("ALTER TABLE session_summary_cache ENABLE ROW LEVEL SECURITY")
    execute("ALTER TABLE session_summary_cache FORCE ROW LEVEL SECURITY")
    execute(
        f"CREATE POLICY tenant_scope ON session_summary_cache "
        f"USING ({predicate}) WITH CHECK ({predicate})"
    )

    # 2. question_answering_audits
    execute("""
      CREATE TABLE question_answering_audits (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL,
        attempt_id uuid NOT NULL,
        actor_id uuid NOT NULL,
        question varchar(500) NOT NULL,
        answer text NOT NULL,
        is_supported boolean NOT NULL,
        citations jsonb NOT NULL DEFAULT '[]'::jsonb,
        confidence float NOT NULL DEFAULT 1.0,
        created_at timestamptz NOT NULL,
        CHECK (length(trim(question)) >= 3 AND length(question) <= 500),
        CHECK (length(trim(answer)) >= 1),
        CHECK (confidence >= 0.0 AND confidence <= 1.0)
      )
    """)
    execute(
        "CREATE INDEX ix_qa_audits_attempt ON "
        "question_answering_audits(institution_id, attempt_id, created_at DESC)"
    )
    execute(
        "CREATE INDEX ix_qa_audits_actor ON "
        "question_answering_audits(institution_id, actor_id, created_at DESC)"
    )
    execute("ALTER TABLE question_answering_audits ENABLE ROW LEVEL SECURITY")
    execute("ALTER TABLE question_answering_audits FORCE ROW LEVEL SECURITY")
    execute(
        f"CREATE POLICY tenant_scope ON question_answering_audits "
        f"USING ({predicate}) WITH CHECK ({predicate})"
    )


def downgrade() -> None:
    op.drop_table("question_answering_audits")
    op.drop_table("session_summary_cache")
