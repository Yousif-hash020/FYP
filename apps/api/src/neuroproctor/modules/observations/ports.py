"""Decoupled ports for observations domain; no direct SQL or domain-internal cross-imports."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from neuroproctor.modules.observations.contracts import Source


@dataclass(frozen=True)
class AttemptObservationAdmission:
    institution_id: UUID
    attempt_id: UUID
    exam_id: UUID
    student_id: UUID
    actor_id: UUID
    is_staff: bool
    status: str
    camera_required: bool


@dataclass(frozen=True)
class RecordingValidation:
    recording_id: UUID
    institution_id: UUID
    attempt_id: UUID
    source: Source
    state: str


class AttemptScopePort(Protocol):
    """Recheck attempt validity, tenant isolation, and actor privileges."""

    async def authorize(
        self,
        institution_id: UUID,
        attempt_id: UUID,
        actor_id: UUID,
        *,
        require_staff: bool = False,
    ) -> AttemptObservationAdmission: ...


class RecordingScopePort(Protocol):
    """Validate that recording exists, belongs to attempt, and uses video-only source."""

    async def validate_recording(
        self,
        institution_id: UUID,
        attempt_id: UUID,
        recording_id: UUID,
        source: Source,
    ) -> RecordingValidation: ...


class ModelCatalogPort(Protocol):
    """Retrieve accepted model revision for proctoring observation tasks."""

    async def active_model_revision(
        self,
        institution_id: UUID,
        task: str,
    ) -> UUID | None: ...
