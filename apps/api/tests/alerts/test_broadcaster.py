"""Unit tests for AlertBroadcaster pub/sub bus and storm suppression."""

import asyncio
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from neuroproctor.modules.alerts.broadcaster import AlertBroadcaster
from neuroproctor.modules.alerts.contracts import AlertType, InvigilatorAlert

INSTITUTION_A = uuid4()
INSTITUTION_B = uuid4()
EXAM_1 = uuid4()
EXAM_2 = uuid4()


def make_alert(
    inst_id: UUID,
    exam_id: UUID,
    attempt_id: UUID,
    alert_type: AlertType = "TEMPORAL_SIGNAL",
) -> InvigilatorAlert:
    return InvigilatorAlert(
        id=uuid4(),
        institution_id=inst_id,
        exam_id=exam_id,
        attempt_id=attempt_id,
        student_id=uuid4(),
        severity="HIGH",
        alert_type=alert_type,
        title="Test alert",
        message="Test alert message",
        source_id=None,
        payload={},
        status="UNACKNOWLEDGED",
        requires_action=True,
        created_at=datetime.now(UTC),
    )


@pytest.mark.anyio
async def test_broadcaster_exam_and_tenant_isolation() -> None:
    broadcaster = AlertBroadcaster()
    attempt_id = uuid4()

    async with (
        broadcaster.subscribe(INSTITUTION_A, EXAM_1) as q1,
        broadcaster.subscribe(INSTITUTION_A, EXAM_2) as q2,
        broadcaster.subscribe(INSTITUTION_B, EXAM_1) as q3,
    ):
        # Publish to (INSTITUTION_A, EXAM_1)
        alert1 = make_alert(INSTITUTION_A, EXAM_1, attempt_id)
        delivered = await broadcaster.publish(alert1)
        assert delivered == 1

        # q1 received the alert
        received = await q1.get()
        assert received.id == alert1.id

        # q2 (different exam) and q3 (different institution) received nothing
        assert q2.empty()
        assert q3.empty()


@pytest.mark.anyio
async def test_broadcaster_surfaces_unexpected_delivery_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    broadcaster = AlertBroadcaster()
    async with broadcaster.subscribe(INSTITUTION_A, EXAM_1) as queue:

        def unavailable(alert: InvigilatorAlert) -> None:
            raise RuntimeError("Synthetic queue infrastructure failure")

        monkeypatch.setattr(queue, "put_nowait", unavailable)
        with pytest.raises(RuntimeError, match="Synthetic queue infrastructure failure"):
            await broadcaster.publish(make_alert(INSTITUTION_A, EXAM_1, uuid4()))


@pytest.mark.anyio
async def test_broadcaster_queue_saturation_drops_oldest() -> None:
    broadcaster = AlertBroadcaster(max_queue_size=3)
    attempt_id = uuid4()

    async with broadcaster.subscribe(INSTITUTION_A, EXAM_1) as q:
        # Publish 4 alerts
        alerts = [make_alert(INSTITUTION_A, EXAM_1, attempt_id) for _ in range(4)]
        for alert in alerts:
            await broadcaster.publish(alert)

        # Queue should hold only the latest 3 items (alerts[1], alerts[2], alerts[3])
        assert q.qsize() == 3
        first_out = await q.get()
        assert first_out.id == alerts[1].id
        second_out = await q.get()
        assert second_out.id == alerts[2].id
        third_out = await q.get()
        assert third_out.id == alerts[3].id


@pytest.mark.anyio
async def test_broadcaster_storm_cooldown() -> None:
    broadcaster = AlertBroadcaster(cooldown_seconds=0.2)
    attempt_id = uuid4()

    # Initial state: cooldown is not active
    assert not broadcaster.is_cooldown_active(attempt_id, "TEMPORAL_SIGNAL")

    # Record alert
    broadcaster.record_alert(attempt_id, "TEMPORAL_SIGNAL")

    # Immediately active
    assert broadcaster.is_cooldown_active(attempt_id, "TEMPORAL_SIGNAL")

    # Different alert type on same attempt is NOT in cooldown
    assert not broadcaster.is_cooldown_active(attempt_id, "CONTINUITY_GAP")

    # Wait for cooldown to expire
    await asyncio.sleep(0.25)
    assert not broadcaster.is_cooldown_active(attempt_id, "TEMPORAL_SIGNAL")
