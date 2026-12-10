import logging
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from pydantic import SecretStr
from sqlalchemy import select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.attempts.media_access import AttemptMediaAccess
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.media.models import RoomRow
from neuroproctor.modules.media.tokens import LiveKitSigner


class RecordingRoomAccess(Protocol):
    async def issue(
        self,
        tx: AuthorizationTransaction,
        current: UserSession,
        attempt_id: UUID,
        participant_id: UUID,
        deadline: datetime,
    ) -> tuple[UUID, SecretStr]: ...


class SQLRecordingRoomAccess:
    def __init__(self, attempts: AttemptMediaAccess, signer: LiveKitSigner):
        self.attempts, self.signer = attempts, signer

    async def issue(
        self,
        tx: AuthorizationTransaction,
        current: UserSession,
        attempt_id: UUID,
        participant_id: UUID,
        deadline: datetime,
    ) -> tuple[UUID, SecretStr]:
        eligible = await self.attempts.authorize(tx, current, attempt_id, "invigilator", None, None)
        room = await tx.session.scalar(
            select(RoomRow).where(
                RoomRow.institution_id == tx.principal.institution_id,
                RoomRow.attempt_id == attempt_id,
            )
        )
        if room is None:
            raise ApiError(
                "RECORDING_SOURCE_UNAVAILABLE", "No published attempt room is available", 409
            )
        logging.getLogger("neuroproctor.evidence").info(
            "recording_capability_window remaining_ms=%s policy_window_valid=%s",
            int((deadline - datetime.now(UTC)).total_seconds() * 1000),
            deadline <= eligible.deadline,
        )
        return room.id, self.signer.participant(
            eligible, "invigilator", room.id, participant_id, deadline
        )
