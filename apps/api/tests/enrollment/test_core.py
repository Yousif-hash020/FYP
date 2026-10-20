from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from pydantic import SecretBytes, ValidationError

from neuroproctor.modules.enrollment.contracts import (
    EnrollmentAuthority,
    EnrollmentChoiceRequest,
    EnrollmentNotice,
    EnrollmentWithdrawalRequest,
    enrollment_eligibility,
)
from neuroproctor.modules.enrollment.sealing import (
    TemplateBinding,
    TemplateSealer,
    TemplateUnavailable,
)

NOW = datetime(2026, 10, 20, 12, tzinfo=UTC)


def authority() -> EnrollmentAuthority:
    institution, student = uuid4(), uuid4()
    return EnrollmentAuthority(
        institution_id=institution,
        actor_user_id=student,
        student_user_id=student,
        student_institution_id=institution,
        authenticated=True,
        active_student=True,
        notice=EnrollmentNotice(
            schema_version="1",
            institution_id=institution,
            policy_version=2,
            notice_version=3,
            notice_sha256="a" * 64,
        ),
        processing_basis_approval_sha256="b" * 64,
        processing_basis_approved_until=NOW + timedelta(days=1),
        choice="BIOMETRIC",
        choice_policy_version=2,
        choice_notice_version=3,
        choice_expires_at=NOW + timedelta(hours=1),
    )


def revised(item: EnrollmentAuthority, **changes: Any) -> EnrollmentAuthority:
    values = item.model_dump()
    values.update(changes)
    return EnrollmentAuthority.model_validate(values)


def binding() -> TemplateBinding:
    return TemplateBinding(
        institution_id=uuid4(),
        student_user_id=uuid4(),
        reference_id=uuid4(),
        model_revision=uuid4(),
        policy_version=2,
        reference_version=1,
        expires_at=NOW + timedelta(hours=1),
    )


def test_public_contracts_are_metadata_only_and_cannot_assert_server_approval() -> None:
    choice = EnrollmentChoiceRequest(
        schema_version="1", policy_version=2, notice_version=3, choice="ASSISTED"
    )
    assert choice.choice == "ASSISTED"
    withdrawal = EnrollmentWithdrawalRequest(
        schema_version="1", reference_id=uuid4(), reference_version=1
    )
    assert withdrawal.reference_version == 1
    values = choice.model_dump()
    values["processing_basis_approved"] = True
    with pytest.raises(ValidationError):
        EnrollmentChoiceRequest.model_validate(values)
    values = choice.model_dump()
    values["raw_image"] = "forbidden"
    with pytest.raises(ValidationError):
        EnrollmentChoiceRequest.model_validate(values)


def test_active_student_must_own_both_student_and_tenant() -> None:
    current = authority()
    for changes in (
        {"authenticated": False},
        {"active_student": False},
        {"actor_user_id": uuid4()},
        {"student_institution_id": uuid4()},
    ):
        result = enrollment_eligibility(revised(current, **changes), now=NOW)
        assert result.reason == "OWNER_ACCESS_DENIED"
        assert not result.biometric_capture_eligible
        assert not result.assisted_alternative_available


def test_current_basis_notice_and_choice_are_required_without_blocking_assistance() -> None:
    current = authority()
    for changes, expected in (
        ({"processing_basis_approval_sha256": None}, "PROCESSING_BASIS_NOT_APPROVED"),
        ({"processing_basis_approved_until": NOW}, "PROCESSING_BASIS_NOT_APPROVED"),
        ({"choice": None}, "CURRENT_CHOICE_REQUIRED"),
        ({"choice_notice_version": 2}, "CURRENT_CHOICE_REQUIRED"),
        ({"choice_policy_version": 1}, "CURRENT_CHOICE_REQUIRED"),
        ({"choice_expires_at": NOW}, "CURRENT_CHOICE_REQUIRED"),
        ({"withdrawn_at": NOW}, "CHOICE_WITHDRAWN"),
    ):
        result = enrollment_eligibility(revised(current, **changes), now=NOW)
        assert result.reason == expected
        assert not result.biometric_capture_eligible and result.assisted_alternative_available


