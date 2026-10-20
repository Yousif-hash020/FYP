"""Authenticated evidence envelopes; no camera/source authenticity claim."""

import hashlib
import hmac
import json
import secrets
from datetime import datetime
from typing import Literal
from uuid import UUID

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from pydantic import BaseModel, ConfigDict, Field, SecretBytes

MAX_SEGMENT_BYTES = 16 * 1024 * 1024


class EvidenceIntegrityError(ValueError):
    pass


class SegmentManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    version: Literal["1.0"] = "1.0"
    institution_id: UUID
    recording_id: UUID
    segment_id: UUID
    source: Literal["camera", "microphone", "screen_share"]
    media_type: Literal["video/webm", "audio/webm"]
    timebase: Literal["milliseconds"] = "milliseconds"
    start_ms: int = Field(ge=0, strict=True)
    end_ms: int = Field(ge=0, strict=True)
    captured_at: datetime
    bytes: int = Field(ge=1, le=MAX_SEGMENT_BYTES, strict=True)
    sha256: str = Field(pattern="^[0-9a-f]{64}$")
    ciphertext_sha256: str = Field(pattern="^[0-9a-f]{64}$")
    nonce: str = Field(pattern="^[0-9a-f]{24}$")

    @property
    def object_key(self) -> str:
        return f"{self.institution_id.hex}/{self.recording_id.hex}/{self.segment_id.hex}.enc"


def canonical(manifest: SegmentManifest) -> bytes:
    return json.dumps(
        manifest.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
    ).encode()


def scope(institution_id: UUID, recording_id: UUID, segment_id: UUID) -> bytes:
    return (
        b"neuroproctor/evidence/1\0" + institution_id.bytes + recording_id.bytes + segment_id.bytes
    )


class EvidenceSealer:
    def __init__(self, master_key: SecretBytes):
        key = master_key.get_secret_value()
        if len(key) != 32:
            raise ValueError("Evidence encryption requires a 32-byte operator key")
        self._aes = AESGCM(key)
        self._session_aes = AESGCM(
            HKDF(
                algorithm=hashes.SHA256(),
                length=32,
                salt=None,
                info=b"neuroproctor/recording-owner/key/1",
            ).derive(key)
        )
        self._mac = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=None,
            info=b"neuroproctor/evidence/manifest/1",
        ).derive(key)

    def wrap_session(self, session_id: str, institution_id: UUID, recording_id: UUID) -> bytes:
        if not 1 <= len(session_id) <= 256:
            raise ValueError("Recording owner session is invalid")
        nonce = secrets.token_bytes(12)
        aad = b"neuroproctor/recording-owner/1\0" + institution_id.bytes + recording_id.bytes
        return nonce + self._session_aes.encrypt(nonce, session_id.encode(), aad)

    def unwrap_session(self, value: bytes, institution_id: UUID, recording_id: UUID) -> str:
        if not 29 <= len(value) <= 1052:
            raise EvidenceIntegrityError("Recording owner authorization is unavailable")
        aad = b"neuroproctor/recording-owner/1\0" + institution_id.bytes + recording_id.bytes
        try:
            return self._session_aes.decrypt(value[:12], value[12:], aad).decode()
        except (InvalidTag, UnicodeDecodeError):
            raise EvidenceIntegrityError("Recording owner authorization is unavailable") from None

    def seal(
        self,
        payload: bytes,
        *,
        institution_id: UUID,
        recording_id: UUID,
        segment_id: UUID,
        source: Literal["camera", "microphone", "screen_share"],
        media_type: Literal["video/webm", "audio/webm"],
        start_ms: int,
        end_ms: int,
        captured_at: datetime,
    ) -> tuple[bytes, SegmentManifest, str]:
        if not 0 < len(payload) <= MAX_SEGMENT_BYTES or end_ms < start_ms:
            raise ValueError("Evidence segment is outside its bounded window")
        if captured_at.tzinfo is None:
            raise ValueError("Evidence capture time requires an explicit timezone")
        nonce = secrets.token_bytes(12)
        encrypted = self._aes.encrypt(
            nonce, payload, scope(institution_id, recording_id, segment_id)
        )
        manifest = SegmentManifest(
            institution_id=institution_id,
            recording_id=recording_id,
            segment_id=segment_id,
            source=source,
            media_type=media_type,
            start_ms=start_ms,
            end_ms=end_ms,
            captured_at=captured_at,
            bytes=len(payload),
            sha256=hashlib.sha256(payload).hexdigest(),
            ciphertext_sha256=hashlib.sha256(encrypted).hexdigest(),
            nonce=nonce.hex(),
        )
        return (
            encrypted,
            manifest,
            hmac.new(self._mac, canonical(manifest), hashlib.sha256).hexdigest(),
        )

    def verify_manifest(
        self, manifest: SegmentManifest, signature: str, institution_id: UUID, recording_id: UUID
    ) -> None:
        expected = hmac.new(self._mac, canonical(manifest), hashlib.sha256).hexdigest()
        if (
            len(signature) != 64
            or any(c not in "0123456789abcdef" for c in signature)
            or manifest.institution_id != institution_id
            or manifest.recording_id != recording_id
            or manifest.end_ms < manifest.start_ms
            or manifest.captured_at.tzinfo is None
            or not hmac.compare_digest(expected, signature)
        ):
            raise EvidenceIntegrityError("Evidence manifest is unavailable or invalid")

    def open(
        self,
        encrypted: bytes,
        manifest: SegmentManifest,
        signature: str,
        *,
        institution_id: UUID,
        recording_id: UUID,
    ) -> bytes:
        self.verify_manifest(manifest, signature, institution_id, recording_id)
        if len(encrypted) != manifest.bytes + 16 or not hmac.compare_digest(
            hashlib.sha256(encrypted).hexdigest(), manifest.ciphertext_sha256
        ):
            raise EvidenceIntegrityError("Evidence ciphertext integrity check failed")
        try:
            payload = self._aes.decrypt(
                bytes.fromhex(manifest.nonce),
                encrypted,
                scope(manifest.institution_id, manifest.recording_id, manifest.segment_id),
            )
        except InvalidTag:
            raise EvidenceIntegrityError("Evidence encryption authentication failed") from None
        if len(payload) != manifest.bytes or not hmac.compare_digest(
            hashlib.sha256(payload).hexdigest(), manifest.sha256
        ):
            raise EvidenceIntegrityError("Evidence content integrity check failed")
        return payload
