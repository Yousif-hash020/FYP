"""Private dispatch capacity, lifecycle, admission denial and safe failures."""

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from neuroproctor.common.config import Settings
from neuroproctor.common.errors import ApiError
from neuroproctor.main import create_app
from neuroproctor.modules.evidence.models import Recording
from neuroproctor.modules.observations.camera_authority import CameraAuthority, CameraJob
from neuroproctor.modules.observations.dispatch import CameraDispatcher
from tests.observations.test_repository import user_session


def recording() -> Recording:
    now = datetime.now(UTC)
    return Recording(
        id=uuid4(),
        attempt_id=uuid4(),
        exam_id=uuid4(),
        source="camera",
        state="REQUESTED",
        revision=1,
        policy_version=1,
        created_at=now,
        started_at=None,
        ended_at=None,
        deadline=now + timedelta(seconds=20),
        retention_until=now + timedelta(days=1),
        legal_hold=False,
        duration_seconds=20,
        error_code=None,
        segment_count=0,
    )


@pytest.mark.anyio
async def test_dispatch_deduplicates_bounds_capacity_and_releases_on_stop() -> None:
    authority = AsyncMock(spec=CameraAuthority)
    entered = asyncio.Event()

    async def receive(url: str, owner: CameraAuthority, job: CameraJob) -> object:
        entered.set()
        await asyncio.Event().wait()
        return None

    dispatcher = CameraDispatcher(authority, "ws://127.0.0.1:7880", receive)
    current, first, second = user_session(), recording(), recording()
    try:
        assert await dispatcher.start(current, first)
        await asyncio.wait_for(entered.wait(), 1)
        assert await dispatcher.start(current, first)
        assert await dispatcher.start(current, second)
        assert not await dispatcher.start(current, recording())
        assert len(dispatcher.tasks) == 2 and dispatcher.rejected_jobs == 1
        await dispatcher.stop(first.id)
        assert first.id not in dispatcher.tasks
        authority.release.assert_awaited()
    finally:
        await dispatcher.close()
    assert not dispatcher.tasks
    assert not await dispatcher.start(current, recording())


@pytest.mark.anyio
async def test_cancel_before_first_step_leaves_no_capacity_reservation() -> None:
    authority = AsyncMock(spec=CameraAuthority)
    runner = AsyncMock()
    dispatcher = CameraDispatcher(authority, "ws://127.0.0.1:7880", runner)
    row = recording()
    assert await dispatcher.start(user_session(), row)
    await dispatcher.stop(row.id)
    assert not dispatcher.tasks
    authority.issue_for_recording.assert_not_awaited()
    runner.assert_not_awaited()
    await dispatcher.close()


@pytest.mark.anyio
@pytest.mark.parametrize("denied", [True, False])
async def test_denials_and_runtime_faults_are_distinct_and_do_not_disclose_secrets(
    denied: bool, caplog: pytest.LogCaptureFixture
) -> None:
    authority = AsyncMock(spec=CameraAuthority)
    runner = AsyncMock(side_effect=RuntimeError("synthetic-private-value"))
    if denied:
        authority.issue_for_recording.side_effect = ApiError("CAMERA_SCOPE_DENIED", "private", 403)
    dispatcher = CameraDispatcher(authority, "ws://127.0.0.1:7880", runner)
    await dispatcher.start(user_session(), recording())
    await asyncio.gather(*dispatcher.tasks.values())
    assert not dispatcher.tasks
    assert (dispatcher.rejected_jobs, dispatcher.failed_jobs) == ((1, 0) if denied else (0, 1))
    assert "synthetic-private-value" not in caplog.text
    if denied:
        runner.assert_not_awaited()
    else:
        authority.release.assert_awaited_once()
    await dispatcher.close()


@pytest.mark.anyio
async def test_screen_or_terminal_recording_never_opens_camera_job() -> None:
    authority, runner = AsyncMock(spec=CameraAuthority), AsyncMock()
    dispatcher = CameraDispatcher(authority, "ws://127.0.0.1:7880", runner)
    row = recording()
    assert not await dispatcher.start(
        user_session(), row.model_copy(update={"source": "screen_share"})
    )
    assert not await dispatcher.start(user_session(), row.model_copy(update={"state": "COMPLETE"}))
    authority.issue_for_recording.assert_not_awaited()
    assert not dispatcher.tasks
    await dispatcher.close()


def test_optional_native_runtime_fails_closed_without_recording_configuration() -> None:
    with pytest.raises(ValueError, match="Camera dispatch requires"):
        create_app(Settings(_env_file=None, environment="test"), camera_job_runner=AsyncMock())
