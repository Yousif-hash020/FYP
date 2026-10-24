"""Unit tests for Sandbox / Fake SIS/LMS provider and webhook verification."""

import hashlib
import hmac
import time
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.integrations.contracts import (
    IntegrationConfigView,
    ProviderType,
)
from neuroproctor.modules.integrations.sandbox_provider import SandboxSISProvider

CONFIG = IntegrationConfigView(
    id=uuid4(),
    institution_id=uuid4(),
    provider_type=ProviderType.SANDBOX,
    name="Academic Sandbox",
    base_url="https://sandbox.univ.edu",
    client_id="sandbox-client-001",
    is_active=True,
    grade_passback_enabled=False,
    sync_schedule_cron=None,
    created_at=datetime.now(UTC),
    updated_at=datetime.now(UTC),
)


@pytest.mark.anyio
async def test_sandbox_fetch_rosters_and_schedules() -> None:
    provider = SandboxSISProvider()
    rosters = await provider.fetch_rosters(CONFIG)
    assert len(rosters) >= 2
    assert rosters[0].course_code == "CS101"
    assert len(rosters[0].members) >= 3

    schedules = await provider.fetch_schedules(CONFIG)
    assert len(schedules) >= 2
    assert schedules[0].course_code == "CS101"
    assert schedules[0].end_at > schedules[0].start_at


@pytest.mark.anyio
async def test_sandbox_outage_simulation() -> None:
    provider = SandboxSISProvider(simulate_outage=True, outage_error_code=503)
    with pytest.raises(ApiError) as exc:
        await provider.fetch_rosters(CONFIG)
    assert exc.value.status_code == 503
    assert exc.value.code == "PROVIDER_OUTAGE"


def test_sandbox_webhook_signature_verification() -> None:
    provider = SandboxSISProvider()
    body = b'{"event":"roster.updated","course_id":"CS101"}'
    current_ts = str(int(time.time()))

    # Calculate valid signature
    valid_sig = hmac.new(
        key=CONFIG.client_id.encode("utf-8"),
        msg=f"{current_ts}.".encode("utf-8") + body,
        digestmod=hashlib.sha256,
    ).hexdigest()

    assert provider.validate_webhook(CONFIG, body, valid_sig, current_ts) is True

    # Invalid signature fails
    assert provider.validate_webhook(CONFIG, body, "bad-signature", current_ts) is False

    # Outdated timestamp (> 300s) fails replay protection
    old_ts = str(int(time.time()) - 305)
    old_sig = hmac.new(
        key=CONFIG.client_id.encode("utf-8"),
        msg=f"{old_ts}.".encode("utf-8") + body,
        digestmod=hashlib.sha256,
    ).hexdigest()
    assert provider.validate_webhook(CONFIG, body, old_sig, old_ts) is False
