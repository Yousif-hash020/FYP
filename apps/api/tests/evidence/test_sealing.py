import secrets
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from pydantic import SecretBytes

from neuroproctor.modules.evidence.sealing import (
    EvidenceIntegrityError,
    EvidenceSealer,
    SegmentManifest,
)


def sample() -> tuple[EvidenceSealer, UUID, UUID, bytes, bytes, SegmentManifest, str]:
    sealer = EvidenceSealer(SecretBytes(secrets.token_bytes(32)))
    tenant, recording = uuid4(), uuid4()
    payload = b"synthetic evidence unit fixture; not an actual media recording"
    encrypted, manifest, signature = sealer.seal(
        payload,
        institution_id=tenant,
        recording_id=recording,
        segment_id=uuid4(),
        source="camera",
        media_type="video/webm",
        start_ms=0,
        end_ms=1000,
        captured_at=datetime.now(UTC),
    )
    return sealer, tenant, recording, payload, encrypted, manifest, signature


def test_authenticated_round_trip_contains_no_plaintext_at_rest() -> None:
    sealer, tenant, recording, payload, encrypted, manifest, signature = sample()
    assert payload not in encrypted
    assert (
        sealer.open(encrypted, manifest, signature, institution_id=tenant, recording_id=recording)
        == payload
    )


def test_recording_owner_session_is_encrypted_and_bound_to_tenant_and_job() -> None:
    sealer, tenant, recording, _, _, _, _ = sample()
    session = "synthetic-private-session"
    wrapped = sealer.wrap_session(session, tenant, recording)
    assert session.encode() not in wrapped
    assert sealer.unwrap_session(wrapped, tenant, recording) == session
    with pytest.raises(EvidenceIntegrityError):
        sealer.unwrap_session(wrapped, uuid4(), recording)
    with pytest.raises(EvidenceIntegrityError):
        sealer.unwrap_session(wrapped, tenant, uuid4())


@pytest.mark.parametrize("change", ["ciphertext", "manifest", "signature", "tenant"])
def test_tampered_or_foreign_evidence_fails_closed(change: str) -> None:
    sealer, tenant, recording, _, encrypted, manifest, signature = sample()
    if change == "ciphertext":
        encrypted = bytes([encrypted[0] ^ 1]) + encrypted[1:]
    if change == "manifest":
        manifest = manifest.model_copy(update={"start_ms": 50})
    if change == "signature":
        signature = "0" * 64
    if change == "tenant":
        tenant = uuid4()
    with pytest.raises(EvidenceIntegrityError):
        sealer.open(encrypted, manifest, signature, institution_id=tenant, recording_id=recording)
