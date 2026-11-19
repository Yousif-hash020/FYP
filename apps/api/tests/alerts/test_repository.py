"""Unit tests for AlertRepository persistence, query filters, and acknowledgements."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.alerts.broadcaster import AlertBroadcaster
from neuroproctor.modules.alerts.contracts import (
    AcknowledgeAlertRequest,
    CreateAlertRequest,
)
from neuroproctor.modules.alerts.models import InvigilatorAlertRow
from neuroproctor.modules.alerts.ports import (
    AttemptAlertAdmission,
    ExamInvigilatorAdmission,
)
from neuroproctor.modules.alerts.repository import AlertRepository
from neuroproctor.modules.identity.models import UserSession

INSTITUTION_ID = uuid4()
EXAM_ID = uuid4()
ATTEMPT_ID = uuid4()
STUDENT_ID = uuid4()
ACTOR_ID = uuid4()
ALERT_ID = uuid4()


def user_session() -> UserSession:
    return UserSession(
        session_id="alerts_test_sess",
        csrf_token="csrf_alerts",  # noqa: S106 -- synthetic test value, never a credential
        issuer="https://auth.univ.edu",
        subject="sub_invigilator",
        display_name="Invigilator One",
        email="proctor@univ.edu",
        authenticated_at=1700000000,
        expires_at=2000000000,
    )


def exam_admission() -> ExamInvigilatorAdmission:
    return ExamInvigilatorAdmission(
        institution_id=INSTITUTION_ID,
        exam_id=EXAM_ID,
        actor_id=ACTOR_ID,
        is_assigned=True,
        is_admin=False,
    )


def attempt_admission(exam_id: UUID = EXAM_ID) -> AttemptAlertAdmission:
    return AttemptAlertAdmission(
        institution_id=INSTITUTION_ID,
        attempt_id=ATTEMPT_ID,
        exam_id=exam_id,
        student_id=STUDENT_ID,
        actor_id=ACTOR_ID,
        is_staff=True,
    )


@pytest.mark.anyio
async def test_create_alert_success() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = ACTOR_ID
    tx.session = AsyncMock()
    tx.session.add = MagicMock()
    access.transaction.return_value.__aenter__.return_value = tx

    exam_port = AsyncMock()
    attempt_port = AsyncMock()
    attempt_port.authorize_attempt.return_value = attempt_admission()

    broadcaster = MagicMock()
    broadcaster.is_cooldown_active.return_value = False
    broadcaster.publish = AsyncMock(return_value=1)

    repo = AlertRepository(access, exam_port, attempt_port, broadcaster)

    req = CreateAlertRequest(
        attempt_id=ATTEMPT_ID,
        alert_type="TEMPORAL_SIGNAL",
        severity="HIGH",
        title="Multiple persons detected",
        message="Visual detector observed 2 faces for 4.5 seconds.",
        payload={"confidence": 0.95},
    )

    alert = await repo.create_alert(user_session(), EXAM_ID, req)

    assert alert.attempt_id == ATTEMPT_ID
    assert alert.exam_id == EXAM_ID
    assert alert.severity == "HIGH"
    assert alert.status == "UNACKNOWLEDGED"
    assert alert.payload == {"confidence": 0.95}

    tx.session.add.assert_called_once()
    broadcaster.publish.assert_called_once()


@pytest.mark.anyio
async def test_create_alert_mismatched_exam_raises_error() -> None:
    access = MagicMock()
    tx = AsyncMock()
    access.transaction.return_value.__aenter__.return_value = tx

    exam_port = AsyncMock()
    attempt_port = AsyncMock()
    # Attempt belongs to a different exam
    attempt_port.authorize_attempt.return_value = attempt_admission(exam_id=uuid4())

    repo = AlertRepository(access, exam_port, attempt_port)

    req = CreateAlertRequest(
        attempt_id=ATTEMPT_ID,
        alert_type="TEMPORAL_SIGNAL",
        severity="MEDIUM",
        title="Valid title",
        message="Valid message",
    )

    with pytest.raises(ApiError) as exc_info:
        await repo.create_alert(user_session(), EXAM_ID, req)
    assert exc_info.value.code == "INVALID_ARGUMENT"
    assert exc_info.value.status_code == 400


@pytest.mark.anyio
async def test_acknowledge_alert_updates_status() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = ACTOR_ID
    tx.session = AsyncMock()
    access.transaction.return_value.__aenter__.return_value = tx

    row = InvigilatorAlertRow(
        id=ALERT_ID,
        institution_id=INSTITUTION_ID,
        exam_id=EXAM_ID,
        attempt_id=ATTEMPT_ID,
        student_id=STUDENT_ID,
        severity="HIGH",
        alert_type="TEMPORAL_SIGNAL",
        title="Test alert",
        message="Test alert message",
        source_id=None,
        payload={},
        status="UNACKNOWLEDGED",
        requires_action=True,
        created_at=datetime.now(UTC),
    )
    tx.session.get.return_value = row

    exam_port = AsyncMock()
    attempt_port = AsyncMock()
    exam_port.authorize_exam.return_value = exam_admission()

    repo = AlertRepository(access, exam_port, attempt_port)

    req = AcknowledgeAlertRequest(dismiss=False, notes="Acknowledged by invigilator")
    updated = await repo.acknowledge_alert(user_session(), ALERT_ID, req)

    assert updated.id == ALERT_ID
    assert updated.status == "ACKNOWLEDGED"
    assert updated.acknowledged_by == ACTOR_ID
    assert updated.acknowledged_at is not None


@pytest.mark.anyio
async def test_acknowledge_nonexistent_alert_raises_404() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.session = AsyncMock()
    tx.session.get.return_value = None
    access.transaction.return_value.__aenter__.return_value = tx

    exam_port = AsyncMock()
    attempt_port = AsyncMock()
    exam_port.authorize_exam.return_value = exam_admission()
    repo = AlertRepository(access, exam_port, attempt_port)
    with pytest.raises(ApiError) as exc_info:
        await repo.acknowledge_alert(user_session(), ALERT_ID, AcknowledgeAlertRequest())
    assert exc_info.value.status_code == 404


@pytest.mark.anyio
async def test_create_alert_non_staff_raises_403() -> None:
    access = MagicMock()
    tx = AsyncMock()
    access.transaction.return_value.__aenter__.return_value = tx

    exam_port = AsyncMock()
    attempt_port = AsyncMock()
    attempt_admission_non_staff = AttemptAlertAdmission(
        institution_id=INSTITUTION_ID,
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        student_id=STUDENT_ID,
        actor_id=STUDENT_ID,
        is_staff=False,
    )
    attempt_port.authorize_attempt.return_value = attempt_admission_non_staff

    repo = AlertRepository(access, exam_port, attempt_port)

    req = CreateAlertRequest(
        attempt_id=ATTEMPT_ID,
        alert_type="TEMPORAL_SIGNAL",
        severity="HIGH",
        title="Unauthorized student flag",
        message="Student attempted to dispatch alert directly.",
    )

    with pytest.raises(ApiError) as exc_info:
        await repo.create_alert(user_session(), EXAM_ID, req)
    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "AUTHORIZATION_DENIED"


@pytest.mark.anyio
async def test_stream_alerts_replays_and_terminates_on_disconnect() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.session = AsyncMock()
    access.transaction.return_value.__aenter__.return_value = tx

    exam_port = AsyncMock()
    attempt_port = AsyncMock()
    exam_port.authorize_exam.return_value = exam_admission()

    row = InvigilatorAlertRow(
        id=ALERT_ID,
        institution_id=INSTITUTION_ID,
        exam_id=EXAM_ID,
        attempt_id=ATTEMPT_ID,
        student_id=STUDENT_ID,
        severity="HIGH",
        alert_type="TEMPORAL_SIGNAL",
        title="Replay alert",
        message="Replay message",
        source_id=None,
        payload={},
        status="UNACKNOWLEDGED",
        requires_action=True,
        created_at=datetime.now(UTC),
    )
    scalars_mock = MagicMock()
    scalars_mock.all.return_value = [row]
    tx.session.scalars.return_value = scalars_mock

    broadcaster = AlertBroadcaster()
    repo = AlertRepository(access, exam_port, attempt_port, broadcaster)

    disconnected = False

    async def is_disconnected() -> bool:
        return disconnected

    events: list[str] = []
    stream = repo.stream_alerts(
        user_session(),
        EXAM_ID,
        since=datetime.now(UTC),
        is_disconnected=is_disconnected,
    )
    async for event in stream:
        events.append(event)
        disconnected = True

    assert len(events) == 1
    assert f"id: {ALERT_ID}" in events[0]
    assert "event: alert" in events[0]
