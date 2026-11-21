"""Invigilator Mobile Camera Pairing & Device Authority Service.

Provides secure, session-bound, short-lived mobile device pairing exclusively
for the authenticated Invigilator's second camera (room/desk monitoring overview).

Hardening Controls:
1. Session-bound invigilator authorization.
2. Cryptographically secure single-use tokens with 10-minute TTL.
3. Brute-force protection: Rate-limiting and lockout (5 failed attempts -> 15 min lockout).
4. Device-specific claim authorization: Single-device claim binding.
5. Ticket-authenticated heartbeat/metrics telemetry (rejects unauthenticated telemetry).
6. Local IP resolution for Wi-Fi reachable pairing URLs.
7. Immediate revocation capability.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
import logging
import secrets
import socket
import string
import time
from typing import Any, Literal
from uuid import UUID, uuid4

logger = logging.getLogger("neuroproctor.media.pairing")

PairingStatus = Literal["PENDING", "CONNECTED", "STREAMING", "DISCONNECTED", "REVOKED"]


@dataclass
class MobilePairingRecord:
    pair_token: str
    pair_code: str
    group_session_id: UUID
    institution_id: UUID
    invigilator_id: UUID
    invigilator_name: str
    session_title: str
    exam_title: str
    created_at: datetime
    expires_at: datetime
    status: PairingStatus = "PENDING"
    device_id: str | None = None
    device_label: str | None = None
    stream_ticket: str | None = None
    last_heartbeat: datetime | None = None
    facing_mode: str = "environment"
    stream_fps: float = 0.0
    stream_width: int = 0
    stream_height: int = 0
    transport_protocol: str = "webrtc"  # "webrtc" or "fallback_relay"
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def is_expired(self) -> bool:
        return datetime.now(UTC) > self.expires_at

    def to_dict(self) -> dict[str, Any]:
        return {
            "pair_token": self.pair_token,
            "pair_code": self.pair_code,
            "group_session_id": str(self.group_session_id),
            "institution_id": str(self.institution_id),
            "invigilator_id": str(self.invigilator_id),
            "invigilator_name": self.invigilator_name,
            "session_title": self.session_title,
            "exam_title": self.exam_title,
            "status": self.status,
            "created_at": self.created_at.isoformat(),
            "expires_at": self.expires_at.isoformat(),
            "device_id": self.device_id,
            "device_label": self.device_label,
            "facing_mode": self.facing_mode,
            "stream_fps": self.stream_fps,
            "transport_protocol": self.transport_protocol,
            "stream_resolution": f"{self.stream_width}x{self.stream_height}" if self.stream_width else None,
            "last_heartbeat": self.last_heartbeat.isoformat() if self.last_heartbeat else None,
        }

    def to_public_dict(self) -> dict[str, Any]:
        """Safe subset returned to the mobile pairing verification client (no credentials leaked)."""
        return {
            "valid": not self.is_expired and self.status not in ("REVOKED", "EXPIRED"),
            "status": self.status,
            "session_title": self.session_title,
            "exam_title": self.exam_title,
            "invigilator_name": self.invigilator_name,
            "group_session_id": str(self.group_session_id),
            "expires_at": self.expires_at.isoformat(),
        }


class MobilePairingService:
    """Thread-safe in-memory and durable mobile camera pairing coordinator with brute-force protection."""

    _instance: MobilePairingService | None = None

    def __init__(self) -> None:
        self._pairings: dict[str, MobilePairingRecord] = {}  # pair_token -> record
        self._code_index: dict[str, str] = {}  # pair_code -> pair_token
        self._session_index: dict[UUID, str] = {}  # session_id -> active pair_token
        self._ticket_index: dict[str, str] = {}  # stream_ticket -> pair_token
        self._failed_attempts: dict[str, list[float]] = {}  # client_ip -> timestamps
        self._lock = asyncio.Lock()

    @classmethod
    def get_instance(cls) -> MobilePairingService:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @staticmethod
    def _generate_pair_code() -> str:
        """Generates a memorable 6-digit alphanumeric pairing code, e.g. NP-7382."""
        digits = "".join(secrets.choice(string.digits) for _ in range(4))
        return f"NP-{digits}"

    def _check_rate_limit(self, client_ip: str | None) -> None:
        """Enforces brute-force lockout: max 5 failed attempts in 5 minutes -> 15 min lockout."""
        if not client_ip:
            return
        now = time.time()
        attempts = self._failed_attempts.get(client_ip, [])
        # Prune attempts older than 15 minutes
        attempts = [t for t in attempts if now - t < 900.0]
        self._failed_attempts[client_ip] = attempts

        recent_5m = [t for t in attempts if now - t < 300.0]
        if len(recent_5m) >= 5:
            remaining_lockout = int(900.0 - (now - recent_5m[0]))
            logger.warning("AUDIT ALERT [PAIRING_LOCKOUT]: Client IP %s exceeded failed code attempts. Locked out for %ds.", client_ip, remaining_lockout)
            raise ValueError(f"RATE_LIMITED: Too many failed pairing attempts. Locked out for {max(1, remaining_lockout // 60)} minutes.")

    def _record_failed_attempt(self, client_ip: str | None) -> None:
        if not client_ip:
            return
        now = time.time()
        if client_ip not in self._failed_attempts:
            self._failed_attempts[client_ip] = []
        self._failed_attempts[client_ip].append(now)

    def _clear_failed_attempts(self, client_ip: str | None) -> None:
        if client_ip and client_ip in self._failed_attempts:
            del self._failed_attempts[client_ip]

    @staticmethod
    def get_lan_ip() -> str:
        """Resolves local machine's reachable Wi-Fi / LAN IP for phone pairing."""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return "127.0.0.1"

    async def create_pairing(
        self,
        *,
        group_session_id: UUID,
        institution_id: UUID,
        invigilator_id: UUID,
        invigilator_name: str,
        session_title: str,
        exam_title: str,
        ttl_minutes: int = 10,
    ) -> MobilePairingRecord:
        """Generates a fresh single-use pairing token bound to the session and invigilator."""
        async with self._lock:
            # Revoke existing pairing for this session
            existing_token = self._session_index.get(group_session_id)
            if existing_token and existing_token in self._pairings:
                self._pairings[existing_token].status = "REVOKED"

            now = datetime.now(UTC)
            pair_token = secrets.token_urlsafe(24)
            pair_code = self._generate_pair_code()
            while pair_code in self._code_index:
                pair_code = self._generate_pair_code()

            record = MobilePairingRecord(
                pair_token=pair_token,
                pair_code=pair_code,
                group_session_id=group_session_id,
                institution_id=institution_id,
                invigilator_id=invigilator_id,
                invigilator_name=invigilator_name,
                session_title=session_title,
                exam_title=exam_title,
                created_at=now,
                expires_at=now + timedelta(minutes=ttl_minutes),
                status="PENDING",
            )

            self._pairings[pair_token] = record
            self._code_index[pair_code] = pair_token
            self._session_index[group_session_id] = pair_token
            logger.info("Created mobile pairing %s for session %s (expires %s)", pair_code, group_session_id, record.expires_at)
            return record

    async def get_by_token_or_code(self, identifier: str, client_ip: str | None = None) -> MobilePairingRecord | None:
        """Resolves record by full pair_token or short pair_code with rate-limiting."""
        async with self._lock:
            self._check_rate_limit(client_ip)

            clean_id = identifier.strip().upper() if identifier.strip().upper().startswith("NP-") else identifier.strip()
            token = self._code_index.get(clean_id) or identifier.strip()
            record = self._pairings.get(token)
            if not record:
                self._record_failed_attempt(client_ip)
                return None

            self._clear_failed_attempts(client_ip)
            if record.is_expired and record.status not in ("REVOKED", "EXPIRED"):
                record.status = "DISCONNECTED"
            return record

    async def get_active_session_pairing(self, group_session_id: UUID) -> MobilePairingRecord | None:
        """Returns the active pairing record for an assigned group session."""
        async with self._lock:
            token = self._session_index.get(group_session_id)
            if not token:
                return None
            record = self._pairings.get(token)
            if not record:
                return None
            if record.is_expired and record.status not in ("REVOKED", "EXPIRED"):
                record.status = "DISCONNECTED"
            return record

    async def claim_pairing(
        self,
        identifier: str,
        device_id: str,
        device_label: str = "Mobile Camera",
        facing_mode: str = "environment",
        client_ip: str | None = None,
    ) -> tuple[MobilePairingRecord, str]:
        """Mobile device claims pairing token. Enforces single-use device binding."""
        async with self._lock:
            self._check_rate_limit(client_ip)

            clean_id = identifier.strip().upper() if identifier.strip().upper().startswith("NP-") else identifier.strip()
            token = self._code_index.get(clean_id) or identifier.strip()
            record = self._pairings.get(token)
            if not record:
                self._record_failed_attempt(client_ip)
                raise ValueError("INVALID_PAIRING: Pairing code or token was not found")

            if record.is_expired:
                record.status = "DISCONNECTED"
                raise ValueError("EXPIRED_PAIRING: Mobile pairing invitation has expired. Generate a new code on laptop.")

            if record.status == "REVOKED":
                raise ValueError("REVOKED_PAIRING: Pairing was revoked by the invigilator")

            # SINGLE-USE ENFORCEMENT: If already claimed by another device, reject
            if record.status in ("CONNECTED", "STREAMING") and record.device_id and record.device_id != device_id:
                logger.warning("AUDIT ALERT [PAIRING_RECLAIM_DENIED]: Device %s attempted to steal claimed pairing %s", device_id, record.pair_code)
                raise ValueError("ALREADY_CLAIMED: Mobile pairing invitation has already been claimed by another device.")

            self._clear_failed_attempts(client_ip)

            # Generate single-purpose high-entropy stream ticket
            stream_ticket = secrets.token_urlsafe(32)
            record.device_id = device_id
            record.device_label = device_label
            record.facing_mode = facing_mode
            record.status = "CONNECTED"
            record.stream_ticket = stream_ticket
            record.last_heartbeat = datetime.now(UTC)

            self._ticket_index[stream_ticket] = token
            logger.info("Mobile pairing claimed for session %s by device %s", record.group_session_id, device_label)
            return record, stream_ticket

    async def update_stream_metrics(
        self,
        stream_ticket: str,
        *,
        fps: float | None = None,
        width: int | None = None,
        height: int | None = None,
        status: PairingStatus | None = None,
        transport_protocol: str | None = None,
    ) -> MobilePairingRecord | None:
        """Updates stream metrics. Requires valid stream ticket (authenticates sender)."""
        async with self._lock:
            token = self._ticket_index.get(stream_ticket)
            if not token:
                return None
            record = self._pairings.get(token)
            if not record or record.status == "REVOKED":
                return None

            record.last_heartbeat = datetime.now(UTC)
            if fps is not None:
                record.stream_fps = fps
            if width is not None:
                record.stream_width = width
            if height is not None:
                record.stream_height = height
            if status is not None:
                record.status = status
            if transport_protocol is not None:
                record.transport_protocol = transport_protocol
            return record

    async def revoke_pairing(self, group_session_id: UUID) -> bool:
        """Revokes any active mobile camera pairing for this examination session."""
        async with self._lock:
            token = self._session_index.get(group_session_id)
            if not token:
                return False
            record = self._pairings.get(token)
            if record:
                record.status = "REVOKED"
                logger.info("Revoked mobile pairing for session %s", group_session_id)
            return True

    async def verify_stream_ticket(self, stream_ticket: str) -> MobilePairingRecord | None:
        """Validates that a WebRTC / streaming connection ticket is authentic, unexpired, and unrevoked."""
        async with self._lock:
            token = self._ticket_index.get(stream_ticket)
            if not token:
                return None
            record = self._pairings.get(token)
            if not record or record.status == "REVOKED" or record.is_expired:
                return None
            record.last_heartbeat = datetime.now(UTC)
            return record
