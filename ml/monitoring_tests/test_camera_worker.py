"""Main webcam-only boundary, revocation, overload and buffer ownership checks."""

import asyncio
import time
from dataclasses import replace
from types import SimpleNamespace
from uuid import uuid4

import numpy as np
import pytest

from monitoring.pipeline import SessionKey, UnifiedInferenceService
from monitoring.worker import CameraFrame, CameraLease, WebcamWorker


def fixture_worker(authorize, publish):
    key = SessionKey(uuid4(), uuid4(), "student", uuid4())
    lease = CameraLease(key, "authorized-room", "authorized-camera", time.time() + 5)
    worker = WebcamWorker(
        lease, UnifiedInferenceService(), authorize, publish, sample_interval_seconds=0.1
    )
    frame = CameraFrame(
        "student",
        "authorized-camera",
        "camera",
        "video",
        np.zeros((32, 32, 3), np.uint8),
        0,
        1,
        1000,
        uuid4(),
    )
    return worker, frame


@pytest.mark.parametrize(
    "change",
    [
        {"source": "screen_share"},
        {"kind": "audio"},
        {"participant_id": "other-student"},
        {"track_id": "other-track"},
    ],
)
def test_non_camera_or_foreign_tracks_are_rejected_before_buffering(change):
    worker, frame = fixture_worker(None, None)
    with pytest.raises(PermissionError):
        worker.submit(replace(frame, **change))
    assert worker.queue.empty()


def test_queue_is_bounded_and_owns_a_copy_of_selected_frame():
    worker, frame = fixture_worker(None, None)
    assert worker.submit(frame)
    frame.rgb[:] = 255
    assert not worker.queue.get_nowait().rgb.any()
    assert not worker.submit(replace(frame, pts=1))
    assert worker.dropped_frames == 1


def test_revocation_after_inference_prevents_publication_and_cleans_session():
    async def scenario():
        calls = 0
        published = []

        async def authorize(_):
            nonlocal calls
            calls += 1
            return calls == 1

        async def publish(_, result):
            published.append(result)

        worker, frame = fixture_worker(authorize, publish)
        worker.submit(frame)
        await worker.run()
        assert worker.closed and worker.terminal
        assert published == []
        assert not worker.service.sessions

    asyncio.run(scenario())


@pytest.mark.parametrize("status,expected_errors", [(403, 0), (503, 1)])
def test_publish_revocation_race_terminates_without_hiding_runtime_failures(
    monkeypatch, status, expected_errors
):
    from datetime import UTC, datetime, timedelta

    from neuroproctor.common.errors import ApiError
    from pydantic import SecretStr

    from monitoring import application

    async def scenario():
        active = True
        released = False
        observed = []
        job = SimpleNamespace(
            scope=SimpleNamespace(
                institution_id=uuid4(),
                attempt_id=uuid4(),
                publisher_grant_id=uuid4(),
                room_id=uuid4(),
            ),
            observation_session_id=uuid4(),
            track_id="camera",
            expires_at=datetime.now(UTC) + timedelta(seconds=5),
            token=SecretStr("synthetic"),
        )

        async def authorize(_):
            return active

        async def publish(_, frame):
            nonlocal active
            active = False  # Commit revocation after the worker's last check.
            raise ApiError(
                "AUTHORIZATION_DENIED" if status == 403 else "UNAVAILABLE", "test", status
            )

        async def release(_):
            nonlocal released
            released = True

        async def receive(url, token, worker):
            worker.submit(
                CameraFrame(
                    str(job.scope.publisher_grant_id),
                    "camera",
                    "camera",
                    "video",
                    np.zeros((32, 32, 3), np.uint8),
                    0,
                    1,
                    1000,
                    uuid4(),
                )
            )
            await worker.run()
            observed.append(worker)

        monkeypatch.setattr(application, "receive_camera", receive)
        authority = SimpleNamespace(authorize=authorize, publish=publish, release=release)
        if expected_errors:
            with pytest.raises(RuntimeError, match="processing or publishing failures"):
                await application.run_camera_job("ws://127.0.0.1:7880", authority, job)
        else:
            await application.run_camera_job("ws://127.0.0.1:7880", authority, job)
        assert released and len(observed) == 1
        worker = observed[0]
        assert worker.closed and worker.terminal
        assert worker.errors == expected_errors and worker.published_frames == 0
        assert worker.queue.empty() and not worker.service.sessions

    asyncio.run(scenario())


def test_authorized_no_model_frame_publishes_honest_unknown_then_stops():
    async def scenario():
        async def authorize(_):
            return True

        published = []

        async def publish(_, result):
            published.append(result)
            worker.stop()

        worker, frame = fixture_worker(authorize, publish)
        worker.submit(frame)
        await worker.run()
        assert published[0].status == "NOT_ANALYZED"
        assert published[0].uncertainty == 1
        assert worker.published_frames == 1 and not worker.service.sessions

    asyncio.run(scenario())
