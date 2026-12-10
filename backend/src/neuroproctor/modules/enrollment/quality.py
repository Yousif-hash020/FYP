"""Private quality-worker port. No public vectors, fake model or permissive default."""

from dataclasses import dataclass
from typing import Literal, Protocol
from uuid import UUID

from pydantic import AwareDatetime, Field

from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.enrollment.contracts import EnrollmentContract


@dataclass(frozen=True)
class QualityCapability:
    model_revision: UUID
    dimensions: int


class ReferenceCandidate(EnrollmentContract):
    command_id: UUID
    expected_revision: int = Field(strict=True, ge=0)
    model_revision: UUID
    values: tuple[float, ...] = Field(min_length=16, max_length=2048, repr=False)
    expires_at: AwareDatetime
    outcome: Literal["GOOD", "LOW_QUALITY", "NO_FACE", "MULTIPLE_FACES"]


class QualityPort(Protocol):
    async def current(self, tx: AuthorizationTransaction) -> QualityCapability | None:
        """Resolve currently accepted task model, compatible runtime and private authority."""
        ...

    async def validate(self, tx: AuthorizationTransaction, candidate: ReferenceCandidate) -> bool:
        """Verify actual private-worker quality provenance, not a caller's PASS flag."""
        ...


class UnavailableQuality:
    async def current(self, tx: AuthorizationTransaction) -> QualityCapability | None:
        del tx
        return None

    async def validate(self, tx: AuthorizationTransaction, candidate: ReferenceCandidate) -> bool:
        del tx, candidate
        return False
