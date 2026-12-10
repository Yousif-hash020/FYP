(
    """Decoupled ports for temporal monitoring rules """
    """domain; no direct SQL or cross-domain internal imports."""
)

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.observations.contracts import FrameObservation


@dataclass(frozen=True)
class AttemptTemporalAdmission:
    institution_id: UUID
    attempt_id: UUID
    exam_id: UUID
    student_id: UUID
    actor_id: UUID
    is_staff: bool
    status: str


@dataclass(frozen=True)
class ExamTemporalAdmission:
    institution_id: UUID
    exam_id: UUID
    actor_id: UUID
    is_staff: bool


class AttemptTemporalScopePort(Protocol):
    """Authorize attempt access and resolve owning exam/tenant."""

    async def authorize(
        self,
        institution_id: UUID,
        attempt_id: UUID,
        actor_id: UUID,
        *,
        require_staff: bool = False,
    ) -> AttemptTemporalAdmission: ...


class ExamTemporalScopePort(Protocol):
    """Authorize exam policy access and check staff privileges."""

    async def authorize_exam(
        self,
        institution_id: UUID,
        exam_id: UUID,
        actor_id: UUID,
        *,
        require_staff: bool = False,
    ) -> ExamTemporalAdmission: ...


class ObservationFeedPort(Protocol):
    """Fetch immutable frame observations for an attempt."""

    async def fetch_frames(
        self,
        current: UserSession,
        attempt_id: UUID,
        *,
        start_pts: int | None = None,
        end_pts: int | None = None,
    ) -> list[FrameObservation]: ...
