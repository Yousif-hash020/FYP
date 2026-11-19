"""Unit and security tests for Alert Evidence Management and access authorization."""

import time
from uuid import uuid4

import pytest

from neuroproctor.modules.alerts.evidence import AlertEvidenceManager
from tests.alerts.fixtures import (
    INSTITUTION_A,
    INSTITUTION_B,
)


@pytest.fixture
def evidence_mgr() -> AlertEvidenceManager:
    return AlertEvidenceManager(signing_secret="test-secret-key-456", retention_days=60)


def test_evidence_creation_strips_base64_and_stores_hash(evidence_mgr: AlertEvidenceManager) -> None:
    alert_id = uuid4()
    raw_b64 = "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQEASABIAAD/2wBD..."

    row = evidence_mgr.create_evidence_record(
        alert_id=alert_id,
        institution_id=INSTITUTION_A,
        evidence_type="FRAME",
        source_ref="storage://evidence/frame1.jpg",
        confidence=0.94,
        metadata={"base64_data": raw_b64, "camera_id": "cam_front"},
    )

    # Must NOT store raw base64 data in metadata row
    assert "base64_data" not in row.metadata_json
    assert "frame_sha256" in row.metadata_json
    assert row.metadata_json["size_bytes"] == len(raw_b64)
    assert row.metadata_json["camera_id"] == "cam_front"
    assert row.evidence_type == "FRAME"
    assert row.confidence == 0.94
    assert row.storage_ref == "storage://evidence/frame1.jpg"
    assert row.media_url.startswith(f"/api/v1/alerts/{alert_id}/evidence/{row.id}?token=")


def test_signed_token_verification(evidence_mgr: AlertEvidenceManager) -> None:
    alert_id = uuid4()
    evidence_id = uuid4()

    token = evidence_mgr.generate_signed_token(
        institution_id=INSTITUTION_A,
        alert_id=alert_id,
        evidence_id=evidence_id,
        expires_in_seconds=60,
    )

    # Valid token succeeds
    is_valid = evidence_mgr.verify_signed_token(
        institution_id=INSTITUTION_A,
        alert_id=alert_id,
        evidence_id=evidence_id,
        token=token,
    )
    assert is_valid is True

    # Tampered institution fails
    is_valid_tenant_b = evidence_mgr.verify_signed_token(
        institution_id=INSTITUTION_B,
        alert_id=alert_id,
        evidence_id=evidence_id,
        token=token,
    )
    assert is_valid_tenant_b is False

    # Tampered alert_id fails
    is_valid_other_alert = evidence_mgr.verify_signed_token(
        institution_id=INSTITUTION_A,
        alert_id=uuid4(),
        evidence_id=evidence_id,
        token=token,
    )
    assert is_valid_other_alert is False


def test_expired_token_rejection(evidence_mgr: AlertEvidenceManager) -> None:
    alert_id = uuid4()
    evidence_id = uuid4()

    # Expired token (-10 seconds)
    token = evidence_mgr.generate_signed_token(
        institution_id=INSTITUTION_A,
        alert_id=alert_id,
        evidence_id=evidence_id,
        expires_in_seconds=-10,
    )

    is_valid = evidence_mgr.verify_signed_token(
        institution_id=INSTITUTION_A,
        alert_id=alert_id,
        evidence_id=evidence_id,
        token=token,
    )
    assert is_valid is False
