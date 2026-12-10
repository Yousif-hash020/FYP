"""Appeals domain access adapter for session intelligence and Q&A."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select

from neuroproctor.modules.appeals.models import (
    IncidentAppealRow,
    ReviewDecisionRow,
    StudentCounterevidenceRow,
)
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.intelligence.ports import (
    AppealFact,
    AppealsSessionAccessPort,
    CounterevidenceFact,
    DecisionFact,
)


class SQLAppealsIntelligenceAccess(AppealsSessionAccessPort):
    """Provides human adjudications, counterevidence, and appeals facts without model leakage."""

    async def get_decision_facts(
        self, tx: AuthorizationTransaction, incident_ids: list[UUID]
    ) -> list[DecisionFact]:
        if not incident_ids:
            return []
        decisions = list(
            await tx.session.scalars(
                select(ReviewDecisionRow).where(
                    ReviewDecisionRow.institution_id == tx.principal.institution_id,
                    ReviewDecisionRow.incident_id.in_(incident_ids),
                )
            )
        )
        return [
            DecisionFact(
                incident_id=d.incident_id,
                reviewer_id=d.reviewer_id,
                decision=d.decision,
                rationale=d.rationale,
                decided_at=d.created_at,
                legal_hold=(d.decision in {"CONFIRM_ANOMALY", "ESCALATE"}),
            )
            for d in decisions
        ]

    async def get_counterevidence_facts(
        self, tx: AuthorizationTransaction, incident_ids: list[UUID]
    ) -> list[CounterevidenceFact]:
        if not incident_ids:
            return []
        evidences = list(
            await tx.session.scalars(
                select(StudentCounterevidenceRow).where(
                    StudentCounterevidenceRow.institution_id == tx.principal.institution_id,
                    StudentCounterevidenceRow.incident_id.in_(incident_ids),
                )
            )
        )
        return [
            CounterevidenceFact(
                incident_id=c.incident_id,
                statement=c.statement,
                submitted_at=c.submitted_at,
                has_attachment=bool(c.attachments),
            )
            for c in evidences
        ]

    async def get_appeal_facts(
        self, tx: AuthorizationTransaction, incident_ids: list[UUID]
    ) -> list[AppealFact]:
        if not incident_ids:
            return []
        appeals = list(
            await tx.session.scalars(
                select(IncidentAppealRow).where(
                    IncidentAppealRow.institution_id == tx.principal.institution_id,
                    IncidentAppealRow.incident_id.in_(incident_ids),
                )
            )
        )
        return [
            AppealFact(
                incident_id=a.incident_id,
                appeal_id=a.id,
                status=a.status,
                grounds=a.reason,
                supervisory_rationale=a.supervisory_rationale,
                decided_at=a.supervisory_decided_at,
            )
            for a in appeals
        ]
