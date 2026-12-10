"""Owning media scope for a private, camera-only observation subscriber."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from neuroproctor.modules.authorization.repository import (
    AuthorizationRepository,
    AuthorizationTransaction,
)
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.media.tokens import LiveKitSigner


@dataclass(frozen=True)
class CameraScope:
    institution_id: UUID
    attempt_id: UUID
    room_id: UUID
    viewer_grant_id: UUID
    publisher_grant_id: UUID
    lease_generation: int
    policy_version: int
    expires_at: datetime


class CameraMediaAuthority(Protocol):
    """Public owning port; callers never import media persistence rows/adapters."""

    access: AuthorizationRepository
    signer: LiveKitSigner

    async def camera_viewer(self, current: UserSession, attempt_id: UUID) -> UUID: ...

    async def camera_scope_in(
        self, tx: AuthorizationTransaction, current: UserSession, viewer_grant_id: UUID
    ) -> CameraScope: ...
