"""Human review decisions, student counterevidence, and independent appeals."""

import sqlalchemy as sa

from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None


def execute(sql: str) -> None:
    op.execute(sa.text(sql))


def upgrade() -> None:
    predicate = "institution_id::text = current_setting('np.institution_id', true)"

    # 1. review_decisions
    execute("""
      CREATE TABLE review_decisions (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL,
        incident_id uuid NOT NULL,
        reviewer_id uuid NOT NULL,
        decision varchar(32) NOT NULL,
        rationale text NOT NULL,
        benign_category varchar(48),
        policy_version integer NOT NULL DEFAULT 1,
        findings jsonb NOT NULL DEFAULT '{}'::jsonb,
        created_at timestamptz NOT NULL,
        FOREIGN KEY(incident_id) REFERENCES incidents(id),
        CHECK(decision IN ('DISMISS', 'FOLLOW_UP_REQUIRED', 'CONFIRM_ANOMALY', 'ESCALATE')),
        CHECK(benign_category IS NULL OR benign_category IN (
          'LIGHTING_ARTIFACT', 'PERMITTED_MOVEMENT', 'TECHNICAL_GLITCH',
          'EXTERNAL_NOISE', 'EQUIPMENT_RECALIBRATION', 'OTHER_BENIGN'
        )),
        CHECK(length(rationale) >= 10 AND length(rationale) <= 2000),
        CHECK(jsonb_typeof(findings) = 'object' AND octet_length(findings::text) <= 32768)
      )
    """)
    execute(
        "CREATE INDEX ix_review_decisions_incident ON "
        "review_decisions(institution_id, incident_id, created_at DESC)"
    )
    execute(
        "CREATE INDEX ix_review_decisions_reviewer ON "
        "review_decisions(institution_id, reviewer_id, created_at DESC)"
    )
    execute("ALTER TABLE review_decisions ENABLE ROW LEVEL SECURITY")
    execute("ALTER TABLE review_decisions FORCE ROW LEVEL SECURITY")
    execute(
        f"CREATE POLICY tenant_scope ON review_decisions "
        f"USING ({predicate}) WITH CHECK ({predicate})"
    )

    # 2. student_counterevidence
    execute("""
      CREATE TABLE student_counterevidence (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL,
        incident_id uuid NOT NULL,
        student_id uuid NOT NULL,
        statement text NOT NULL,
        attachments jsonb NOT NULL DEFAULT '[]'::jsonb,
        submitted_at timestamptz NOT NULL,
        FOREIGN KEY(incident_id) REFERENCES incidents(id),
        CHECK(length(statement) >= 10 AND length(statement) <= 3000),
        CHECK(jsonb_typeof(attachments) = 'array' AND octet_length(attachments::text) <= 65536)
      )
    """)
    execute(
        "CREATE INDEX ix_student_counterevidence_incident ON "
        "student_counterevidence(institution_id, incident_id, submitted_at DESC)"
    )
    execute(
        "CREATE INDEX ix_student_counterevidence_student ON "
        "student_counterevidence(institution_id, student_id, submitted_at DESC)"
    )
    execute("ALTER TABLE student_counterevidence ENABLE ROW LEVEL SECURITY")
    execute("ALTER TABLE student_counterevidence FORCE ROW LEVEL SECURITY")
    execute(
        f"CREATE POLICY tenant_scope ON student_counterevidence "
        f"USING ({predicate}) WITH CHECK ({predicate})"
    )

    # 3. incident_appeals
    execute("""
      CREATE TABLE incident_appeals (
        id uuid PRIMARY KEY,
        institution_id uuid NOT NULL,
        incident_id uuid NOT NULL,
        student_id uuid NOT NULL,
        reason text NOT NULL,
        requested_relief varchar(32) NOT NULL,
        status varchar(32) NOT NULL DEFAULT 'SUBMITTED',
        supervisory_reviewer_id uuid,
        supervisory_verdict varchar(32),
        supervisory_rationale text,
        supervisory_decided_at timestamptz,
        created_at timestamptz NOT NULL,
        updated_at timestamptz NOT NULL,
        FOREIGN KEY(incident_id) REFERENCES incidents(id),
        CHECK(status IN ('SUBMITTED', 'IN_REVIEW', 'UPHELD', 'OVERTURNED', 'MODIFIED')),
        CHECK(requested_relief IN ('DISMISSAL', 'RETEST', 'PENALTY_WAIVER')),
        CHECK(supervisory_verdict IS NULL OR supervisory_verdict IN ('UPHELD', 'OVERTURNED',
          'MODIFIED')),
        CHECK(length(reason) >= 10 AND length(reason) <= 3000),
        CHECK(supervisory_rationale IS NULL OR (length(supervisory_rationale) >= 10 AND
          length(supervisory_rationale) <= 2000))
      )
    """)
    execute(
        "CREATE INDEX ix_incident_appeals_incident ON "
        "incident_appeals(institution_id, incident_id, created_at DESC)"
    )
    execute(
        "CREATE INDEX ix_incident_appeals_student ON "
        "incident_appeals(institution_id, student_id, created_at DESC)"
    )
    execute("ALTER TABLE incident_appeals ENABLE ROW LEVEL SECURITY")
    execute("ALTER TABLE incident_appeals FORCE ROW LEVEL SECURITY")
    execute(
        f"CREATE POLICY tenant_scope ON incident_appeals "
        f"USING ({predicate}) WITH CHECK ({predicate})"
    )


def downgrade() -> None:
    op.drop_table("incident_appeals")
    op.drop_table("student_counterevidence")
    op.drop_table("review_decisions")
