"""Same-origin cookie-authorized signaling only. WebRTC media never enters this relay."""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import overload
from urllib.parse import urlencode
from uuid import UUID, uuid4

from fastapi import WebSocket
from google.protobuf.json_format import MessageToDict, ParseDict, ParseError
from google.protobuf.message import DecodeError
from livekit.protocol.models import CAMERA, PARTICIPANT_REMOVED, SCREEN_SHARE, VIDEO, TrackInfo
from livekit.protocol.rtc import LeaveRequest, SignalRequest, SignalResponse
from starlette.websockets import WebSocketDisconnect
from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.identity.service import IdentityService
from neuroproctor.modules.media.control import LiveKitControl
from neuroproctor.modules.media.guard import MediaLeaseStore
from neuroproctor.modules.media.repository import SQLMediaRepository

SIGNAL_LIMIT = 65536
COOKIE_AUTH_MARKER = "cookie-authenticated"  # Protocol placeholder, never a credential.


def require_video_source(kind: int, source: int) -> None:
    # Source grants alone cannot distinguish an audio track mislabeled camera.
    if kind != VIDEO or source not in {CAMERA, SCREEN_SHARE}:
        raise ApiError("MEDIA_SOURCE_PROHIBITED", "Only camera and screen video are permitted", 403)


@overload
def sanitize_request(message: str) -> str: ...


@overload
def sanitize_request(message: bytes) -> bytes: ...


def sanitize_request(message: str | bytes) -> str | bytes:
    if len(message.encode() if isinstance(message, str) else message) > SIGNAL_LIMIT:
        raise ApiError("MEDIA_SIGNAL_LIMIT", "Signaling message exceeds its limit", 413)
    payload = SignalRequest()
    try:
        if isinstance(message, str):
            parsed = json.loads(message)
            if not isinstance(parsed, dict):
                raise ValueError("Invalid signal shape")
            ParseDict(parsed, payload, max_recursion_depth=32)
        else:
            payload.ParseFromString(message)
    except (ValueError, ParseError, DecodeError):
        raise ApiError("MEDIA_SIGNAL_INVALID", "Signaling message is invalid", 400) from None
    payload.DiscardUnknownFields()
    kind = payload.WhichOneof("message")
    if kind is None or kind == "update_audio_track":
        raise ApiError("MEDIA_SOURCE_PROHIBITED", "Signaling capability is not permitted", 403)
    if kind == "add_track":
        require_video_source(payload.add_track.type, payload.add_track.source)
    elif kind == "sync_state":
        for published in payload.sync_state.publish_tracks:
            require_video_source(published.track.type, published.track.source)
    return (
        json.dumps(MessageToDict(payload))
        if isinstance(message, str)
        else payload.SerializeToString()
    )


def response_tracks(payload: SignalResponse) -> list[TrackInfo]:
    kind = payload.WhichOneof("message")
    if kind == "join":
        return [
            track
            for participant in [payload.join.participant, *payload.join.other_participants]
            for track in participant.tracks
        ]
    if kind == "update":
        return [
            track for participant in payload.update.participants for track in participant.tracks
        ]
    if kind == "track_published":
        return [payload.track_published.track]
    return []


def sanitize_response(message: str, room_id: UUID, participant_id: UUID) -> str:
    if len(message.encode()) > SIGNAL_LIMIT:
        raise ApiError("MEDIA_SIGNAL_LIMIT", "Signaling message exceeds its limit", 413)
    try:
        parsed = json.loads(message)
        if not isinstance(parsed, dict):
            raise ValueError("Invalid signal shape")
        payload = ParseDict(parsed, SignalResponse(), max_recursion_depth=32)
    except (ValueError, ParseError):
        raise ApiError("MEDIA_SIGNAL_INVALID", "SFU transport is incompatible", 503) from None
    checked = sanitize_binary_response(payload.SerializeToString(), room_id, participant_id)
    return json.dumps(MessageToDict(SignalResponse.FromString(checked)))


