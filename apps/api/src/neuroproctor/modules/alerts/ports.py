"""Decoupled ports for assigned-invigilator alert domain; no cross-domain internal SQL imports."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.identity.models import UserSession


@dataclass(frozen=True)
class ExamInvigilatorAdmission:
    institution_id: UUID
    exam_id: UUID
    actor_id: UUID
    is_assigned: bool
    is_admin: bool


@dataclass(frozen=True)
class AttemptAlertAdmission:
    institution_id: UUID
    attempt_id: UUID
    exam_id: UUID
    student_id: UUID
    actor_id: UUID
    is_staff: bool


@dataclass(frozen=True)
class SessionAlertAdmission:
    institution_id: UUID
    group_session_id: UUID
    exam_id: UUID
    actor_id: UUID
    is_assigned: bool
    is_admin: bool
    assignment_status: str


class ExamAlertAccessPort(Protocol):
    """Authorize invigilator or admin access to an exam's real-time alert feed."""

    async def authorize_exam(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        exam_id: UUID,
    ) -> ExamInvigilatorAdmission: ...


class AttemptAlertAccessPort(Protocol):
    """Authorize attempt alert creation and access."""

    async def authorize_attempt(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        attempt_id: UUID,
    ) -> AttemptAlertAdmission: ...


class SessionAlertAccessPort(Protocol):
    """Authorize invigilator or admin access to a group examination session alert feed."""

    async def authorize_session(
        self,
        current: UserSession,
        group_session_id: UUID,
    ) -> SessionAlertAdmission: ...
