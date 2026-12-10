(
    """Atomic repository for human review decisions, """
    """counterevidence, and independent supervisory appeals."""
)

from __future__ import annotations

from typing import cast
from uuid import UUID, uuid4

from sqlalchemy import select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.appeals.contracts import (
    AdjudicateAppealRequest,
    AppealRelief,
    AppealStatus,
    BenignCategory,
    ClaimIncidentRequest,
    CreateDecisionRequest,
    IncidentAppealView,
    ReviewDecisionType,
    ReviewDecisionView,
    StudentCounterevidenceView,
    SubmitAppealRequest,
    SubmitCounterevidenceRequest,
    SupervisoryVerdict,
)
from neuroproctor.modules.appeals.models import (
    IncidentAppealRow,
    ReviewDecisionRow,
    StudentCounterevidenceRow,
    now,
)
from neuroproctor.modules.appeals.ports import (
    IncidentAppealsAccessPort,
    ReviewStaffAdmissionPort,
    StudentAppealAdmissionPort,
)
from neuroproctor.modules.authorization.repository import AuthorizationRepository
from neuroproctor.modules.identity.models import UserSession


def decision_row_to_view(row: ReviewDecisionRow) -> ReviewDecisionView:
    return ReviewDecisionView(
        id=row.id,
        institution_id=row.institution_id,
        incident_id=row.incident_id,
        reviewer_id=row.reviewer_id,
        decision=cast(ReviewDecisionType, row.decision),
        rationale=row.rationale,
        benign_category=cast(BenignCategory, row.benign_category) if row.benign_category else None,
        policy_version=row.policy_version,
        findings=row.findings,
        created_at=row.created_at,
    )


def counterevidence_row_to_view(row: StudentCounterevidenceRow) -> StudentCounterevidenceView:
    return StudentCounterevidenceView(
        id=row.id,
        institution_id=row.institution_id,
        incident_id=row.incident_id,
        student_id=row.student_id,
        statement=row.statement,
        attachments=row.attachments,
        submitted_at=row.submitted_at,
    )


