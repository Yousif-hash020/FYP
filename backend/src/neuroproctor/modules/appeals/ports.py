"""Decoupled ports for appeals and human review domain; no cross-domain internal SQL imports."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.identity.models import UserSession


@dataclass(frozen=True)
class IncidentReviewContext:
    institution_id: UUID
    incident_id: UUID
    attempt_id: UUID
    exam_id: UUID
    student_id: UUID
    incident_type: str
    severity: str
    status: str
    legal_hold: bool
    assigned_reviewer_id: UUID | None


@dataclass(frozen=True)
class StaffReviewAdmission:
    institution_id: UUID
    actor_id: UUID
    is_reviewer: bool
    is_supervisor: bool
    is_admin: bool


@dataclass(frozen=True)
class StudentAppealAdmission:
    institution_id: UUID
    actor_id: UUID
    student_id: UUID
    is_student: bool
    is_admin: bool


class IncidentAppealsAccessPort(Protocol):
    """Access and lifecycle mutations on authoritative review incidents."""

    async def get_incident_context(
        self,
        access: AuthorizationTransaction,
        incident_id: UUID,
    ) -> IncidentReviewContext | None: ...

    async def claim_incident(
        self,
        access: AuthorizationTransaction,
        incident_id: UUID,
        reviewer_id: UUID,
        notes: str | None = None,
    ) -> IncidentReviewContext: ...

    async def update_incident_status(
        self,
        access: AuthorizationTransaction,
        incident_id: UUID,
        new_status: str,
        actor_id: UUID,
        action_type: str,
        notes: str,
        legal_hold: bool | None = None,
    ) -> IncidentReviewContext: ...


class ReviewStaffAdmissionPort(Protocol):
    """Verify staff reviewer or supervisor authority."""

    async def authorize_staff(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        exam_id: UUID,
    ) -> StaffReviewAdmission: ...


class StudentAppealAdmissionPort(Protocol):
    """Verify student authority to submit counterevidence or appeals."""

    async def authorize_student(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        attempt_id: UUID,
    ) -> StudentAppealAdmission: ...
