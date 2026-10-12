from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from neuroproctor.modules.attempts.models import LiveRequest, LiveRequestBody
from neuroproctor.modules.exams.models import MonitoringPolicy


def test_live_requests_default_disabled_and_requires_explicit_boolean() -> None:
    assert not MonitoringPolicy(coverage_notice="Synthetic notice").live_requests_allowed
    with pytest.raises(ValidationError):
        MonitoringPolicy(coverage_notice="Synthetic notice", live_requests_allowed="true")  # type: ignore[arg-type]


@pytest.mark.parametrize("message", ["", " " * 10, "\x00", "a" * 501])
def test_live_request_rejects_empty_control_and_oversized_messages(message: str) -> None:
    with pytest.raises(ValidationError):
        LiveRequestBody(command_id=uuid4(), kind="message", message=message)


def test_reverification_request_does_not_attest_identity() -> None:
    at = datetime.now(UTC)
    result = LiveRequest(
        id=uuid4(),
        attempt_id=uuid4(),
        kind="reverification",
        message="Request supervised review",
        policy_version=1,
        created_at=at,
        expires_at=at + timedelta(minutes=5),
        acknowledged_at=at,
    )
    assert result.identity_verification == "NOT_PERFORMED"
