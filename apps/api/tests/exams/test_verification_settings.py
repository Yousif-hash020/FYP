"""Owning verification settings remain opt-in metadata, never capture authority."""

from datetime import UTC, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from neuroproctor.modules.exams.models import (
    ExamCreate,
    MonitoringPolicy,
    PolicyWrite,
    VerificationSettings,
)

NOTICE = "Synthetic verification notice with an accessible supervised alternative."


def test_legacy_policy_disabled_settings_and_current_explicit_basis() -> None:
    legacy = MonitoringPolicy(coverage_notice="Synthetic existing monitoring notice")
    assert legacy.verification is None and legacy.supervised_alternative is True
    off = VerificationSettings(notice_text=NOTICE)
    assert off.enabled is False and off.basis_sha256 is None
    future = datetime.now(UTC) + timedelta(hours=1)
    settings = VerificationSettings(
        enabled=True,
        notice_text=NOTICE,
        basis_sha256="a" * 64,
        approved_until=future.astimezone(timezone(timedelta(hours=5))),
    )
    assert settings.approved_until == future
    assert settings.approved_until is not None and settings.approved_until.tzinfo is UTC
    assert (
        MonitoringPolicy(coverage_notice="Synthetic", verification=settings).verification
        == settings
    )
    with pytest.raises(ValidationError):
        settings.__setattr__("enabled", False)


def test_settings_reject_missing_expired_unaware_basis_bounds_and_extra_inputs() -> None:
    base: dict[str, object] = {
        "enabled": True,
        "notice_text": NOTICE,
        "basis_sha256": "a" * 64,
        "approved_until": datetime.now(UTC) + timedelta(hours=1),
    }
    for invalid in (
        {"basis_sha256": None},
        {"approved_until": None},
        {"approved_until": datetime.now(UTC).replace(tzinfo=None)},
        {"approved_until": 123},
        {"enabled": "true"},
        {"max_attempts": 4},
        {"cadence_seconds": 29},
        {"cooldown_seconds": 0},
        {"request_ttl_seconds": 61},
        {"embedding": [0.25] * 16},
    ):
        with pytest.raises(ValidationError):
            VerificationSettings.model_validate({**base, **invalid})
    with pytest.raises(ValidationError):
        MonitoringPolicy(coverage_notice="Synthetic", supervised_alternative=False)
    expired = VerificationSettings.model_validate(
        {
            **base,
            "approved_until": datetime.now(UTC) - timedelta(seconds=1),
        }
    )
    policy = MonitoringPolicy(coverage_notice="Synthetic", verification=expired)
    # Historical reads remain valid after natural expiry; new writes do not.
    assert MonitoringPolicy.model_validate_json(policy.model_dump_json()) == policy
    with pytest.raises(ValidationError):
        PolicyWrite(expected_revision=1, policy=policy)
    at = datetime.now(UTC)
    with pytest.raises(ValidationError):
        ExamCreate(
            title="Synthetic",
            course="SYN101",
            start_at=at,
            end_at=at + timedelta(hours=1),
            policy=policy,
        )
