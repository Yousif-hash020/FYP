"""Incident domain access adapter for reports and analytics."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import select

from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.incidents.models import IncidentRow
from neuroproctor.modules.reports.ports import (
    ExamIncidentsMetricsContext,
    IncidentItemContext,
    IncidentReportsAccessPort,
    OperationalAnalyticsContext,
)


class SQLIncidentReportsAccess(IncidentReportsAccessPort):
    """Provides incident metrics, attempt observations, and operational analytics."""

    async def get_exam_metrics(
        self, tx: AuthorizationTransaction, exam_id: UUID
    ) -> tuple[ExamIncidentsMetricsContext, list[UUID]]:
        incidents = list(
            await tx.session.scalars(
                select(IncidentRow).where(
                    IncidentRow.institution_id == tx.principal.institution_id,
                    IncidentRow.exam_id == exam_id,
                )
            )
        )
        attempt_ids = {inc.attempt_id for inc in incidents}
        incident_ids = [inc.id for inc in incidents]

        ai_flags_count = len(incidents)
        verified_count = sum(
            1 for inc in incidents if inc.status in {"CONFIRMED", "CONFIRMED_ANOMALY"}
        )
        dismissed_count = sum(1 for inc in incidents if inc.status == "DISMISSED")
        pending_count = sum(1 for inc in incidents if inc.status in {"DETECTED", "UNDER_REVIEW"})

        metrics = ExamIncidentsMetricsContext(
            total_attempts=len(attempt_ids),
            active_attempts=sum(1 for inc in incidents if inc.status == "UNDER_REVIEW"),
            completed_attempts=len(attempt_ids),
            ai_flags_count=ai_flags_count,
            verified_anomalies_count=verified_count,
            dismissed_flags_count=dismissed_count,
            pending_review_count=pending_count,
        )
        return metrics, incident_ids

    async def get_attempt_incidents(
        self, tx: AuthorizationTransaction, attempt_id: UUID
    ) -> list[IncidentItemContext]:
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
        items: list[IncidentItemContext] = []
        for inc in incidents:
            evidence = inc.evidence_data or {}
            items.append(
                IncidentItemContext(
                    incident_id=inc.id,
                    category=inc.incident_type,
                    status=inc.status,
                    severity=inc.severity,
                    ai_confidence=float(evidence.get("confidence", 0.85))
                    if "confidence" in evidence
                    else None,
                    ai_uncertainty=float(evidence.get("uncertainty", 0.15))
                    if "uncertainty" in evidence
                    else None,
                    model_version=str(evidence.get("model_version", "v1.0.0")),
                    created_at=inc.created_at,
                    legal_hold=inc.legal_hold,
                    details=evidence,
                )
            )
        return items

    async def get_institution_analytics(
        self, tx: AuthorizationTransaction, start_time: datetime, end_time: datetime
    ) -> OperationalAnalyticsContext:
        incidents = list(
            await tx.session.scalars(
                select(IncidentRow).where(
                    IncidentRow.institution_id == tx.principal.institution_id,
                    IncidentRow.created_at >= start_time,
                    IncidentRow.created_at <= end_time,
                )
            )
        )
        total_flags = len(incidents)
        completed_reviews = [
            inc
            for inc in incidents
            if inc.status in {"CONFIRMED", "CONFIRMED_ANOMALY", "DISMISSED", "ESCALATE"}
        ]
        dismissed_count = sum(1 for inc in completed_reviews if inc.status == "DISMISSED")
        confirmed_count = sum(
            1 for inc in completed_reviews if inc.status in {"CONFIRMED", "CONFIRMED_ANOMALY"}
        )

        latencies: list[float] = []
        for inc in completed_reviews:
            if inc.updated_at >= inc.created_at:
                latencies.append((inc.updated_at - inc.created_at).total_seconds())

        mean_latency = (sum(latencies) / len(latencies)) if latencies else None

        return OperationalAnalyticsContext(
            total_ai_flags_generated=total_flags,
            total_human_reviews_completed=len(completed_reviews),
            dismissed_flags_count=dismissed_count,
            confirmed_anomalies_count=confirmed_count,
            mean_review_latency_seconds=mean_latency,
        )
