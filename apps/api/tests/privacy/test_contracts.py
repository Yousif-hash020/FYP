from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from neuroproctor.modules.privacy.lifecycle import (
    compute_verification_hash,
    get_default_inventory,
)
from neuroproctor.modules.privacy.models import (
    DSRCreate,
    DSRProcessRequest,
    DSRStatus,
    DSRType,
    DataCategory,
    DestructionEntityType,
    DestructionMethod,
    LegalHoldCreate,
    LegalHoldTargetType,
    PrivacyPolicyCreate,
)


def test_data_inventory_default_classifications() -> None:
    inventory = get_default_inventory()
    assert inventory.vendor_isolation_verified is True
    assert inventory.non_biometric_alternative_supported is True
    categories = {item.category for item in inventory.classifications}
    assert DataCategory.BIOMETRIC_REFERENCE in categories
    assert DataCategory.BIOMETRIC_TELEMETRY in categories
    assert DataCategory.MEDIA_RECORDING in categories
    assert DataCategory.ATTEMPT_METADATA in categories
    assert DataCategory.STUDENT_IDENTIFIER in categories
    for item in inventory.classifications:
        assert item.third_party_sharing is False
        assert item.default_retention_days > 0


def test_privacy_policy_create_valid() -> None:
    policy = PrivacyPolicyCreate(
        name="Annual Institutional Examination Privacy Policy",
        retention_days_recording=45,
        retention_days_biometrics=60,
        retention_days_telemetry=120,
        retention_days_metadata=730,
        non_biometric_alternative_available=True,
        consent_notice_text="Defensible candidate examination notice compliant with privacy standards.",
    )
    assert policy.retention_days_recording == 45
    assert policy.non_biometric_alternative_available is True


def test_privacy_policy_create_invalid_retention() -> None:
    with pytest.raises(ValidationError):
        PrivacyPolicyCreate(
            name="Invalid Policy",
            retention_days_recording=0,  # ge=1 required
            consent_notice_text="Valid length notice text exceeding 20 chars.",
        )


def test_legal_hold_create_validation() -> None:
    hold = LegalHoldCreate(
        target_type=LegalHoldTargetType.ATTEMPT,
        target_id=uuid4(),
        case_reference="DISCIPLINARY-2026-09",
        reason="Academic integrity review pending counter-evidence evaluation.",
    )
    assert hold.target_type == LegalHoldTargetType.ATTEMPT
    assert hold.case_reference == "DISCIPLINARY-2026-09"

    with pytest.raises(ValidationError):
        LegalHoldCreate(
            target_type=LegalHoldTargetType.ATTEMPT,
            target_id=uuid4(),
            case_reference="X",  # too short
            reason="Short",
        )


def test_dsr_contracts_validation() -> None:
    sub_id = uuid4()
    dsr = DSRCreate(
        request_type=DSRType.ERASURE,
        subject_id=sub_id,
        details={"reason": "Graduated student request"},
    )
    assert dsr.request_type == DSRType.ERASURE
    assert dsr.subject_id == sub_id

    proc = DSRProcessRequest(action="approve")
    assert proc.action == "approve"

    proc_reject = DSRProcessRequest(action="reject", rejection_reason="Subject under legal inquiry")
    assert proc_reject.rejection_reason == "Subject under legal inquiry"

    with pytest.raises(ValidationError):
        DSRProcessRequest(action="invalid_action")


def test_destruction_verification_hash() -> None:
    inst_id = uuid4()
    entity_id = uuid4()
    fingerprint = "0" * 64
    now = datetime.now(UTC)

    hash1 = compute_verification_hash(
        inst_id, DestructionEntityType.MEDIA_RECORDING.value, entity_id, fingerprint, now
    )
    hash2 = compute_verification_hash(
        inst_id, DestructionEntityType.MEDIA_RECORDING.value, entity_id, fingerprint, now
    )
    assert len(hash1) == 64
    assert hash1 == hash2

    hash3 = compute_verification_hash(
        inst_id, DestructionEntityType.BIOMETRIC_REFERENCE.value, entity_id, fingerprint, now
    )
    assert hash1 != hash3
