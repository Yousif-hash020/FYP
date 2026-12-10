"""Private bounded SFU control. Never forwards raw responses or credentials."""

import json
import logging
import re
from uuid import UUID

import httpx

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.media.tokens import LiveKitSigner


class LiveKitControl:
    def __init__(self, origin: str, signer: LiveKitSigner):
        self.origin, self.signer = origin.rstrip("/"), signer
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(3.0),
            follow_redirects=False,
            trust_env=False,
            limits=httpx.Limits(max_connections=5, max_keepalive_connections=2),
        )

    async def close(self) -> None:
        await self.client.aclose()

    async def healthy(self) -> None:
        try:
            async with self.client.stream("GET", self.origin + "/") as response:
                if response.status_code != 200:
                    logging.getLogger("neuroproctor.media").warning(
                        "media_control_failed operation=health status=%s", response.status_code
                    )
                    raise ApiError("MEDIA_CONTROL_UNAVAILABLE", "Media control is unavailable", 503)
        except httpx.HTTPError as exc:
            logging.getLogger("neuroproctor.media").warning(
                "media_control_failed operation=health error=%s", type(exc).__name__
            )
            raise ApiError(
                "MEDIA_CONTROL_UNAVAILABLE", "Media control is unavailable", 503
            ) from None

    async def create(self, room_id: UUID) -> None:
        await self.request(
            "CreateRoom",
            room_id,
            {
                "name": str(room_id),
                "empty_timeout": 30,
                "departure_timeout": 5,
                "max_participants": 22,
                "metadata": "",
            },
            create=True,
        )

    async def remove(self, room_id: UUID, participant_id: UUID) -> None:
        await self.request(
            "RemoveParticipant", room_id, {"room": str(room_id), "identity": str(participant_id)}
        )

    async def camera_track(self, room_id: UUID, participant_id: UUID) -> str:
        """Resolve the current camera SID from the SFU, never a browser claim."""
        token = self.signer.administration(room_id)
        try:
            async with self.client.stream(
                "POST",
                self.origin + "/twirp/livekit.RoomService/GetParticipant",
                headers={"Authorization": "Bearer " + token.get_secret_value()},
                json={"room": str(room_id), "identity": str(participant_id)},
            ) as response:
                if response.status_code != 200:
                    raise ValueError("Participant unavailable")
                raw = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=4096):
                    if len(raw) + len(chunk) > 32_768:
                        raise ValueError("Participant response exceeds limit")
                    raw.extend(chunk)
                participant = json.loads(raw)
                if not isinstance(participant, dict) or participant.get("identity") != str(
                    participant_id
                ):
                    raise ValueError("Participant identity mismatch")
                tracks = participant.get("tracks", [])
                if not isinstance(tracks, list) or len(tracks) > 32:
                    raise ValueError("Track response exceeds limit")
                cameras: list[str] = [
                    track["sid"]
                    for track in tracks
                    if isinstance(track, dict)
                    and track.get("type") == "VIDEO"
                    and track.get("source") == "CAMERA"
                    and track.get("muted", False) is False
                    and isinstance(track.get("sid"), str)
                    and re.fullmatch(r"TR_[A-Za-z0-9]{1,64}", track["sid"])
                ]
                if len(cameras) != 1:
                    raise ValueError("One active camera publication required")
                return cameras[0]
        except (httpx.HTTPError, ValueError, TypeError, KeyError):
            raise ApiError(
                "CAMERA_TRACK_UNAVAILABLE", "Camera publication is unavailable", 409
            ) from None

    async def request(
        self, method: str, room_id: UUID, body: dict[str, object], *, create: bool = False
    ) -> None:
        if method not in {"CreateRoom", "RemoveParticipant"}:
            raise ValueError("Unsupported SFU control method")
        token = self.signer.administration(room_id, create=create)
        try:
            async with self.client.stream(
                "POST",
                self.origin + "/twirp/livekit.RoomService/" + method,
                headers={"Authorization": "Bearer " + token.get_secret_value()},
                json=body,
            ) as response:
                if method == "RemoveParticipant" and response.status_code == 404:
                    return
                if response.status_code != 200:
                    detail = bytearray()
                    async for chunk in response.aiter_bytes(chunk_size=256):
                        if len(detail) + len(chunk) > 1024:
                            break
                        detail.extend(chunk)
                    category = "other"
                    try:
                        payload = json.loads(detail)
                        message = payload.get("msg") if isinstance(payload, dict) else None
                        if isinstance(message, str):
                            # Exact known error -> fixed code only. No arbitrary
                            # response text, identifiers, headers or credentials.
                            category = {
                                "reached configured limit for node": "NODE_CAPACITY",
                                "room is closed": "ROOM_CLOSED",
                                "requested room does not exist": "ROOM_ABSENT",
                                "no available nodes": "NODE_UNAVAILABLE",
                                "context canceled": "CANCELED",
                            }.get(message, "OTHER")
                    except (ValueError, UnicodeDecodeError):
                        pass
                    logging.getLogger("neuroproctor.media").warning(
                        "media_control_failed operation=%s status=%s category=%s",
                        method,
                        response.status_code,
                        category,
                    )
                    raise ApiError("MEDIA_CONTROL_UNAVAILABLE", "Media control is unavailable", 503)
                # Successful response body is not needed; never buffer SFU metadata.
        except httpx.HTTPError as exc:
            logging.getLogger("neuroproctor.media").warning(
                "media_control_failed operation=%s error=%s", method, type(exc).__name__
            )
            raise ApiError(
                "MEDIA_CONTROL_UNAVAILABLE", "Media control is unavailable", 503
            ) from None
