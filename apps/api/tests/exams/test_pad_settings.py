"""PAD policy metadata stays distinct from camera and verification authority."""

from datetime import UTC, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from neuroproctor.modules.exams.models import ExamCreate, MonitoringPolicy, PadSettings, PolicyWrite

NOTICE = "Synthetic PAD metadata notice with an accessible assisted alternative."


def test_pad_is_separate_opt_in_and_normalizes_explicit_current_basis() -> None:
    legacy = MonitoringPolicy(coverage_notice="Synthetic monitoring notice")
    assert legacy.presentation_attack is None
    assert legacy.verification is None
    assert PadSettings(notice_text=NOTICE).enabled is False
    future = datetime.now(UTC) + timedelta(hours=1)
    settings = PadSettings(
        enabled=True,
        notice_text=NOTICE,
        basis_sha256="b" * 64,
        approved_until=future.astimezone(timezone(timedelta(hours=5))),
    )
    assert settings.approved_until == future
    assert settings.approved_until is not None and settings.approved_until.tzinfo is UTC
    policy = MonitoringPolicy(coverage_notice="Synthetic", presentation_attack=settings)
    assert policy.camera_required is True and policy.verification is None
    assert PolicyWrite(expected_revision=1, policy=policy).policy == policy
    with pytest.raises(ValidationError):
        settings.__setattr__("enabled", False)


def test_pad_input_bounds_and_expired_historical_read_without_new_enabled_write() -> None:
    base: dict[str, object] = {
        "enabled": True,
        "notice_text": NOTICE,
        "basis_sha256": "b" * 64,
        "approved_until": datetime.now(UTC) + timedelta(hours=1),
    }
    for invalid in (
        {"basis_sha256": None},
        {"basis_sha256": "B" * 64},
        {"approved_until": None},
        {"approved_until": datetime.now(UTC).replace(tzinfo=None)},
        {"approved_until": 123},
        {"enabled": "true"},
        {"notice_text": "too short"},
        {"notice_text": NOTICE + "\n" + NOTICE},
        {"challenge": True},
        {"spoof_score": 0.1},
    ):
        with pytest.raises(ValidationError):
            PadSettings.model_validate({**base, **invalid})
    expired = PadSettings.model_validate(
        {**base, "approved_until": datetime.now(UTC) - timedelta(seconds=1)}
    )
    policy = MonitoringPolicy(coverage_notice="Synthetic", presentation_attack=expired)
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
    disabled = policy.model_copy(
        update={"presentation_attack": expired.model_copy(update={"enabled": False})}
    )
    assert PolicyWrite(expected_revision=1, policy=disabled).policy == disabled
