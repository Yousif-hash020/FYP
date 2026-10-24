"""Adapter implementing IncidentAppealsAccessPort within the incidents domain."""

from __future__ import annotations

from uuid import UUID, uuid4

from sqlalchemy import select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.appeals.ports import IncidentAppealsAccessPort, IncidentReviewContext
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.incidents.models import IncidentActionRow, IncidentRow, now
from neuroproctor.modules.incidents.repository import GENESIS_PREV_HASH, compute_event_hash


class SQLIncidentAppealsAccess(IncidentAppealsAccessPort):
    """Authoritative incident operations for appeals and human review."""

    async def get_incident_context(
        self,
        access: AuthorizationTransaction,
        incident_id: UUID,
    ) -> IncidentReviewContext | None:
        row = await access.session.get(IncidentRow, incident_id)
        if row is None or row.institution_id != access.principal.institution_id:
            return None
        return IncidentReviewContext(
            institution_id=row.institution_id,
            incident_id=row.id,
            attempt_id=row.attempt_id,
            exam_id=row.exam_id,
            student_id=row.student_id,
            incident_type=row.incident_type,
            severity=row.severity,
            status=row.status,
            legal_hold=row.legal_hold,
            assigned_reviewer_id=row.assigned_reviewer_id,
        )

    async def claim_incident(
        self,
        access: AuthorizationTransaction,
        incident_id: UUID,
        reviewer_id: UUID,
        notes: str | None = None,
    ) -> IncidentReviewContext:
        row = await access.session.get(IncidentRow, incident_id)
        if row is None or row.institution_id != access.principal.institution_id:
            raise ApiError("RESOURCE_NOT_FOUND", "Incident not found", 404)

        from_status = row.status
        row.assigned_reviewer_id = reviewer_id
        if row.status == "DETECTED":
            row.status = "UNDER_REVIEW"
        action_time = now()
        row.updated_at = action_time

        latest_action = await access.session.scalar(
            select(IncidentActionRow)
            .where(
                IncidentActionRow.institution_id == access.principal.institution_id,
                IncidentActionRow.incident_id == incident_id,
            )
            .order_by(IncidentActionRow.created_at.desc())
            .limit(1)
        )
        prev_hash = latest_action.event_sha256 if latest_action else GENESIS_PREV_HASH
        action_notes = notes or f"Claimed by reviewer {reviewer_id}"
        event_hash = compute_event_hash(
            prev_hash=prev_hash,
            incident_id=incident_id,
            action_type="ASSIGN",
            actor_id=reviewer_id,
            created_at=action_time,
            notes=action_notes,
        )
        action_row = IncidentActionRow(
            id=uuid4(),
            institution_id=access.principal.institution_id,
            incident_id=incident_id,
            actor_id=reviewer_id,
            action_type="ASSIGN",
            from_status=from_status,
            to_status=row.status,
            notes=action_notes,
            prev_hash=prev_hash,
            event_sha256=event_hash,
            created_at=action_time,
        )
        access.session.add(action_row)
        await access.session.flush()

        return IncidentReviewContext(
            institution_id=row.institution_id,
            incident_id=row.id,
            attempt_id=row.attempt_id,
            exam_id=row.exam_id,
            student_id=row.student_id,
            incident_type=row.incident_type,
            severity=row.severity,
            status=row.status,
            legal_hold=row.legal_hold,
            assigned_reviewer_id=row.assigned_reviewer_id,
        )

    async def update_incident_status(
        self,
        access: AuthorizationTransaction,
        incident_id: UUID,
        new_status: str,
        actor_id: UUID,
        action_type: str,
        notes: str,
        legal_hold: bool | None = None,
    ) -> IncidentReviewContext:
        row = await access.session.get(IncidentRow, incident_id)
        if row is None or row.institution_id != access.principal.institution_id:
            raise ApiError("RESOURCE_NOT_FOUND", "Incident not found", 404)

        from_status = row.status
        row.status = new_status
        if legal_hold is not None:
            row.legal_hold = legal_hold
        action_time = now()
        row.updated_at = action_time

        latest_action = await access.session.scalar(
            select(IncidentActionRow)
            .where(
                IncidentActionRow.institution_id == access.principal.institution_id,
                IncidentActionRow.incident_id == incident_id,
            )
            .order_by(IncidentActionRow.created_at.desc())
            .limit(1)
        )
        prev_hash = latest_action.event_sha256 if latest_action else GENESIS_PREV_HASH
        event_hash = compute_event_hash(
            prev_hash=prev_hash,
            incident_id=incident_id,
            action_type=action_type,
            actor_id=actor_id,
            created_at=action_time,
            notes=notes,
        )
        action_row = IncidentActionRow(
            id=uuid4(),
            institution_id=access.principal.institution_id,
            incident_id=incident_id,
            actor_id=actor_id,
            action_type=action_type,
            from_status=from_status,
            to_status=new_status,
            notes=notes,
            prev_hash=prev_hash,
            event_sha256=event_hash,
            created_at=action_time,
        )
        access.session.add(action_row)
        await access.session.flush()

        return IncidentReviewContext(
            institution_id=row.institution_id,
            incident_id=row.id,
            attempt_id=row.attempt_id,
            exam_id=row.exam_id,
            student_id=row.student_id,
            incident_type=row.incident_type,
            severity=row.severity,
            status=row.status,
            legal_hold=row.legal_hold,
            assigned_reviewer_id=row.assigned_reviewer_id,
        )