def sanitize_binary_response(message: bytes, room_id: UUID, participant_id: UUID) -> bytes:
    if len(message) > SIGNAL_LIMIT:
        raise ApiError("MEDIA_SIGNAL_LIMIT", "Signaling message exceeds its limit", 413)
    payload = SignalResponse()
    try:
        payload.ParseFromString(message)
    except DecodeError:
        raise ApiError("MEDIA_SIGNAL_INVALID", "SFU transport is incompatible", 503) from None
    # Unknown/new response fields are not relayed with unreviewed credential semantics.
    payload.DiscardUnknownFields()
    kind = payload.WhichOneof("message")
    if kind is None:
        raise ApiError("MEDIA_SIGNAL_INVALID", "SFU transport is incompatible", 503)
    if kind == "room_moved":
        raise ApiError("MEDIA_ROOM_CHANGED", "Media room changed unexpectedly", 503)
    if kind == "refresh_token":
        payload.refresh_token = COOKIE_AUTH_MARKER
    for track in response_tracks(payload):
        require_video_source(track.type, track.source)
    if kind == "join" and (
        payload.join.room.name != str(room_id)
        or payload.join.participant.identity != str(participant_id)
        or payload.join.alternative_url
    ):
        raise ApiError("MEDIA_ROOM_CHANGED", "Media room changed unexpectedly", 503)
    return payload.SerializeToString()


def parameters(values: list[tuple[str, str]]) -> str:
    # No access_token, metadata, attributes, proxy destinations or v1 join blobs.
    rules = {
        "sdk": {"js", "python"},
        "auto_subscribe": {"0", "1"},
        "adaptive_stream": {"0", "1"},
        "disable_ice_lite": {"0", "1"},
        "reconnect": {"0", "1"},
        "use_json": {"1"},
        "subscriber_allow_pause": {"0", "1"},
        "auto_subscribe_data_track": {"0", "1"},
    }
    seen: set[str] = set()
    result: dict[str, str] = {}
    for key, value in values:
        if key in seen or len(value) > 64:
            raise ApiError("MEDIA_SIGNAL_INVALID", "Signaling parameters are invalid", 400)
        seen.add(key)
        valid = (
            (key in rules and value in rules[key])
            or (
                key in {"protocol", "client_protocol"}
                and value.isascii()
                and value.isdigit()
                and 1 <= int(value) <= 30
            )
            or (
                key == "reconnect_reason"
                and value.isascii()
                and value.isdigit()
                and 0 <= int(value) <= 20
            )
            or (
                key in {"os", "os_version", "browser", "browser_version", "device_model", "network"}
                and value.isascii()
                and all(c.isalnum() or c in ".-_ " for c in value)
            )
            or (key == "version" and value and all(c in "0123456789.-" for c in value))
            or (
                key == "sid"
                and value.startswith("PA_")
                and value.isascii()
                and all(c.isalnum() or c == "_" for c in value)
            )
        )
        if valid:
            result[key] = value
        else:
            raise ApiError("MEDIA_SIGNAL_INVALID", "Signaling parameters are invalid", 400)
    result.setdefault("protocol", "15")
    # Initial SFU messages are binary protobuf. Both response formats are validated
    # using their bounded schema/redaction paths; never rely on a format query flag.
    return urlencode(result)


