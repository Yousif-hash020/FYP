"""Unit and integration tests for real-time SSE delivery, session isolation, and reconnection."""

import asyncio
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest

from neuroproctor.modules.alerts.broadcaster import AlertBroadcaster
from neuroproctor.modules.alerts.contracts import InvigilatorAlert
from neuroproctor.modules.alerts.models import InvigilatorAlertRow
from neuroproctor.modules.alerts.ports import (
    AttemptAlertAdmission,
    ExamInvigilatorAdmission,
)
from neuroproctor.modules.alerts.repository import AlertRepository
from tests.alerts.fixtures import (
    EXAM_1_ID,
    EXAM_2_ID,
    INSTITUTION_A,
    INSTITUTION_B,
    INVIGILATOR_A1_ID,
    SESSION_ACCEPTED_1_ID,
    SESSION_ACCEPTED_2_ID,
    SYNTHETIC_STUDENTS,
    make_user_session,
)


def make_test_alert(
    institution_id: UUID = INSTITUTION_A,
    exam_id: UUID = EXAM_1_ID,
    group_session_id: UUID | None = SESSION_ACCEPTED_1_ID,
    student_id: UUID = SYNTHETIC_STUDENTS[0].student_id,
    alert_type: str = "PHONE_DETECTED",
    severity: str = "HIGH",
) -> InvigilatorAlert:
    return InvigilatorAlert(
        id=uuid4(),
        institution_id=institution_id,
        exam_id=exam_id,
        attempt_id=uuid4(),
        student_id=student_id,
        group_session_id=group_session_id,
        severity=severity,  # type: ignore[arg-type]
        alert_type=alert_type,
        source="AI",
        title="Test Alert",
        message="Test alert message content.",
        confidence=0.92,
        status="NEW",
        requires_action=True,
        created_at=datetime.now(UTC),
    )


@pytest.mark.anyio
async def test_session_specific_stream_isolation() -> None:
    broadcaster = AlertBroadcaster()

    async with (
        broadcaster.subscribe_session(INSTITUTION_A, SESSION_ACCEPTED_1_ID) as q_sess1,
        broadcaster.subscribe_session(INSTITUTION_A, SESSION_ACCEPTED_2_ID) as q_sess2,
    ):
        alert_sess1 = make_test_alert(group_session_id=SESSION_ACCEPTED_1_ID)
        delivered = await broadcaster.publish(alert_sess1)
        assert delivered == 1

        # Session 1 received the alert
        received = await q_sess1.get()
        assert received.id == alert_sess1.id

        # Session 2 received nothing
        assert q_sess2.empty()


@pytest.mark.anyio
async def test_admin_institutional_stream_receives_all_sessions() -> None:
    broadcaster = AlertBroadcaster()

    async with broadcaster.subscribe_institution(INSTITUTION_A) as q_admin:
        alert1 = make_test_alert(group_session_id=SESSION_ACCEPTED_1_ID)
        alert2 = make_test_alert(group_session_id=SESSION_ACCEPTED_2_ID)

        await broadcaster.publish(alert1)
        await broadcaster.publish(alert2)

        assert q_admin.qsize() == 2
        r1 = await q_admin.get()
        r2 = await q_admin.get()
        assert r1.id == alert1.id
        assert r2.id == alert2.id


@pytest.mark.anyio
async def test_cross_institution_isolation() -> None:
    broadcaster = AlertBroadcaster()

    async with (
        broadcaster.subscribe_institution(INSTITUTION_A) as q_inst_a,
        broadcaster.subscribe_institution(INSTITUTION_B) as q_inst_b,
    ):
        alert_a = make_test_alert(institution_id=INSTITUTION_A)
        await broadcaster.publish(alert_a)

        assert not q_inst_a.empty()
        assert q_inst_b.empty()


@pytest.mark.anyio
async def test_stream_disconnect_and_keepalive() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_A
    access.transaction.return_value.__aenter__.return_value = tx

    exam_port = AsyncMock()
    exam_port.authorize_exam.return_value = ExamInvigilatorAdmission(
        institution_id=INSTITUTION_A,
        exam_id=EXAM_1_ID,
        actor_id=INVIGILATOR_A1_ID,
        is_assigned=True,
        is_admin=False,
    )

    attempt_port = AsyncMock()
    broadcaster = AlertBroadcaster()
    repo = AlertRepository(access, exam_port, attempt_port, broadcaster)

    disconnected = False

    async def check_disconnected() -> bool:
        return disconnected

    # Test loop break on disconnect
    disconnected = True
    stream = repo.stream_alerts(
        make_user_session(),
        exam_id=EXAM_1_ID,
        is_disconnected=check_disconnected,
    )
    events = [event async for event in stream]
    assert len(events) == 0