def appeal_row_to_view(row: IncidentAppealRow) -> IncidentAppealView:
    return IncidentAppealView(
        id=row.id,
        institution_id=row.institution_id,
        incident_id=row.incident_id,
        student_id=row.student_id,
        reason=row.reason,
        requested_relief=cast(AppealRelief, row.requested_relief),
        status=cast(AppealStatus, row.status),
        supervisory_reviewer_id=row.supervisory_reviewer_id,
        supervisory_verdict=cast(SupervisoryVerdict, row.supervisory_verdict)
        if row.supervisory_verdict
        else None,
        supervisory_rationale=row.supervisory_rationale,
        supervisory_decided_at=row.supervisory_decided_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class AppealsRepository:
    """Manages reviewer queues, adjudications, counterevidence, and independent appeals."""

    def __init__(
        self,
        access: AuthorizationRepository,
        incidents: IncidentAppealsAccessPort,
        staff: ReviewStaffAdmissionPort,
        students: StudentAppealAdmissionPort,
    ) -> None:
        self.access = access
        self.incidents = incidents
        self.staff = staff
        self.students = students

    async def claim_incident(
        self,
        current: UserSession,
        incident_id: UUID,
        request: ClaimIncidentRequest,
    ) -> ReviewDecisionView | None:
        (
            """Claim an unassigned incident in the queue """
            """with race protection and conflict prevention."""
        )
        async with self.access.transaction(current) as tx:
            inc = await self.incidents.get_incident_context(tx, incident_id)
            if inc is None or inc.institution_id != tx.principal.institution_id:
                raise ApiError("RESOURCE_NOT_FOUND", "Incident not found", 404)

            staff_admission = await self.staff.authorize_staff(tx, current, inc.exam_id)
            if not staff_admission.is_reviewer and not staff_admission.is_admin:
                raise ApiError(
                    "AUTHORIZATION_DENIED", "Only reviewers or admins may claim incidents", 403
                )

            # Conflict of interest: Reviewer cannot be the candidate under review
            if inc.student_id == tx.principal.id:
                raise ApiError(
                    "CONFLICT_OF_INTEREST", "Cannot claim review for your own exam attempt", 403
                )

            # Two-reviewer race condition check
            if inc.assigned_reviewer_id is not None and inc.assigned_reviewer_id != tx.principal.id:
                raise ApiError(
                    "INCIDENT_ALREADY_CLAIMED",
                    f"Incident is already claimed by reviewer {inc.assigned_reviewer_id}",
                    409,
                )

            await self.incidents.claim_incident(
                tx, incident_id, tx.principal.id, request.reviewer_notes
            )
            return None

    async def submit_decision(
        self,
        current: UserSession,
        incident_id: UUID,
        request: CreateDecisionRequest,
    ) -> ReviewDecisionView:
        """Submit a formal human review adjudication with mandatory rationale and audit trail."""
        async with self.access.transaction(current) as tx:
            inc = await self.incidents.get_incident_context(tx, incident_id)
            if inc is None or inc.institution_id != tx.principal.institution_id:
                raise ApiError("RESOURCE_NOT_FOUND", "Incident not found", 404)

            staff_admission = await self.staff.authorize_staff(tx, current, inc.exam_id)
            if not staff_admission.is_reviewer and not staff_admission.is_admin:
                raise ApiError(
                    "AUTHORIZATION_DENIED", "Only reviewers or admins may adjudicate incidents", 403
                )

            # Reviewer assignment check: Only assigned reviewer or admin may submit verdict
            if (
                inc.assigned_reviewer_id is not None
                and inc.assigned_reviewer_id != tx.principal.id
                and not staff_admission.is_admin
            ):
                raise ApiError(
                    "AUTHORIZATION_DENIED",
                    "Only the assigned reviewer or administrator may issue review decisions",
                    403,
                )

            # Map decision to incident status and legal hold enforcement
            if request.decision == "DISMISS":
                new_status = "DISMISSED"
                action_type = "STATUS_CHANGE"
                legal_hold = False
            elif request.decision == "FOLLOW_UP_REQUIRED":
                new_status = "UNDER_REVIEW"
                action_type = "ADD_NOTE"
                legal_hold = None
            elif request.decision == "CONFIRM_ANOMALY":
                new_status = "VERIFIED_ANOMALY"
                action_type = "STATUS_CHANGE"
                legal_hold = True
            elif request.decision == "ESCALATE":
                new_status = "ESCALATED"
                action_type = "ESCALATE"
                legal_hold = True
            else:
                raise ApiError(
                    "INVALID_ARGUMENT", f"Unsupported decision type: {request.decision}", 400
                )

            # Insert immutable decision row
            decision_id = uuid4()
            decision_row = ReviewDecisionRow(
                id=decision_id,
                institution_id=inc.institution_id,
                incident_id=incident_id,
                reviewer_id=tx.principal.id,
                decision=request.decision,
                rationale=request.rationale,
                benign_category=request.benign_category,
                policy_version=request.policy_version,
                findings=request.findings,
                created_at=now(),
            )
            tx.session.add(decision_row)
            await tx.session.flush()

            # Mutate authoritative incident status with cryptographic action chaining
            await self.incidents.update_incident_status(
                tx,
                incident_id,
                new_status=new_status,
                actor_id=tx.principal.id,
                action_type=action_type,
                notes=f"Decision {request.decision}: {request.rationale}",
                legal_hold=legal_hold,
            )

            return decision_row_to_view(decision_row)

    async def list_decisions(
        self,
        current: UserSession,
        incident_id: UUID,
    ) -> list[ReviewDecisionView]:
        """List historical human review decisions for an incident."""
        async with self.access.transaction(current) as tx:
            inc = await self.incidents.get_incident_context(tx, incident_id)
            if inc is None or inc.institution_id != tx.principal.institution_id:
                raise ApiError("RESOURCE_NOT_FOUND", "Incident not found", 404)

            stmt = (
                select(ReviewDecisionRow)
                .where(
                    ReviewDecisionRow.institution_id == tx.principal.institution_id,
                    ReviewDecisionRow.incident_id == incident_id,
                )
                .order_by(ReviewDecisionRow.created_at.desc())
            )
            rows = (await tx.session.scalars(stmt)).all()
            return [decision_row_to_view(r) for r in rows]

    async def submit_counterevidence(
        self,
        current: UserSession,
        incident_id: UUID,
        request: SubmitCounterevidenceRequest,
    ) -> StudentCounterevidenceView:
        """Submit student explanation and supporting counterevidence for an incident."""
        async with self.access.transaction(current) as tx:
            inc = await self.incidents.get_incident_context(tx, incident_id)
            if inc is None or inc.institution_id != tx.principal.institution_id:
                raise ApiError("RESOURCE_NOT_FOUND", "Incident not found", 404)

            student_admission = await self.students.authorize_student(tx, current, inc.attempt_id)
            if not student_admission.is_student and not student_admission.is_admin:
                raise ApiError(
                    "AUTHORIZATION_DENIED",
                    "Only the candidate or administrator may submit counterevidence",
                    403,
                )

            row = StudentCounterevidenceRow(
                id=uuid4(),
                institution_id=inc.institution_id,
                incident_id=incident_id,
                student_id=tx.principal.id,
                statement=request.statement,
                attachments=request.attachments,
                submitted_at=now(),
            )
            tx.session.add(row)
            await tx.session.flush()

            # Record action note in incident chain of custody
            await self.incidents.update_incident_status(
                tx,
                incident_id,
                new_status=inc.status,
                actor_id=tx.principal.id,
                action_type="ADD_NOTE",
                notes=f"Student counterevidence submitted: {request.statement[:120]}...",
            )

            return counterevidence_row_to_view(row)

    async def list_counterevidence(
        self,
        current: UserSession,
        incident_id: UUID,
    ) -> list[StudentCounterevidenceView]:
        """List submitted counterevidence statements for an incident."""
        async with self.access.transaction(current) as tx:
            inc = await self.incidents.get_incident_context(tx, incident_id)
            if inc is None or inc.institution_id != tx.principal.institution_id:
                raise ApiError("RESOURCE_NOT_FOUND", "Incident not found", 404)

            stmt = (
                select(StudentCounterevidenceRow)
                .where(
                    StudentCounterevidenceRow.institution_id == tx.principal.institution_id,
                    StudentCounterevidenceRow.incident_id == incident_id,
                )
                .order_by(StudentCounterevidenceRow.submitted_at.desc())
            )
            rows = (await tx.session.scalars(stmt)).all()
            return [counterevidence_row_to_view(r) for r in rows]

    async def submit_appeal(
        self,
        current: UserSession,
        incident_id: UUID,
        request: SubmitAppealRequest,
    ) -> IncidentAppealView:
        """File a formal appeal against a confirmed infraction or escalation."""
        async with self.access.transaction(current) as tx:
            inc = await self.incidents.get_incident_context(tx, incident_id)
            if inc is None or inc.institution_id != tx.principal.institution_id:
                raise ApiError("RESOURCE_NOT_FOUND", "Incident not found", 404)

            student_admission = await self.students.authorize_student(tx, current, inc.attempt_id)
            if not student_admission.is_student and not student_admission.is_admin:
                raise ApiError("AUTHORIZATION_DENIED", "Only the candidate may file an appeal", 403)

            # Appeals are only permissible against adverse findings
            if inc.status not in ("VERIFIED_ANOMALY", "ESCALATED"):
                raise ApiError(
                    "INVALID_APPEAL_STATE",
                    "Appeals can only be filed against confirmed anomalies or escalations",
                    400,
                )

            # Check if an appeal is already active
            active_stmt = select(IncidentAppealRow).where(
                IncidentAppealRow.institution_id == tx.principal.institution_id,
                IncidentAppealRow.incident_id == incident_id,
                IncidentAppealRow.status.in_(("SUBMITTED", "IN_REVIEW")),
            )
            existing_active = (await tx.session.scalars(active_stmt)).first()
            if existing_active is not None:
                raise ApiError(
                    "APPEAL_ALREADY_ACTIVE",
                    "An active appeal is already pending for this incident",
                    409,
                )

            appeal_id = uuid4()
            row = IncidentAppealRow(
                id=appeal_id,
                institution_id=inc.institution_id,
                incident_id=incident_id,
                student_id=tx.principal.id,
                reason=request.reason,
                requested_relief=request.requested_relief,
                status="SUBMITTED",
                created_at=now(),
                updated_at=now(),
            )
            tx.session.add(row)
            await tx.session.flush()

            # Record appeal submission in incident audit chain
            await self.incidents.update_incident_status(
                tx,
                incident_id,
                new_status=inc.status,
                actor_id=tx.principal.id,
                action_type="ADD_NOTE",
                notes=(
                    f"Formal appeal filed ({request.requested_relief}): {request.reason[:120]}..."
                ),
            )

            return appeal_row_to_view(row)

    async def list_appeals(
        self,
        current: UserSession,
        incident_id: UUID,
    ) -> list[IncidentAppealView]:
        """List appeals filed for an incident."""
        async with self.access.transaction(current) as tx:
            inc = await self.incidents.get_incident_context(tx, incident_id)
            if inc is None or inc.institution_id != tx.principal.institution_id:
                raise ApiError("RESOURCE_NOT_FOUND", "Incident not found", 404)

            stmt = (
                select(IncidentAppealRow)
                .where(
                    IncidentAppealRow.institution_id == tx.principal.institution_id,
                    IncidentAppealRow.incident_id == incident_id,
                )
                .order_by(IncidentAppealRow.created_at.desc())
            )
            rows = (await tx.session.scalars(stmt)).all()
            return [appeal_row_to_view(r) for r in rows]

    async def adjudicate_appeal(
        self,
        current: UserSession,
        appeal_id: UUID,
        request: AdjudicateAppealRequest,
    ) -> IncidentAppealView:
        """Adjudicate an appeal with independent supervisory review guarantee."""
        async with self.access.transaction(current) as tx:
            row = await tx.session.get(IncidentAppealRow, appeal_id)
            if row is None or row.institution_id != tx.principal.institution_id:
                raise ApiError("RESOURCE_NOT_FOUND", "Appeal not found", 404)

            inc = await self.incidents.get_incident_context(tx, row.incident_id)
            if inc is None:
                raise ApiError("RESOURCE_NOT_FOUND", "Associated incident not found", 404)

            staff_admission = await self.staff.authorize_staff(tx, current, inc.exam_id)
            if not staff_admission.is_supervisor and not staff_admission.is_admin:
                raise ApiError(
                    "AUTHORIZATION_DENIED",
                    "Only supervisors or administrators may adjudicate appeals",
                    403,
                )

            # Independent review enforcement: Reviewer who made the original adverse
            # decision CANNOT adjudicate appeal
            decision_stmt = (
                select(ReviewDecisionRow)
                .where(
                    ReviewDecisionRow.institution_id == tx.principal.institution_id,
                    ReviewDecisionRow.incident_id == row.incident_id,
                )
                .order_by(ReviewDecisionRow.created_at.desc())
            )
            original_decision = (await tx.session.scalars(decision_stmt)).first()
            if original_decision is not None and original_decision.reviewer_id == tx.principal.id:
                raise ApiError(
                    "CONFLICT_OF_INTEREST",
                    "Supervisory review must be conducted by an independent reviewer",
                    403,
                )

            decided_at = now()
            row.status = request.verdict
            row.supervisory_reviewer_id = tx.principal.id
            row.supervisory_verdict = request.verdict
            row.supervisory_rationale = request.rationale
            row.supervisory_decided_at = decided_at
            row.updated_at = decided_at

            await tx.session.flush()

            # If appeal is overturned in student's favor, transition incident to
            # DISMISSED and release hold
            if request.verdict == "OVERTURNED":
                await self.incidents.update_incident_status(
                    tx,
                    row.incident_id,
                    new_status="DISMISSED",
                    actor_id=tx.principal.id,
                    action_type="STATUS_CHANGE",
                    notes=f"Appeal OVERTURNED by supervisor: {request.rationale}",
                    legal_hold=False,
                )
            else:
                await self.incidents.update_incident_status(
                    tx,
                    row.incident_id,
                    new_status=inc.status,
                    actor_id=tx.principal.id,
                    action_type="ADD_NOTE",
                    notes=f"Appeal {request.verdict} by supervisor: {request.rationale}",
                )

            return appeal_row_to_view(row)
