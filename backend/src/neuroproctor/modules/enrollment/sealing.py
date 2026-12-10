"""Private bounded embedding envelopes; no image input, model loader or identity claim."""

import hashlib
import hmac
import json
import math
import secrets
import struct
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal
from uuid import UUID

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, SecretBytes

MAX_DIMENSIONS = 2048


class TemplateUnavailable(ValueError):
    pass


class TemplateBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: Literal["1"] = "1"
    institution_id: UUID
    student_user_id: UUID
    reference_id: UUID
    model_revision: UUID
    policy_version: int = Field(strict=True, ge=1)
    reference_version: int = Field(strict=True, ge=1)
    expires_at: AwareDatetime


@dataclass(frozen=True)
class SealedTemplate:
    """Internal storage value; deliberately absent from public enrollment contracts."""

    binding: TemplateBinding
    nonce: bytes = field(repr=False)
    ciphertext: bytes = field(repr=False)


def _aad(binding: TemplateBinding) -> bytes:
    return (
        b"neuroproctor/enrollment/template/v1\0"
        + json.dumps(
            binding.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
        ).encode()
    )


def _current(binding: TemplateBinding, now: datetime) -> None:
    if now.tzinfo is None or now.utcoffset() is None or now >= binding.expires_at:
        raise TemplateUnavailable("Template is unavailable")


class TemplateSealer:
    def __init__(self, master_key: SecretBytes) -> None:
        key = master_key.get_secret_value()
        if len(key) != 32:
            raise ValueError("Template encryption requires a 32-byte operator key")
        self._aes = AESGCM(
            HKDF(
                algorithm=hashes.SHA256(),
                length=32,
                salt=None,
                info=b"neuroproctor/enrollment/template/key/v1",
            ).derive(key)
        )
        self._command_key = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=None,
            info=b"neuroproctor/enrollment/command/key/v1",
        ).derive(key)

    def command_fingerprint(self, value: bytes) -> str:
        """Private keyed receipt fingerprint; never persist a raw embedding hash."""
        return hmac.new(self._command_key, value, hashlib.sha256).hexdigest()

    def seal(
        self, values: tuple[float, ...], binding: TemplateBinding, *, now: datetime
    ) -> SealedTemplate:
        _current(binding, now)
        if (
            not isinstance(values, tuple)
            or not 16 <= len(values) <= MAX_DIMENSIONS
            or any(type(value) is not float or not math.isfinite(value) for value in values)
        ):
            raise ValueError("Template requires 16-2048 finite float dimensions")
        try:
            payload = struct.pack(f"!{len(values)}f", *values)
        except (OverflowError, struct.error):
            raise ValueError("Template values exceed float32 bounds") from None
        nonce = secrets.token_bytes(12)
        return SealedTemplate(binding, nonce, self._aes.encrypt(nonce, payload, _aad(binding)))

    def open(
        self,
        envelope: SealedTemplate,
        expected_binding: TemplateBinding,
        *,
        now: datetime,
        active: bool,
    ) -> tuple[float, ...]:
        """Caller must resolve current authority; active=False covers withdrawal/revocation.

        The enrollment repository supplies the separate current owning-port authorization check.
        """
        _current(expected_binding, now)
        if (
            active is not True
            or envelope.binding != expected_binding
            or len(envelope.nonce) != 12
            or not 16 * 4 + 16 <= len(envelope.ciphertext) <= MAX_DIMENSIONS * 4 + 16
            or (len(envelope.ciphertext) - 16) % 4
        ):
            raise TemplateUnavailable("Template is unavailable")
        try:
            payload = self._aes.decrypt(envelope.nonce, envelope.ciphertext, _aad(expected_binding))
        except InvalidTag:
            raise TemplateUnavailable("Template is unavailable") from None
        values = struct.unpack(f"!{len(payload) // 4}f", payload)
        if any(not math.isfinite(value) for value in values):
            raise TemplateUnavailable("Template is unavailable")
        return tuple(float(value) for value in values)
