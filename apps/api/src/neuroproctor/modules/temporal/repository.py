"""Atomic repository for temporal monitoring policies and explainable review signals."""

from __future__ import annotations

from uuid import UUID, uuid4

from sqlalchemy import func, select

from neuroproctor.modules.attempts.temporal_access import AttemptTemporalAccess
from neuroproctor.modules.authorization.repository import AuthorizationRepository
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.observations.contracts import ObservationQuery
from neuroproctor.modules.observations.repository import ObservationRepository
from neuroproctor.modules.temporal.contracts import (
    TemporalEvaluationRequest,
    TemporalEvaluationResult,
    TemporalMonitoringPolicy,
    TemporalRuleConfig,
    TemporalSignal,
    TemporalSignalQuery,
    TemporalSummaryView,
)
from neuroproctor.modules.temporal.engine import TemporalRuleEngine
from neuroproctor.modules.temporal.models import (
    TemporalPolicyRow,
    TemporalSignalRow,
    now,
)


class TemporalRepository:
    """Manages versioned temporal rules and atomic evaluation of frame observation sequences."""

    def __init__(
        self,
        access: AuthorizationRepository,
        attempts: AttemptTemporalAccess,
        observations: ObservationRepository,
    ) -> None:
        self.access = access
        self.attempts = attempts
        self.observations = observations

    async def get_policy(
        self,
        current: UserSession,
        exam_id: UUID,
    ) -> TemporalMonitoringPolicy:
        async with self.access.transaction(current) as tx:
            await self.attempts.authorize_exam(tx, current, exam_id)
            row = await tx.session.scalar(
                select(TemporalPolicyRow)
                .where(
                    TemporalPolicyRow.institution_id == tx.principal.institution_id,
                    TemporalPolicyRow.exam_id == exam_id,
                )
                .order_by(TemporalPolicyRow.version.desc())
                .limit(1)
            )
            if row is None:
                return TemporalMonitoringPolicy(exam_id=exam_id, version=1)

            data = dict(row.policy_data)
            rules_raw = data.get("rules", [])
            rules = tuple(TemporalRuleConfig(**r) for r in rules_raw)
            return TemporalMonitoringPolicy(
                exam_id=row.exam_id,
                version=row.version,
                gap_tolerance_seconds=float(data.get("gap_tolerance_seconds", 2.0)),
                rules=rules,
            )

    async def put_policy(
        self,
        current: UserSession,
        exam_id: UUID,
        policy: TemporalMonitoringPolicy,
    ) -> TemporalMonitoringPolicy:
        async with self.access.transaction(current) as tx:
            await self.attempts.authorize_exam(tx, current, exam_id, require_staff=True)
            last_version = (
                await tx.session.scalar(
                    select(func.max(TemporalPolicyRow.version)).where(
                        TemporalPolicyRow.institution_id == tx.principal.institution_id,
                        TemporalPolicyRow.exam_id == exam_id,
                    )
                )
                or 0
            )
            new_version = last_version + 1
            row = TemporalPolicyRow(
                id=uuid4(),
                institution_id=tx.principal.institution_id,
                exam_id=exam_id,
                version=new_version,
                policy_data={
                    "gap_tolerance_seconds": policy.gap_tolerance_seconds,
                    "rules": [r.model_dump() for r in policy.rules],
                },
                created_at=now(),
                updated_at=now(),
            )
            tx.session.add(row)
            await tx.session.flush()

            return TemporalMonitoringPolicy(
                exam_id=exam_id,
                version=new_version,
                gap_tolerance_seconds=policy.gap_tolerance_seconds,
                rules=policy.rules,
            )

    async def evaluate_attempt(
        self,
        current: UserSession,
        attempt_id: UUID,
        request: TemporalEvaluationRequest,
    ) -> TemporalEvaluationResult:
        # Fetch frames via observation domain contract
        frames_tuple = await self.observations.list_frames(
            current,
            attempt_id,
            ObservationQuery(
                start_pts=request.start_pts,
                end_pts=request.end_pts,
                source="camera",
                worker_only=True,
            ),
        )
        frames = list(frames_tuple)

        async with self.access.transaction(current) as tx:
            admission = await self.attempts.authorize(tx, current, attempt_id)
            row = await tx.session.scalar(
                select(TemporalPolicyRow)
                .where(
                    TemporalPolicyRow.institution_id == tx.principal.institution_id,
                    TemporalPolicyRow.exam_id == admission.exam_id,
                )
                .order_by(TemporalPolicyRow.version.desc())
                .limit(1)
            )
            if row is None:
                policy = TemporalMonitoringPolicy(exam_id=admission.exam_id, version=1)
            else:
                data = dict(row.policy_data)
                rules_raw = data.get("rules", [])
                rules = tuple(TemporalRuleConfig(**r) for r in rules_raw)
                policy = TemporalMonitoringPolicy(
                    exam_id=row.exam_id,
                    version=row.version,
                    gap_tolerance_seconds=float(data.get("gap_tolerance_seconds", 2.0)),
                    rules=rules,
                )

            # Run deterministic temporal sliding window engine
            engine = TemporalRuleEngine(policy)
            signals = engine.evaluate(
                institution_id=admission.institution_id,
                attempt_id=admission.attempt_id,
                exam_id=admission.exam_id,
                frames=frames,
            )

            # Persist newly evaluated signals
            for s in signals:
                signal_row = TemporalSignalRow(
                    id=s.id,
                    institution_id=admission.institution_id,
                    attempt_id=admission.attempt_id,
                    exam_id=admission.exam_id,
                    rule_type=s.rule_type,
                    severity=s.severity,
                    status=s.status,
                    start_pts=s.start_pts,
                    end_pts=s.end_pts,
                    duration_seconds=s.duration_seconds,
                    confidence=s.confidence,
                    frame_count=s.frame_count,
                    explanation=s.explanation,
                    details=s.details,
                    created_at=now(),
                )
                tx.session.add(signal_row)

            await tx.session.flush()

            return TemporalEvaluationResult(
                attempt_id=attempt_id,
                frames_evaluated=len(frames),
                signals_generated=len(signals),
                signals=tuple(signals),
            )

    async def get_signals(
        self,
        current: UserSession,
        attempt_id: UUID,
        query: TemporalSignalQuery,
    ) -> list[TemporalSignal]:
        async with self.access.transaction(current) as tx:
            await self.attempts.authorize(tx, current, attempt_id)
            stmt = select(TemporalSignalRow).where(
                TemporalSignalRow.institution_id == tx.principal.institution_id,
                TemporalSignalRow.attempt_id == attempt_id,
            )
            if query.rule_type is not None:
                stmt = stmt.where(TemporalSignalRow.rule_type == query.rule_type)
            if query.severity is not None:
                stmt = stmt.where(TemporalSignalRow.severity == query.severity)
            if query.status is not None:
                stmt = stmt.where(TemporalSignalRow.status == query.status)
            if query.start_pts is not None:
                stmt = stmt.where(TemporalSignalRow.start_pts >= query.start_pts)
            if query.end_pts is not None:
                stmt = stmt.where(TemporalSignalRow.end_pts <= query.end_pts)

            stmt = stmt.order_by(TemporalSignalRow.start_pts.asc())
            rows = (await tx.session.scalars(stmt)).all()

            return [
                TemporalSignal(
                    id=r.id,
                    institution_id=r.institution_id,
                    attempt_id=r.attempt_id,
                    exam_id=r.exam_id,
                    rule_type=r.rule_type,
                    severity=r.severity,
                    status=r.status,
                    start_pts=r.start_pts,
                    end_pts=r.end_pts,
                    duration_seconds=r.duration_seconds,
                    frame_count=r.frame_count,
                    confidence=r.confidence,
                    explanation=r.explanation,
                    details=dict(r.details),
                    requires_human_review=True,
                    created_at=r.created_at,
                )
                for r in rows
            ]

    async def get_summary(
        self,
        current: UserSession,
        attempt_id: UUID,
    ) -> TemporalSummaryView:
        async with self.access.transaction(current) as tx:
            await self.attempts.authorize(tx, current, attempt_id)

            total_signals = (
                await tx.session.scalar(
                    select(func.count(TemporalSignalRow.id)).where(
                        TemporalSignalRow.institution_id == tx.principal.institution_id,
                        TemporalSignalRow.attempt_id == attempt_id,
                    )
                )
                or 0
            )

            # Count by rule type
            type_rows = (
                await tx.session.execute(
                    select(TemporalSignalRow.rule_type, func.count(TemporalSignalRow.id))
                    .where(
                        TemporalSignalRow.institution_id == tx.principal.institution_id,
                        TemporalSignalRow.attempt_id == attempt_id,
                    )
                    .group_by(TemporalSignalRow.rule_type)
                )
            ).all()
            by_rule_type = {str(r[0]): int(r[1]) for r in type_rows}

            # Count by severity
            sev_rows = (
                await tx.session.execute(
                    select(TemporalSignalRow.severity, func.count(TemporalSignalRow.id))
                    .where(
                        TemporalSignalRow.institution_id == tx.principal.institution_id,
                        TemporalSignalRow.attempt_id == attempt_id,
                    )
                    .group_by(TemporalSignalRow.severity)
                )
            ).all()
            by_severity = {str(r[0]): int(r[1]) for r in sev_rows}

            stream_interruptions = by_rule_type.get("STREAM_INTERRUPTION", 0)

            max_gap = (
                await tx.session.scalar(
                    select(func.max(TemporalSignalRow.duration_seconds)).where(
                        TemporalSignalRow.institution_id == tx.principal.institution_id,
                        TemporalSignalRow.attempt_id == attempt_id,
                        TemporalSignalRow.rule_type == "STREAM_INTERRUPTION",
                    )
                )
                or 0.0
            )

            return TemporalSummaryView(
                attempt_id=attempt_id,
                total_signals=total_signals,
                by_rule_type=by_rule_type,
                by_severity=by_severity,
                stream_interruptions=stream_interruptions,
                max_gap_seconds=round(float(max_gap), 4),
            )
