"""Atomic repository for incident lifecycle, legal hold enforcement, and cryptographic chain of custody."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select, update

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.attempts.incident_access import AttemptIncidentAccess
from neuroproctor.modules.authorization.repository import AuthorizationRepository
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.incidents.contracts import (
    ActionType,
    AppendActionRequest,
    ChainVerificationResult,
    CreateIncidentRequest,
    IncidentActionView,
    IncidentQuery,
    IncidentStatus,
    IncidentView,
)
from neuroproctor.modules.incidents.models import (
    IncidentActionRow,
    IncidentRow,
    now,
)
from neuroproctor.modules.incidents.ports import EvidenceHoldPort

GENESIS_PREV_HASH = "0" * 64


def compute_event_hash(
    prev_hash: str,
    incident_id: UUID,
    action_type: str,
    actor_id: UUID,
    created_at: datetime,
    notes: str,
) -> str:
    """Calculate deterministic SHA-256 event hash chaining to previous action."""
    payload = f"{prev_hash}:{incident_id}:{action_type}:{actor_id}:{created_at.isoformat()}:{notes}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class IncidentRepository:
    """Manages proctoring incidents, state transitions, and tamper-evident audit chains."""

    def __init__(
        self,
        access: AuthorizationRepository,
        attempts: AttemptIncidentAccess,
        evidence_hold: EvidenceHoldPort | None = None,
    ) -> None:
        self.access = access
        self.attempts = attempts
        self.evidence_hold = evidence_hold

    async def create_incident(
        self,
        current: UserSession,
        attempt_id: UUID,
        request: CreateIncidentRequest,
    ) -> IncidentView:
        async with self.access.transaction(current) as tx:
            admission = await self.attempts.authorize(tx, current, attempt_id, require_staff=True)

            incident_id = uuid4()
            created_at = now()

            # 1. Create incident row
            row = IncidentRow(
                id=incident_id,
                institution_id=admission.institution_id,
                attempt_id=admission.attempt_id,
                exam_id=admission.exam_id,
                student_id=admission.student_id,
                incident_type=request.incident_type,
                severity=request.severity,
                status="DETECTED",
                legal_hold=False,
                title=request.title,
                summary=request.summary,
                start_pts=request.start_pts,
                end_pts=request.end_pts,
                evidence_data=request.evidence_data,
                assigned_reviewer_id=admission.actor_id,
                created_at=created_at,
                updated_at=created_at,
            )
            tx.session.add(row)
            await tx.session.flush()

            # 2. Create genesis chain-of-custody action
            genesis_hash = compute_event_hash(
                prev_hash=GENESIS_PREV_HASH,
                incident_id=incident_id,
                action_type="CREATE",
                actor_id=admission.actor_id,
                created_at=created_at,
                notes=f"Incident opened: {request.title}",
            )
            genesis_action = IncidentActionRow(
                id=uuid4(),
                institution_id=admission.institution_id,
                incident_id=incident_id,
                actor_id=admission.actor_id,
                action_type="CREATE",
                from_status=None,
                to_status="DETECTED",
                notes=f"Incident opened: {request.title}",
                prev_hash=GENESIS_PREV_HASH,
                event_sha256=genesis_hash,
                created_at=created_at,
            )
            tx.session.add(genesis_action)
            await tx.session.flush()

            action_view = IncidentActionView(
                id=genesis_action.id,
                institution_id=genesis_action.institution_id,
                incident_id=genesis_action.incident_id,
                actor_id=genesis_action.actor_id,
                action_type="CREATE",
                from_status=None,
                to_status="DETECTED",
                notes=genesis_action.notes,
                prev_hash=genesis_action.prev_hash,
                event_sha256=genesis_action.event_sha256,
                created_at=genesis_action.created_at,
            )

            return IncidentView(
                id=row.id,
                institution_id=row.institution_id,
                attempt_id=row.attempt_id,
                exam_id=row.exam_id,
                student_id=row.student_id,
                incident_type=row.incident_type,  # type: ignore[arg-type]
                severity=row.severity,  # type: ignore[arg-type]
                status=row.status,  # type: ignore[arg-type]
                legal_hold=row.legal_hold,
                title=row.title,
                summary=row.summary,
                start_pts=row.start_pts,
                end_pts=row.end_pts,
                evidence_data=row.evidence_data,
                assigned_reviewer_id=row.assigned_reviewer_id,
                requires_human_review=True,
                created_at=row.created_at,
                updated_at=row.updated_at,
                actions=(action_view,),
            )

    async def append_action(
        self,
        current: UserSession,
        incident_id: UUID,
        request: AppendActionRequest,
    ) -> IncidentView:
        async with self.access.transaction(current) as tx:
            row = await tx.session.get(IncidentRow, incident_id)
            if row is None or row.institution_id != tx.principal.institution_id:
                raise ApiError("RESOURCE_NOT_FOUND", "Incident not found", 404)

            # Staff role required for review actions
            admission = await self.attempts.authorize(tx, current, row.attempt_id, require_staff=True)

            # Query latest action to get head of the hash chain
            latest_action = await tx.session.scalar(
                select(IncidentActionRow)
                .where(
                    IncidentActionRow.institution_id == tx.principal.institution_id,
                    IncidentActionRow.incident_id == incident_id,
                )
                .order_by(IncidentActionRow.created_at.desc())
                .limit(1)
            )
            prev_hash = latest_action.event_sha256 if latest_action else GENESIS_PREV_HASH

            action_time = now()
            from_status = row.status
            to_status = request.to_status or row.status

            # Calculate tamper-evident event hash
            event_hash = compute_event_hash(
                prev_hash=prev_hash,
                incident_id=incident_id,
                action_type=request.action_type,
                actor_id=admission.actor_id,
                created_at=action_time,
                notes=request.notes,
            )

            action_row = IncidentActionRow(
                id=uuid4(),
                institution_id=tx.principal.institution_id,
                incident_id=incident_id,
                actor_id=admission.actor_id,
                action_type=request.action_type,
                from_status=from_status,
                to_status=to_status,
                notes=request.notes,
                prev_hash=prev_hash,
                event_sha256=event_hash,
                created_at=action_time,
            )
            tx.session.add(action_row)

            # Update incident state
            row.status = to_status
            row.updated_at = action_time
            if request.assigned_reviewer_id is not None:
                row.assigned_reviewer_id = request.assigned_reviewer_id

            # Legal Hold logic
            if request.action_type == "RELEASE_HOLD" or to_status == "DISMISSED":
                row.legal_hold = False
            elif request.action_type == "APPLY_HOLD" or to_status in ("VERIFIED_ANOMALY", "ESCALATED"):
                row.legal_hold = True

            await tx.session.flush()

            # Retrieve all actions for the view
            action_rows = (
                await tx.session.scalars(
                    select(IncidentActionRow)
                    .where(
                        IncidentActionRow.institution_id == tx.principal.institution_id,
                        IncidentActionRow.incident_id == incident_id,
                    )
                    .order_by(IncidentActionRow.created_at.asc())
                )
            ).all()

            actions = tuple(
                IncidentActionView(
                    id=a.id,
                    institution_id=a.institution_id,
                    incident_id=a.incident_id,
                    actor_id=a.actor_id,
                    action_type=a.action_type,  # type: ignore[arg-type]
                    from_status=a.from_status,  # type: ignore[arg-type]
                    to_status=a.to_status,  # type: ignore[arg-type]
                    notes=a.notes,
                    prev_hash=a.prev_hash,
                    event_sha256=a.event_sha256,
                    created_at=a.created_at,
                )
                for a in action_rows
            )

            return IncidentView(
                id=row.id,
                institution_id=row.institution_id,
                attempt_id=row.attempt_id,
                exam_id=row.exam_id,
                student_id=row.student_id,
                incident_type=row.incident_type,  # type: ignore[arg-type]
                severity=row.severity,  # type: ignore[arg-type]
                status=row.status,  # type: ignore[arg-type]
                legal_hold=row.legal_hold,
                title=row.title,
                summary=row.summary,
                start_pts=row.start_pts,
                end_pts=row.end_pts,
                evidence_data=row.evidence_data,
                assigned_reviewer_id=row.assigned_reviewer_id,
                requires_human_review=True,
                created_at=row.created_at,
                updated_at=row.updated_at,
                actions=actions,
            )

    async def get_incident(
        self,
        current: UserSession,
        incident_id: UUID,
    ) -> IncidentView | None:
        async with self.access.transaction(current) as tx:
            row = await tx.session.get(IncidentRow, incident_id)
            if row is None or row.institution_id != tx.principal.institution_id:
                return None

            await self.attempts.authorize(tx, current, row.attempt_id)

            action_rows = (
                await tx.session.scalars(
                    select(IncidentActionRow)
                    .where(
                        IncidentActionRow.institution_id == tx.principal.institution_id,
                        IncidentActionRow.incident_id == incident_id,
                    )
                    .order_by(IncidentActionRow.created_at.asc())
                )
            ).all()

            actions = tuple(
                IncidentActionView(
                    id=a.id,
                    institution_id=a.institution_id,
                    incident_id=a.incident_id,
                    actor_id=a.actor_id,
                    action_type=a.action_type,  # type: ignore[arg-type]
                    from_status=a.from_status,  # type: ignore[arg-type]
                    to_status=a.to_status,  # type: ignore[arg-type]
                    notes=a.notes,
                    prev_hash=a.prev_hash,
                    event_sha256=a.event_sha256,
                    created_at=a.created_at,
                )
                for a in action_rows
            )

            return IncidentView(
                id=row.id,
                institution_id=row.institution_id,
                attempt_id=row.attempt_id,
                exam_id=row.exam_id,
                student_id=row.student_id,
                incident_type=row.incident_type,  # type: ignore[arg-type]
                severity=row.severity,  # type: ignore[arg-type]
                status=row.status,  # type: ignore[arg-type]
                legal_hold=row.legal_hold,
                title=row.title,
                summary=row.summary,
                start_pts=row.start_pts,
                end_pts=row.end_pts,
                evidence_data=row.evidence_data,
                assigned_reviewer_id=row.assigned_reviewer_id,
                requires_human_review=True,
                created_at=row.created_at,
                updated_at=row.updated_at,
                actions=actions,
            )

    async def list_incidents(
        self,
        current: UserSession,
        attempt_id: UUID,
        query: IncidentQuery,
    ) -> list[IncidentView]:
        async with self.access.transaction(current) as tx:
            await self.attempts.authorize(tx, current, attempt_id)

            stmt = select(IncidentRow).where(
                IncidentRow.institution_id == tx.principal.institution_id,
                IncidentRow.attempt_id == attempt_id,
            )
            if query.status is not None:
                stmt = stmt.where(IncidentRow.status == query.status)
            if query.severity is not None:
                stmt = stmt.where(IncidentRow.severity == query.severity)
            if query.incident_type is not None:
                stmt = stmt.where(IncidentRow.incident_type == query.incident_type)
            if query.legal_hold is not None:
                stmt = stmt.where(IncidentRow.legal_hold == query.legal_hold)

            stmt = stmt.order_by(IncidentRow.created_at.desc())
            rows = (await tx.session.scalars(stmt)).all()

            return [
                IncidentView(
                    id=r.id,
                    institution_id=r.institution_id,
                    attempt_id=r.attempt_id,
                    exam_id=r.exam_id,
                    student_id=r.student_id,
                    incident_type=r.incident_type,  # type: ignore[arg-type]
                    severity=r.severity,  # type: ignore[arg-type]
                    status=r.status,  # type: ignore[arg-type]
                    legal_hold=r.legal_hold,
                    title=r.title,
                    summary=r.summary,
                    start_pts=r.start_pts,
                    end_pts=r.end_pts,
                    evidence_data=r.evidence_data,
                    assigned_reviewer_id=r.assigned_reviewer_id,
                    requires_human_review=True,
                    created_at=r.created_at,
                    updated_at=r.updated_at,
                    actions=(),
                )
                for r in rows
            ]

    async def verify_chain(
        self,
        current: UserSession,
        incident_id: UUID,
    ) -> ChainVerificationResult:
        """Cryptographically verify the integrity of the incident chain-of-custody hash chain."""
        async with self.access.transaction(current) as tx:
            row = await tx.session.get(IncidentRow, incident_id)
            if row is None or row.institution_id != tx.principal.institution_id:
                raise ApiError("RESOURCE_NOT_FOUND", "Incident not found", 404)

            await self.attempts.authorize(tx, current, row.attempt_id)

            action_rows = (
                await tx.session.scalars(
                    select(IncidentActionRow)
                    .where(
                        IncidentActionRow.institution_id == tx.principal.institution_id,
                        IncidentActionRow.incident_id == incident_id,
                    )
                    .order_by(IncidentActionRow.created_at.asc())
                )
            ).all()

            if not action_rows:
                return ChainVerificationResult(
                    incident_id=incident_id,
                    total_actions=0,
                    is_valid=False,
                    genesis_hash="",
                    head_hash="",
                    details="No actions found in chain of custody",
                )

            expected_prev = GENESIS_PREV_HASH
            for idx, action in enumerate(action_rows):
                if action.prev_hash != expected_prev:
                    return ChainVerificationResult(
                        incident_id=incident_id,
                        total_actions=len(action_rows),
                        is_valid=False,
                        genesis_hash=action_rows[0].event_sha256,
                        head_hash=action_rows[-1].event_sha256,
                        broken_at_action_id=action.id,
                        details=f"Hash chain broken at action index {idx}: expected prev_hash {expected_prev}, got {action.prev_hash}",
                    )

                recomputed = compute_event_hash(
                    prev_hash=action.prev_hash,
                    incident_id=incident_id,
                    action_type=action.action_type,
                    actor_id=action.actor_id,
                    created_at=action.created_at,
                    notes=action.notes,
                )
                if recomputed != action.event_sha256:
                    return ChainVerificationResult(
                        incident_id=incident_id,
                        total_actions=len(action_rows),
                        is_valid=False,
                        genesis_hash=action_rows[0].event_sha256,
                        head_hash=action_rows[-1].event_sha256,
                        broken_at_action_id=action.id,
                        details=f"Event content hash altered at action index {idx}: expected {recomputed}, recorded {action.event_sha256}",
                    )
                expected_prev = action.event_sha256

            return ChainVerificationResult(
                incident_id=incident_id,
                total_actions=len(action_rows),
                is_valid=True,
                genesis_hash=action_rows[0].event_sha256,
                head_hash=action_rows[-1].event_sha256,
                details=f"Cryptographic chain of custody verified successfully ({len(action_rows)} actions)",
            )