def test_assisted_alternative_does_not_require_biometric_consent_or_quality_model() -> None:
    for choice in ("ASSISTED", "DECLINED"):
        result = enrollment_eligibility(
            revised(
                authority(),
                choice=choice,
                processing_basis_approval_sha256=None,
                choice_expires_at=None,
            ),
            now=NOW,
        )
        assert result.reason == "ASSISTED_OR_DECLINED"
        assert result.assisted_alternative_available and not result.biometric_capture_eligible


def test_absent_model_and_runtime_never_produce_a_quality_result() -> None:
    current = authority()
    missing = enrollment_eligibility(current, now=NOW)
    assert missing.reason == "MODEL_NOT_CONFIGURED" and missing.quality == "NOT_ANALYZED"
    selected = revised(current, accepted_quality_model_revision=uuid4())
    assert enrollment_eligibility(selected, now=NOW).reason == "MODEL_RUNTIME_UNAVAILABLE"
    ready = enrollment_eligibility(revised(selected, quality_runtime_available=True), now=NOW)
    assert ready.reason == "QUALITY_CHECK_REQUIRED" and ready.quality == "NOT_ANALYZED"
    assert ready.biometric_capture_eligible and ready.assisted_alternative_available


def test_bounded_embedding_sealing_has_random_nonces_and_private_ciphertext() -> None:
    sealer, scope = TemplateSealer(SecretBytes(b"k" * 32)), binding()
    values = tuple(0.25 for _ in range(32))  # Synthetic vectors prove crypto only.
    first = sealer.seal(values, scope, now=NOW)
    second = sealer.seal(values, scope, now=NOW)
    assert first.nonce != second.nonce and first.ciphertext != second.ciphertext
    assert sealer.open(first, scope, now=NOW, active=True) == values
    assert "ciphertext=" not in repr(first) and "nonce=" not in repr(first)
    with pytest.raises(ValueError):
        sealer.seal((float("nan"),) * 32, scope, now=NOW)
    with pytest.raises(ValueError):
        sealer.seal((0.0,) * 2049, scope, now=NOW)
    with pytest.raises(ValueError):
        TemplateSealer(SecretBytes(b"short"))


def test_template_ciphertext_authenticates_all_scope_and_version_bindings() -> None:
    sealer, scope = TemplateSealer(SecretBytes(b"k" * 32)), binding()
    envelope = sealer.seal((0.5,) * 32, scope, now=NOW)
    for field, value in (
        ("institution_id", uuid4()),
        ("student_user_id", uuid4()),
        ("reference_id", uuid4()),
        ("model_revision", uuid4()),
        ("policy_version", 3),
        ("reference_version", 2),
        ("expires_at", NOW + timedelta(hours=2)),
    ):
        altered = scope.model_dump()
        altered[field] = value
        wrong = TemplateBinding.model_validate(altered)
        # Even replacing the stored metadata cannot authenticate the old ciphertext.
        with pytest.raises(TemplateUnavailable):
            sealer.open(replace(envelope, binding=wrong), wrong, now=NOW, active=True)
    corrupt = replace(
        envelope,
        ciphertext=envelope.ciphertext[:-1] + bytes([envelope.ciphertext[-1] ^ 1]),
    )
    with pytest.raises(TemplateUnavailable):
        sealer.open(corrupt, scope, now=NOW, active=True)
    with pytest.raises(TemplateUnavailable):
        TemplateSealer(SecretBytes(b"z" * 32)).open(envelope, scope, now=NOW, active=True)


def test_expired_or_withdrawn_template_cannot_be_opened_or_newly_sealed() -> None:
    sealer, scope = TemplateSealer(SecretBytes(b"k" * 32)), binding()
    envelope = sealer.seal((0.5,) * 32, scope, now=NOW)
    with pytest.raises(TemplateUnavailable):
        sealer.open(envelope, scope, now=scope.expires_at, active=True)
    with pytest.raises(TemplateUnavailable):
        sealer.open(envelope, scope, now=NOW, active=False)
    with pytest.raises(TemplateUnavailable):
        sealer.seal((0.5,) * 32, scope, now=scope.expires_at)
