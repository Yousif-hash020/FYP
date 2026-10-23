"""Unit tests for incident management contracts and data transfer objects."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from neuroproctor.modules.incidents.contracts import (
    AppendActionRequest,
    ChainVerificationResult,
    CreateIncidentRequest,
    IncidentActionView,
    IncidentQuery,
    IncidentView,
)


def test_create_incident_request_defaults_and_validation() -> None:
    req = CreateIncidentRequest(
        incident_type="PHONE_DETECTED",
        severity="HIGH",
        title="Unauthorized phone spotted",
        summary="Candidate was observed with a device near desk.",
        start_pts=1000,
        end_pts=2500,
    )
    assert req.incident_type == "PHONE_DETECTED"
    assert req.severity == "HIGH"
    assert req.title == "Unauthorized phone spotted"
    assert req.summary == "Candidate was observed with a device near desk."
    assert req.start_pts == 1000
    assert req.end_pts == 2500

    # Short title fails
    with pytest.raises(ValidationError):
        CreateIncidentRequest(
            incident_type="MULTIPLE_PERSONS",
            title="hi",
            summary="Candidate observed with multiple persons in view.",
        )

    # Short summary fails
    with pytest.raises(ValidationError):
        CreateIncidentRequest(
            incident_type="MULTIPLE_PERSONS",
            title="Multiple people",
            summary="short",
        )


def test_append_action_request_validation() -> None:
    req = AppendActionRequest(
        action_type="STATUS_CHANGE",
        to_status="UNDER_REVIEW",
        notes="Reviewer assigned to investigate artifact timestamps.",
    )
    assert req.action_type == "STATUS_CHANGE"
    assert req.to_status == "UNDER_REVIEW"
    assert req.notes == "Reviewer assigned to investigate artifact timestamps."

    # Empty notes rejected
    with pytest.raises(ValidationError):
        AppendActionRequest(
            action_type="ADD_NOTE",
            notes="",
        )


def test_incident_query_filters() -> None:
    query = IncidentQuery(
        status="DETECTED",
        severity="HIGH",
        incident_type="PERSISTENT_ABSENCE",
        legal_hold=True,
    )
    assert query.status == "DETECTED"
    assert query.severity == "HIGH"
    assert query.incident_type == "PERSISTENT_ABSENCE"
    assert query.legal_hold is True


def test_incident_view_serialization() -> None:
    incident_id = uuid4()
    inst_id = uuid4()
    attempt_id = uuid4()
    exam_id = uuid4()
    student_id = uuid4()
    action_id = uuid4()
    actor_id = uuid4()
    now_dt = datetime.now(UTC)

    action = IncidentActionView(
        id=action_id,
        institution_id=inst_id,
        incident_id=incident_id,
        actor_id=actor_id,
        action_type="CREATE",
        from_status=None,
        to_status="DETECTED",
        notes="Initial incident creation",
        prev_hash="0" * 64,
        event_sha256="a" * 64,
        created_at=now_dt,
    )

    view = IncidentView(
        id=incident_id,
        institution_id=inst_id,
        attempt_id=attempt_id,
        exam_id=exam_id,
        student_id=student_id,
        incident_type="STREAM_INTERRUPTION",
        severity="MEDIUM",
        status="DETECTED",
        legal_hold=False,
        title="Technical stream continuity gap",
        summary="Video stream temporarily paused due to client network reconnect.",
        start_pts=0,
        end_pts=5000,
        evidence_data={},
        assigned_reviewer_id=None,
        requires_human_review=True,
        created_at=now_dt,
        updated_at=now_dt,
        actions=(action,),
    )

    assert view.id == incident_id
    assert view.status == "DETECTED"
    assert view.requires_human_review is True
    assert len(view.actions) == 1
    assert view.actions[0].prev_hash == "0" * 64


def test_chain_verification_result() -> None:
    incident_id = uuid4()
    result = ChainVerificationResult(
        incident_id=incident_id,
        total_actions=3,
        is_valid=True,
        genesis_hash="0" * 64,
        head_hash="f" * 64,
        broken_at_action_id=None,
        details="Cryptographic chain of custody verified successfully (3 actions)",
    )
    assert result.is_valid is True
    assert result.total_actions == 3
    assert result.broken_at_action_id is None
