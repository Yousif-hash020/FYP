"""Unit tests for assigned-invigilator alert contracts and schemas."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from neuroproctor.modules.alerts.contracts import (
    AcknowledgeAlertRequest,
    AlertDeliveryEvent,
    AlertQuery,
    AlertSeverity,
    AlertStatus,
    AlertType,
    CreateAlertRequest,
    InvigilatorAlert,
)


def test_alert_enums() -> None:
    severities: set[AlertSeverity] = {"INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"}
    statuses: set[AlertStatus] = {"UNACKNOWLEDGED", "ACKNOWLEDGED", "DISMISSED"}
    types: set[AlertType] = {
        "TEMPORAL_SIGNAL",
        "INCIDENT_FLAG",
        "CONTINUITY_GAP",
        "MANUAL_PROCTOR_DISPATCH",
    }
    assert len(severities) == 5
    assert len(statuses) == 3
    assert len(types) == 4


def test_create_alert_request_validation() -> None:
    attempt_id = uuid4()
    req = CreateAlertRequest(
        attempt_id=attempt_id,
        alert_type="TEMPORAL_SIGNAL",
        severity="HIGH",
        title="Multiple persons observed",
        message="Visual detector observed 2 faces for 4.2 seconds.",
    )
    assert req.attempt_id == attempt_id
    assert req.alert_type == "TEMPORAL_SIGNAL"
    assert req.severity == "HIGH"
    assert req.requires_action is True
    assert req.payload == {}

    # Title too short
    with pytest.raises(ValidationError):
        CreateAlertRequest(
            attempt_id=attempt_id,
            alert_type="TEMPORAL_SIGNAL",
            title="ab",
            message="Valid message",
        )

    # Message too short
    with pytest.raises(ValidationError):
        CreateAlertRequest(
            attempt_id=attempt_id,
            alert_type="TEMPORAL_SIGNAL",
            title="Valid title",
            message="ab",
        )


def test_acknowledge_alert_request() -> None:
    req = AcknowledgeAlertRequest(dismiss=False, notes="Proctor acknowledged.")
    assert req.dismiss is False
    assert req.notes == "Proctor acknowledged."

    dismiss_req = AcknowledgeAlertRequest(dismiss=True)
    assert dismiss_req.dismiss is True
    assert dismiss_req.notes is None


def test_alert_query_defaults() -> None:
    query = AlertQuery(status="UNACKNOWLEDGED", severity="HIGH", limit=25)
    assert query.status == "UNACKNOWLEDGED"
    assert query.severity == "HIGH"
    assert query.limit == 25
    assert query.since is None


def test_invigilator_alert_serialization() -> None:
    alert_id = uuid4()
    inst_id = uuid4()
    exam_id = uuid4()
    attempt_id = uuid4()
    student_id = uuid4()
    now_dt = datetime.now(UTC)

    alert = InvigilatorAlert(
        id=alert_id,
        institution_id=inst_id,
        exam_id=exam_id,
        attempt_id=attempt_id,
        student_id=student_id,
        severity="HIGH",
        alert_type="CONTINUITY_GAP",
        title="Network stream paused",
        message="Client video stream lost continuity for 3.5 seconds.",
        source_id=None,
        payload={"gap_seconds": 3.5},
        status="UNACKNOWLEDGED",
        requires_action=False,
        created_at=now_dt,
    )
    assert alert.id == alert_id
    assert alert.status == "UNACKNOWLEDGED"
    assert alert.requires_action is False

    envelope = AlertDeliveryEvent(
        event_id=str(alert_id),
        event_type="alert",
        alert=alert,
    )
    assert envelope.event_id == str(alert_id)
    assert envelope.alert.id == alert_id
