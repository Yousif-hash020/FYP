"""Appeals domain access adapter for reports and operational analytics."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import select

from neuroproctor.modules.appeals.models import (
    IncidentAppealRow,
    ReviewDecisionRow,
    StudentCounterevidenceRow,
)
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.reports.ports import AppealsReportsAccessPort, IncidentAdjudicationContext


class SQLAppealsReportsAccess(AppealsReportsAccessPort):
    """Provides human review outcomes, counterevidence statements, and appeal adjudications."""

    async def get_incident_adjudications(
        self, tx: AuthorizationTransaction, incident_ids: list[UUID]
    ) -> dict[UUID, IncidentAdjudicationContext]:
        if not incident_ids:
            return {}

        decisions = list(
            await tx.session.scalars(
                select(ReviewDecisionRow).where(
                    ReviewDecisionRow.institution_id == tx.principal.institution_id,
                    ReviewDecisionRow.incident_id.in_(incident_ids),
                )
            )
        )
        counterevidences = list(
            await tx.session.scalars(
                select(StudentCounterevidenceRow).where(
                    StudentCounterevidenceRow.institution_id == tx.principal.institution_id,
                    StudentCounterevidenceRow.incident_id.in_(incident_ids),
                )
            )
        )
        appeals = list(
            await tx.session.scalars(
                select(IncidentAppealRow).where(
                    IncidentAppealRow.institution_id == tx.principal.institution_id,
                    IncidentAppealRow.incident_id.in_(incident_ids),
                )
            )
        )

        dec_by_inc = {d.incident_id: d for d in decisions}
        ce_by_inc = {c.incident_id: c for c in counterevidences}
        app_by_inc = {a.incident_id: a for a in appeals}

        results: dict[UUID, IncidentAdjudicationContext] = {}
        for inc_id in incident_ids:
            d = dec_by_inc.get(inc_id)
            c = ce_by_inc.get(inc_id)
            a = app_by_inc.get(inc_id)

            has_att = False
            f_name: str | None = None
            f_size: int | None = None
            if c and c.attachments:
                has_att = True
                first_att = (
                    c.attachments[0] if isinstance(c.attachments, list) and c.attachments else {}
                )
                f_name = first_att.get("filename")
                f_size = first_att.get("size_bytes")

            results[inc_id] = IncidentAdjudicationContext(
                decision=d.decision if d else None,
                reviewer_id=d.reviewer_id if d else None,
                decision_rationale=d.rationale if d else None,
                decided_at=d.created_at if d else None,
                legal_hold=(d.decision in {"CONFIRM_ANOMALY", "ESCALATE"}) if d else False,
                counterevidence_statement=c.statement if c else None,
                counterevidence_submitted_at=c.submitted_at if c else None,
                counterevidence_has_attachment=has_att,
                counterevidence_file_name=f_name,
                counterevidence_file_size=f_size,
                appeal_id=a.id if a else None,
                appeal_grounds=a.reason if a else None,
                appeal_status=a.status if a else None,
                appeal_rationale=a.supervisory_rationale if a else None,
                appeal_decided_at=a.supervisory_decided_at if a else None,
            )
        return results

    async def get_exam_appeals_metrics(
        self, tx: AuthorizationTransaction, incident_ids: list[UUID]
    ) -> tuple[int, int, int]:
        if not incident_ids:
            return 0, 0, 0

        appeals = list(
            await tx.session.scalars(
                select(IncidentAppealRow).where(
                    IncidentAppealRow.institution_id == tx.principal.institution_id,
                    IncidentAppealRow.incident_id.in_(incident_ids),
                )
            )
        )
        total = len(appeals)
        upheld = sum(1 for a in appeals if a.status == "UPHELD")
        overturned = sum(1 for a in appeals if a.status == "OVERTURNED")
        return total, upheld, overturned

    async def get_appeals_analytics(
        self, tx: AuthorizationTransaction, start_time: datetime, end_time: datetime
    ) -> tuple[int, int]:
        appeals = list(
            await tx.session.scalars(
                select(IncidentAppealRow).where(
                    IncidentAppealRow.institution_id == tx.principal.institution_id,
                    IncidentAppealRow.created_at >= start_time,
                    IncidentAppealRow.created_at <= end_time,
                )
            )
        )
        total = len(appeals)
        overturned = sum(1 for a in appeals if a.status == "OVERTURNED")
        return total, overturned
