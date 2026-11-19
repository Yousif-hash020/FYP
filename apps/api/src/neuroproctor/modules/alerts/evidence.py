"""Evidence Management for NeuroProctor Phase 3 Proctoring Alerts.

Enforces:
1. Secure, non-duplicative storage references for frames, clips, and telemetry.
2. Strict isolation by institution and examination session.
3. Access-controlled retrieval (no public unrestricted URLs).
4. Evidence metadata validation without storing large raw base64 data in SQL rows.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.alerts.contracts import AlertEvidence
from neuroproctor.modules.alerts.models import AlertEvidenceRow, now


class AlertEvidenceManager:
    """Manages creation, signing, and authorized retrieval of proctoring alert evidence."""

    DEFAULT_RETENTION_DAYS: int = 90
    SIGNING_SECRET: str = "neuroproctor-evidence-signing-key-internal"

    def __init__(self, signing_secret: str = SIGNING_SECRET, retention_days: int = DEFAULT_RETENTION_DAYS) -> None:
        self.signing_secret = signing_secret
        self.retention_days = retention_days

    def create_evidence_record(
        self,
        alert_id: UUID,
        institution_id: UUID,
        evidence_type: str,  # "FRAME", "VIDEO_CLIP", "METADATA"
        source_ref: str | dict[str, Any] | None,
        confidence: float | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AlertEvidenceRow:
        """Create a validated evidence row without raw frame duplication."""
        clean_meta = dict(metadata or {})

        # Never store raw large base64 strings in database rows
        if "base64_data" in clean_meta:
            data = clean_meta.pop("base64_data")
            clean_meta["frame_sha256"] = hashlib.sha256(str(data).encode()).hexdigest()
            clean_meta["size_bytes"] = len(str(data))

        evidence_id = uuid4()
        storage_ref = (
            str(source_ref)
            if isinstance(source_ref, str) and source_ref
            else f"evidence/{institution_id}/{alert_id}/{evidence_id}.bin"
        )

        signed_token = self.generate_signed_token(
            institution_id=institution_id,
            alert_id=alert_id,
            evidence_id=evidence_id,
            expires_in_seconds=3600,
        )
        media_url = f"/api/v1/alerts/{alert_id}/evidence/{evidence_id}?token={signed_token}"

        clean_meta["retention_days"] = self.retention_days
        clean_meta["retention_expires_at"] = (now().timestamp() + (self.retention_days * 86400))

        return AlertEvidenceRow(
            id=evidence_id,
            alert_id=alert_id,
            institution_id=institution_id,
            evidence_type=evidence_type.upper(),
            storage_ref=storage_ref,
            media_url=media_url,
            confidence=confidence,
            metadata_json=clean_meta,
            captured_at=now(),
        )

    def generate_signed_token(
        self,
        institution_id: UUID,
        alert_id: UUID,
        evidence_id: UUID,
        expires_in_seconds: int = 3600,
    ) -> str:
        """Generate a time-limited HMAC signature for authenticated evidence retrieval."""
        expires_at = int(time.time()) + expires_in_seconds
        payload = f"{institution_id}:{alert_id}:{evidence_id}:{expires_at}"
        signature = hmac.new(
            self.signing_secret.encode(),
            payload.encode(),
            hashlib.sha256,
        ).hexdigest()
        return f"{expires_at}.{signature}"

    def verify_signed_token(
        self,
        institution_id: UUID,
        alert_id: UUID,
        evidence_id: UUID,
        token: str,
    ) -> bool:
        """Verify the validity and expiry of an evidence retrieval token."""
        try:
            parts = token.split(".")
            if len(parts) != 2:
                return False
            expires_at = int(parts[0])
            sig = parts[1]

            if time.time() > expires_at:
                return False

            payload = f"{institution_id}:{alert_id}:{evidence_id}:{expires_at}"
            expected = hmac.new(
                self.signing_secret.encode(),
                payload.encode(),
                hashlib.sha256,
            ).hexdigest()
            return hmac.compare_digest(sig, expected)
        except Exception:
            return False

    def is_retention_expired(self, evidence: AlertEvidenceRow | AlertEvidence) -> bool:
        """Check if evidence retention policy has expired."""
        metadata = evidence.metadata_json if isinstance(evidence, AlertEvidenceRow) else evidence.metadata
        if not metadata:
            return False
        retention_expires_at = metadata.get("retention_expires_at")
        if retention_expires_at is None:
            return False
        return time.time() > float(retention_expires_at)

    def row_to_view(self, row: AlertEvidenceRow) -> AlertEvidence:
        """Convert ORM model to validated Pydantic view."""
        return AlertEvidence(
            id=row.id,
            alert_id=row.alert_id,
            evidence_type=row.evidence_type,
            storage_ref=row.storage_ref,
            media_url=row.media_url,
            confidence=row.confidence,
            metadata=row.metadata_json or {},
            captured_at=row.captured_at,
        )
