"""Optional private observation side effect of accepted recording commands."""

from typing import Protocol
from uuid import UUID

from neuroproctor.modules.evidence.models import Recording
from neuroproctor.modules.identity.models import UserSession


class RecordingObserver(Protocol):
    async def start(self, current: UserSession, recording: Recording) -> bool: ...

    async def stop(self, recording_id: UUID) -> None: ...
