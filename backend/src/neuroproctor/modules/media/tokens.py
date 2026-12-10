"""Server-only LiveKit JWT signer; no bearer URL or client-supplied capabilities."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID

import jwt
from pydantic import SecretStr

if TYPE_CHECKING:
    # The independent guard needs signing, not owning-domain SQL repositories.
    from neuroproctor.modules.attempts.media_access import MediaEligibility, MediaPurpose
    from neuroproctor.modules.media.contracts import MediaSource


def sources(eligible: MediaEligibility) -> list[MediaSource]:
    allowed: list[MediaSource] = []
    if eligible.camera:
        allowed.append("camera")
    if eligible.screen:
        allowed.append("screen_share")
    return allowed


class LiveKitSigner:
    def __init__(self, api_key: str, api_secret: SecretStr):
        self.api_key, self.api_secret = api_key, api_secret

    def camera_worker(self, room_id: UUID, worker_id: UUID, expires_at: datetime) -> SecretStr:
        """Private subscriber only; never returned by a browser-grant route."""
        at = datetime.now(UTC)
        if not 0 < (expires_at - at).total_seconds() <= 30:
            raise ValueError("Camera worker deadline must be within 30 seconds")
        return SecretStr(
            jwt.encode(
                {
                    "iss": self.api_key,
                    "sub": str(worker_id),
                    "iat": int(at.timestamp()),
                    "nbf": int(at.timestamp()),
                    "exp": int(expires_at.timestamp()),
                    "video": {
                        "roomJoin": True,
                        "room": str(room_id),
                        "roomAdmin": False,
                        "roomCreate": False,
                        "roomList": False,
                        "roomRecord": False,
                        "canPublish": False,
                        "canSubscribe": True,
                        "canPublishData": False,
                        "canUpdateOwnMetadata": False,
                        "canPublishSources": [],
                    },
                },
                self.api_secret.get_secret_value(),
                algorithm="HS256",
            )
        )

    def participant(
        self,
        eligible: MediaEligibility,
        purpose: MediaPurpose,
        room_id: UUID,
        participant_id: UUID,
        expires_at: datetime,
    ) -> SecretStr:
        at = datetime.now(UTC)
        if (
            expires_at <= at
            or expires_at > eligible.deadline
            or (expires_at - at).total_seconds() > 60
        ):
            raise ValueError("Media grant deadline is outside its authorized lifetime")
        if purpose not in {"student", "invigilator"}:
            raise ValueError("Public participant purpose is not permitted")
        publish = purpose == "student"
        allowed = sources(eligible) if publish else []
        if publish and not allowed:
            raise ValueError("No collection source is authorized by policy")
        grants = {
            "roomJoin": True,
            "room": str(room_id),
            "roomAdmin": False,
            "roomCreate": False,
            "roomList": False,
            "roomRecord": False,
            "canPublish": publish,
            "canSubscribe": not publish,
            "canPublishData": False,
            "canUpdateOwnMetadata": False,
            "canPublishSources": allowed,
        }
        return SecretStr(
            jwt.encode(
                {
                    "iss": self.api_key,
                    "sub": str(participant_id),
                    "iat": int(at.timestamp()),
                    "nbf": int(at.timestamp()),
                    "exp": int(expires_at.timestamp()),
                    "video": grants,
                },
                self.api_secret.get_secret_value(),
                algorithm="HS256",
            )
        )

    def administration(self, room_id: UUID, *, create: bool = False) -> SecretStr:
        # Used only by private control adapter, never a browser-grant route.
        at = int(datetime.now(UTC).timestamp())
        return SecretStr(
            jwt.encode(
                {
                    "iss": self.api_key,
                    "iat": at,
                    "nbf": at,
                    "exp": at + 30,
                    "video": {
                        "room": str(room_id),
                        "roomCreate": create,
                        "roomAdmin": not create,
                        "roomList": False,
                        "roomRecord": False,
                        "canPublish": False,
                        "canSubscribe": False,
                        "canPublishData": False,
                    },
                },
                self.api_secret.get_secret_value(),
                algorithm="HS256",
            )
        )
