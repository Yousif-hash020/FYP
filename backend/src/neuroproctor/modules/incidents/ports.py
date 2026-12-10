"""Decoupled ports for incident lifecycle domain; no cross-domain internal SQL imports."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.identity.models import UserSession


@dataclass(frozen=True)
class AttemptIncidentAdmission:
    institution_id: UUID
    attempt_id: UUID
    exam_id: UUID
    student_id: UUID
    actor_id: UUID
    is_staff: bool


class AttemptIncidentScopePort(Protocol):
    """Authorize access to incident records for an attempt."""

    async def authorize(
        self,
        access: AuthorizationTransaction,
        current: UserSession,
        attempt_id: UUID,
        *,
        require_staff: bool = False,
    ) -> AttemptIncidentAdmission: ...


class EvidenceHoldPort(Protocol):
    """Apply or release legal hold on media recordings."""

    async def apply_hold(
        self,
        access: AuthorizationTransaction,
        recording_id: UUID,
    ) -> None: ...

    async def release_hold(
        self,
        access: AuthorizationTransaction,
        recording_id: UUID,
    ) -> None: ...
