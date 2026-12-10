"""Incident domain access adapter for session intelligence and Q&A."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select

from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.incidents.models import IncidentRow
from neuroproctor.modules.intelligence.ports import IncidentFact, IncidentSessionAccessPort


class SQLIncidentIntelligenceAccess(IncidentSessionAccessPort):
    """Provides incident observation facts without domain model leakage."""

    async def get_incident_facts(
        self, tx: AuthorizationTransaction, attempt_id: UUID
    ) -> list[IncidentFact]:
        incidents = list(
            await tx.session.scalars(
                select(IncidentRow)
                .where(
                    IncidentRow.institution_id == tx.principal.institution_id,
                    IncidentRow.attempt_id == attempt_id,
                )
                .order_by(IncidentRow.created_at.asc())
            )
        )
        facts: list[IncidentFact] = []
        for inc in incidents:
            evidence = inc.evidence_data or {}
            conf = float(evidence.get("confidence", 0.85)) if "confidence" in evidence else None
            facts.append(
                IncidentFact(
                    incident_id=inc.id,
                    category=inc.incident_type,
                    severity=inc.severity,
                    status=inc.status,
                    confidence=conf,
                    timestamp=inc.created_at,
                    details=evidence,
                )
            )
        return facts
