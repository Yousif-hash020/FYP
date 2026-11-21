"""WebRTC Signaling Hub & Resilient Relay for Dual-Camera Invigilator Surveillance.

Facilitates real-time P2P WebRTC signaling (Offer/Answer/ICE) between the
Invigilator's Mobile Phone Camera (Publisher) and Laptop Dashboard (Subscriber).

Provides:
1. Authenticated session-bound signaling room isolation.
2. Standard WebRTC SDP Offer/Answer negotiation.
3. Trickle ICE candidate routing.
4. STUN/TURN server configuration distribution.
5. Explicitly labelled low-latency WebSocket frame streaming fallback for
   environments where symmetric enterprise NATs prohibit direct WebRTC P2P media connections.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Literal
from uuid import UUID

from fastapi import WebSocket, WebSocketDisconnect

logger = logging.getLogger("neuroproctor.media.webrtc")

PeerRole = Literal["laptop_dashboard", "mobile_camera"]

# Default STUN configuration for peer-to-peer NAT traversal
DEFAULT_ICE_SERVERS = [
    {"urls": "stun:stun.l.google.com:19302"},
    {"urls": "stun:stun1.l.google.com:19302"},
]


class WebRTCSessionRoom:
    """Manages active signaling connections for a single group session."""

    def __init__(self, session_id: UUID) -> None:
        self.session_id = session_id
        self.laptop_ws: WebSocket | None = None
        self.mobile_ws: WebSocket | None = None
        self.mobile_device_info: dict[str, Any] = {}
        self.is_streaming = False
        self.transport_mode: str = "webrtc_negotiating"  # "webrtc_p2p" | "websocket_fallback"
        self.frames_relayed = 0

    @property
    def is_connected(self) -> bool:
        return self.laptop_ws is not None and self.mobile_ws is not None


class WebRTCRelayHub:
    """Registry managing active dual-camera signaling rooms across examination sessions."""

    _instance: WebRTCRelayHub | None = None

    def __init__(self) -> None:
        self._rooms: dict[UUID, WebRTCSessionRoom] = {}
        self._lock = asyncio.Lock()

    @classmethod
    def get_instance(cls) -> WebRTCRelayHub:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    async def get_or_create_room(self, session_id: UUID) -> WebRTCSessionRoom:
        async with self._lock:
            if session_id not in self._rooms:
                self._rooms[session_id] = WebRTCSessionRoom(session_id)
            return self._rooms[session_id]

    async def register_peer(
        self,
        session_id: UUID,
        ws: WebSocket,
        peer_role: PeerRole,
        device_info: dict[str, Any] | None = None,
    ) -> WebRTCSessionRoom:
        room = await self.get_or_create_room(session_id)
        if peer_role == "laptop_dashboard":
            room.laptop_ws = ws
            logger.info("Room %s: Laptop dashboard registered for mobile surveillance", session_id)
            # Send ICE configuration to laptop
            await ws.send_json({
                "type": "ice_servers",
                "ice_servers": DEFAULT_ICE_SERVERS,
            })
            # If mobile is already connected, notify laptop immediately to initiate or receive offer
            if room.mobile_ws is not None:
                await ws.send_json({
                    "type": "mobile_connected",
                    "device_info": room.mobile_device_info,
                    "is_streaming": room.is_streaming,
                    "transport_mode": room.transport_mode,
                })
        else:
            room.mobile_ws = ws
            room.mobile_device_info = device_info or {}
            logger.info("Room %s: Mobile camera registered (%s)", session_id, room.mobile_device_info)
            # Send ICE configuration to mobile
            await ws.send_json({
                "type": "ice_servers",
                "ice_servers": DEFAULT_ICE_SERVERS,
            })
            # Notify laptop dashboard that mobile has connected
            if room.laptop_ws is not None:
                try:
                    await room.laptop_ws.send_json({
                        "type": "mobile_connected",
                        "device_info": room.mobile_device_info,
                    })
                except Exception as e:
                    logger.warning("Failed to notify laptop of mobile connection: %s", e)
        return room

    async def unregister_peer(
        self,
        session_id: UUID,
        ws: WebSocket,
        peer_role: PeerRole,
    ) -> None:
        async with self._lock:
            room = self._rooms.get(session_id)
            if not room:
                return

            if peer_role == "laptop_dashboard" and room.laptop_ws == ws:
                room.laptop_ws = None
                logger.info("Room %s: Laptop dashboard disconnected", session_id)
                if room.mobile_ws:
                    try:
                        await room.mobile_ws.send_json({"type": "laptop_disconnected"})
                    except Exception:
                        pass
            elif peer_role == "mobile_camera" and room.mobile_ws == ws:
                room.mobile_ws = None
                room.is_streaming = False
                logger.info("Room %s: Mobile camera disconnected", session_id)
                if room.laptop_ws:
                    try:
                        await room.laptop_ws.send_json({"type": "mobile_disconnected"})
                    except Exception:
                        pass

            if room.laptop_ws is None and room.mobile_ws is None:
                del self._rooms[session_id]

    async def relay_message(
        self,
        session_id: UUID,
        sender_role: PeerRole,
        data: dict[str, Any],
    ) -> None:
        """Forwards WebRTC signaling (offer/answer/ice) or fallback frames to the counter-peer."""
        room = self._rooms.get(session_id)
        if not room:
            return

        target_ws = room.laptop_ws if sender_role == "mobile_camera" else room.mobile_ws
        if target_ws is None:
            return

        msg_type = data.get("type")
        if msg_type == "webrtc_offer":
            room.transport_mode = "webrtc_negotiating"
            logger.info("Room %s: Relaying WebRTC SDP Offer from %s", session_id, sender_role)
        elif msg_type == "webrtc_answer":
            room.transport_mode = "webrtc_connected"
            logger.info("Room %s: Relaying WebRTC SDP Answer from %s", session_id, sender_role)
        elif msg_type == "webrtc_status":
            status = data.get("status")
            if status == "connected":
                room.transport_mode = "webrtc_p2p"
                room.is_streaming = True
            elif status == "fallback":
                room.transport_mode = "websocket_fallback"
        elif msg_type in ("relay_frame", "stream_frame"):
            room.frames_relayed += 1
            room.is_streaming = True
            room.transport_mode = "websocket_fallback"

        try:
            await target_ws.send_json(data)
        except Exception as e:
            logger.warning("Relay error in session %s (%s -> %s): %s", session_id, sender_role, msg_type, e)