class SignalingGateway:
    def __init__(
        self,
        origin: str,
        repo: SQLMediaRepository,
        control: LiveKitControl,
        identity: IdentityService,
        leases: MediaLeaseStore,
    ):
        self.origin = (
            origin.replace("https://", "wss://", 1).replace("http://", "ws://", 1).rstrip("/")
        )
        self.repo, self.control, self.identity = repo, control, identity
        self.leases = leases
        self._connected: set[UUID] = set()
        # Quiet dedicated transport logger: debug handshakes must never log Bearer.
        self._logger = logging.Logger(
            "neuroproctor.private-sfu-transport", level=logging.CRITICAL + 1
        )

    @asynccontextmanager
    async def slot(self, grant_id: UUID) -> AsyncIterator[None]:
        # Supported dev deployment is one API worker. Never silently run many workers
        # against this process-local duplicate guard; distributed admission is pending.
        if grant_id in self._connected or len(self._connected) >= 64:
            raise ApiError(
                "MEDIA_CONNECTION_LIMIT", "Media connection is already active or at capacity", 409
            )
        self._connected.add(grant_id)
        try:
            yield
        finally:
            self._connected.discard(grant_id)

    async def serve(self, browser: WebSocket, grant_id: UUID, session_id: str) -> None:
        async with self.slot(grant_id):
            query = parameters(list(browser.query_params.multi_items()))
            current = await self.identity.session(session_id)
            room, token, expires_at = await self.repo.connect(current, grant_id, uuid4())
            await asyncio.to_thread(self.leases.admit, grant_id, room, expires_at)
            upstream = self.origin + "/rtc?" + query
            try:
                await self.control.create(room)
                async with connect(
                    upstream,
                    additional_headers={"Authorization": "Bearer " + token.get_secret_value()},
                    max_size=SIGNAL_LIMIT,
                    max_queue=4,
                    write_limit=SIGNAL_LIMIT,
                    open_timeout=5,
                    close_timeout=2,
                    ping_interval=10,
                    ping_timeout=5,
                    proxy=None,
                    logger=self._logger,
                ) as sfu:
                    logging.getLogger("neuroproctor.media").info("media_private_signaling_ready")
                    await browser.accept()

                    async def browser_to_sfu() -> None:
                        while True:
                            msg = await browser.receive()
                            if msg["type"] == "websocket.disconnect":
                                return
                            value = (
                                msg.get("bytes")
                                if msg.get("bytes") is not None
                                else msg.get("text")
                            )
                            if not isinstance(value, (bytes, str)) or (
                                len(value.encode() if isinstance(value, str) else value)
                                > SIGNAL_LIMIT
                            ):
                                raise ApiError(
                                    "MEDIA_SIGNAL_LIMIT", "Signaling message exceeds its limit", 413
                                )
                            await sfu.send(sanitize_request(value))

                    async def sfu_to_browser() -> None:
                        first = True
                        async for msg in sfu:
                            checked = (
                                sanitize_response(msg, room, grant_id)
                                if isinstance(msg, str)
                                else sanitize_binary_response(msg, room, grant_id)
                            )
                            if first:
                                logging.getLogger("neuroproctor.media").info(
                                    "media_first_signal format=%s",
                                    "json" if isinstance(checked, str) else "protobuf",
                                )
                                first = False
                            if isinstance(checked, str):
                                await browser.send_text(checked)
                            else:
                                await browser.send_bytes(checked)

                    async def authority_watch() -> None:
                        while True:
                            await asyncio.sleep(2)
                            await asyncio.to_thread(self.leases.ready)
                            current_check = await self.identity.session(session_id)
                            await self.repo.connect(current_check, grant_id)

                    tasks = [
                        asyncio.create_task(fn())
                        for fn in (
                            browser_to_sfu,
                            sfu_to_browser,
                            authority_watch,
                        )
                    ]
                    try:
                        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                        for task in done:
                            task.result()
                        logging.getLogger("neuroproctor.media").info("media_signaling_peer_closed")
                    finally:
                        for task in tasks:
                            task.cancel()
                        await asyncio.gather(*tasks, return_exceptions=True)
            except (WebSocketDisconnect, WebSocketException, OSError, ValueError, ApiError) as exc:
                # No transport details, bearer, frames or cookie included in error output.
                logging.getLogger("neuroproctor.media").warning(
                    "media_connection_ended code=%s",
                    exc.code if isinstance(exc, ApiError) else type(exc).__name__,
                )
            finally:
                # A closed signaling socket alone does not prove media removal.
                try:
                    await asyncio.to_thread(self.leases.request, grant_id)
                    if browser.application_state.value == 1 and browser.client_state.value == 1:
                        try:
                            await browser.send_bytes(
                                SignalResponse(
                                    leave=LeaveRequest(
                                        can_reconnect=False,
                                        reason=PARTICIPANT_REMOVED,
                                        action=LeaveRequest.DISCONNECT,
                                    )
                                ).SerializeToString()
                            )
                        except (RuntimeError, WebSocketDisconnect):
                            logging.getLogger("neuroproctor.media").info(
                                "media_connection_closed_during_notice"
                            )
                    await self.control.remove(room, grant_id)
                    await asyncio.to_thread(self.leases.acknowledged, grant_id)
                finally:
                    if browser.application_state.value != 2 and browser.client_state.value != 2:
                        try:
                            await browser.close(code=1008, reason="Media connection ended")
                        except (RuntimeError, WebSocketDisconnect):
                            # Socket may close while private SFU removal is in flight.
                            logging.getLogger("neuroproctor.media").info(
                                "media_connection_closed_during_cleanup"
                            )
