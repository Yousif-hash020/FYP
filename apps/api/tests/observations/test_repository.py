"""Unit tests for observation repository logic and session validation."""

from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.observations.contracts import (
    BatchIngestRequest,
    BoundingBox,
    CreateSessionRequest,
    FrameObservation,
    HeadPoseObservation,
    PersonObservation,
)
from neuroproctor.modules.observations.ports import AttemptObservationAdmission
from neuroproctor.modules.observations.repository import ObservationRepository

DIGEST = "c" * 64
INSTITUTION_ID = uuid4()
ATTEMPT_ID = uuid4()
EXAM_ID = uuid4()
STUDENT_ID = uuid4()
ACTOR_ID = uuid4()
RECORDING_ID = uuid4()
SEGMENT_ID = uuid4()


def user_session() -> UserSession:
    return UserSession(
        session_id="obs_sess_test",
        csrf_token="csrf_test",  # noqa: S106 -- synthetic test value, never a credential
        issuer="https://auth.univ.edu",
        subject="sub_student",
        display_name="Test Student",
        email="student@univ.edu",
        authenticated_at=1700000000,
        expires_at=2000000000,
    )


def admission(status: str = "ACTIVE") -> AttemptObservationAdmission:
    return AttemptObservationAdmission(
        institution_id=INSTITUTION_ID,
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        student_id=STUDENT_ID,
        actor_id=ACTOR_ID,
        is_staff=False,
        status=status,
        camera_required=True,
    )


@pytest.mark.anyio
async def test_create_session_requires_ready_or_active() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.session = AsyncMock()
    access.transaction.return_value.__aenter__.return_value = tx

    attempts = AsyncMock()
    # Inactive attempt
    attempts.authorize.return_value = admission(status="SUBMITTED")

    repo = ObservationRepository(access, attempts)
    req = CreateSessionRequest(recording_id=RECORDING_ID, source="camera")

    with pytest.raises(
        ApiError, match="Observation session requires attempt in READY or ACTIVE state"
    ) as exc:
        await repo.create_session(user_session(), ATTEMPT_ID, req)
    assert exc.value.status_code == 409


@pytest.mark.anyio
async def test_create_session_success() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.session = AsyncMock()
    tx.session.add = MagicMock()
    tx.session.scalar.return_value = None  # No existing session
    access.transaction.return_value.__aenter__.return_value = tx

    attempts = AsyncMock()
    attempts.authorize.return_value = admission(status="ACTIVE")

    repo = ObservationRepository(access, attempts)
    req = CreateSessionRequest(recording_id=RECORDING_ID, source="camera")

    view = await repo.create_session(user_session(), ATTEMPT_ID, req)
    assert view.attempt_id == ATTEMPT_ID
    assert view.institution_id == INSTITUTION_ID
    assert view.recording_id == RECORDING_ID
    assert view.status == "ACTIVE"
    assert view.frame_count == 0
    tx.session.add.assert_called_once()


@pytest.mark.anyio
async def test_ingest_frames_rejects_non_monotonic_pts() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID

    session_row = MagicMock()
    session_row.worker_id = None
    session_row.institution_id = INSTITUTION_ID
    session_row.attempt_id = ATTEMPT_ID
    session_row.status = "ACTIVE"
    session_row.frame_count = 10
    session_row.last_pts = 5000  # Existing last_pts is 5000

    tx.session.get.return_value = session_row
    access.transaction.return_value.__aenter__.return_value = tx

    attempts = AsyncMock()
    attempts.authorize.return_value = admission(status="ACTIVE")

    repo = ObservationRepository(access, attempts)

    # Ingest frame with PTS 4500 (earlier than last_pts 5000)
    frame = FrameObservation(
        pts=4500,
        timebase_num=1,
        timebase_den=1000,
        frame_sha256=DIGEST,
        segment_id=SEGMENT_ID,
        person_count=0,
        uncertainty=1.0,
        status="NOT_ANALYZED",
    )
    req = BatchIngestRequest(session_id=uuid4(), frames=(frame,))

    with pytest.raises(ApiError, match="does not exceed session last_pts") as exc:
        await repo.ingest_frames(user_session(), ATTEMPT_ID, req)
    assert exc.value.status_code == 422


@pytest.mark.anyio
async def test_ingest_frames_success() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID

    session_row = MagicMock()
    session_row.worker_id = None
    session_row.id = uuid4()
    session_row.institution_id = INSTITUTION_ID
    session_row.attempt_id = ATTEMPT_ID
    session_row.status = "ACTIVE"
    session_row.frame_count = 5
    session_row.last_pts = 2000

    tx.session.get.return_value = session_row
    tx.session.add = MagicMock()
    access.transaction.return_value.__aenter__.return_value = tx

    attempts = AsyncMock()
    attempts.authorize.return_value = admission(status="ACTIVE")

    repo = ObservationRepository(access, attempts)

    f1 = FrameObservation(
        pts=2033,
        timebase_num=1,
        timebase_den=1000,
        frame_sha256=DIGEST,
        segment_id=SEGMENT_ID,
        person_count=1,
        persons=(
            PersonObservation(
                track_id=1,
                bbox=BoundingBox(ymin=0.1, xmin=0.2, ymax=0.8, xmax=0.8),
                confidence=0.95,
                is_primary=True,
            ),
        ),
        pose=HeadPoseObservation(yaw=0.0, pitch=0.0, roll=0.0, gaze="FORWARD", confidence=0.9),
        uncertainty=0.05,
        status="OBSERVED",
    )
    req = BatchIngestRequest(session_id=session_row.id, frames=(f1,))

    count, last_pts = await repo.ingest_frames(user_session(), ATTEMPT_ID, req)
    assert count == 1
    assert last_pts == 2033
    assert session_row.last_pts == 2033
    assert session_row.frame_count == 6
    tx.session.add.assert_called_once()


@pytest.mark.anyio
async def test_ingestion_rejects_attempt_that_ended_after_session_creation() -> None:
    access, attempts, tx = MagicMock(), AsyncMock(), AsyncMock()
    access.transaction.return_value.__aenter__.return_value = tx
    attempts.authorize.return_value = admission(status="SUBMITTED")
    frame = FrameObservation(
        pts=0,
        timebase_num=1,
        timebase_den=1000,
        frame_sha256=DIGEST,
        segment_id=SEGMENT_ID,
        person_count=0,
        uncertainty=1,
        status="NOT_ANALYZED",
    )
    repo = ObservationRepository(access, attempts)
    with pytest.raises(ApiError, match="no longer active") as error:
        await repo.ingest_frames(
            user_session(), ATTEMPT_ID, BatchIngestRequest(session_id=uuid4(), frames=(frame,))
        )
    assert error.value.status_code == 409
    tx.session.add.assert_not_called()
