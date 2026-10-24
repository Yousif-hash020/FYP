"""Unit tests for human review, counterevidence, and appeals contracts."""

from uuid import uuid4

import pytest
from pydantic import ValidationError

from neuroproctor.modules.appeals.contracts import (
    AdjudicateAppealRequest,
    AppealRelief,
    AppealStatus,
    BenignCategory,
    ClaimIncidentRequest,
    CreateDecisionRequest,
    IncidentAppealView,
    ReviewDecisionType,
    ReviewDecisionView,
    StudentCounterevidenceView,
    SubmitAppealRequest,
    SubmitCounterevidenceRequest,
    SupervisoryVerdict,
)


def test_appeals_enums() -> None:
    decisions: set[ReviewDecisionType] = {
        "DISMISS",
        "FOLLOW_UP_REQUIRED",
        "CONFIRM_ANOMALY",
        "ESCALATE",
    }
    benign_cats: set[BenignCategory] = {
        "LIGHTING_ARTIFACT",
        "PERMITTED_MOVEMENT",
        "TECHNICAL_GLITCH",
        "EXTERNAL_NOISE",
        "EQUIPMENT_RECALIBRATION",
        "OTHER_BENIGN",
    }
    appeal_statuses: set[AppealStatus] = {
        "SUBMITTED",
        "IN_REVIEW",
        "UPHELD",
        "OVERTURNED",
        "MODIFIED",
    }
    reliefs: set[AppealRelief] = {"DISMISSAL", "RETEST", "PENALTY_WAIVER"}
    verdicts: set[SupervisoryVerdict] = {"UPHELD", "OVERTURNED", "MODIFIED"}

    assert len(decisions) == 4
    assert len(benign_cats) == 6
    assert len(appeal_statuses) == 5
    assert len(reliefs) == 3
    assert len(verdicts) == 3


def test_create_decision_request_validation() -> None:
    # Valid
    req = CreateDecisionRequest(
        decision="CONFIRM_ANOMALY",
        rationale="Candidate repeatedly consulted physical notes off-screen.",
        policy_version=2,
    )
    assert req.decision == "CONFIRM_ANOMALY"
    assert "repeatedly" in req.rationale
    assert req.policy_version == 2
    assert req.benign_category is None

    # Rationale too short (< 10 chars)
    with pytest.raises(ValidationError):
        CreateDecisionRequest(decision="DISMISS", rationale="Too short")

    # Invalid decision type
    with pytest.raises(ValidationError):
        CreateDecisionRequest.model_validate({"decision": "INVALID", "rationale": "Valid length rationale message"})


def test_submit_counterevidence_request_validation() -> None:
    # Valid
    req = SubmitCounterevidenceRequest(
        statement="The external sound was caused by campus maintenance workers outside the room.",
        attachments=[{"name": "maintenance_notice.pdf", "sha256": "a" * 64}],
    )
    assert len(req.attachments) == 1
    assert "maintenance" in req.statement

    # Statement too short (< 10 chars)
    with pytest.raises(ValidationError):
        SubmitCounterevidenceRequest(statement="Too short")


def test_submit_appeal_request_validation() -> None:
    # Valid
    req = SubmitAppealRequest(
        reason="The camera disconnect was caused by a building power surge, verified by IT logs.",
        requested_relief="DISMISSAL",
    )
    assert req.requested_relief == "DISMISSAL"
    assert "power surge" in req.reason

    # Reason too short (< 10 chars)
    with pytest.raises(ValidationError):
        SubmitAppealRequest(reason="Short")


def test_adjudicate_appeal_request_validation() -> None:
    # Valid
    req = AdjudicateAppealRequest(
        verdict="OVERTURNED",
        rationale="Supervisory inspection verified IT power logs; incident dismissed.",
    )
    assert req.verdict == "OVERTURNED"
    assert "power logs" in req.rationale

    # Rationale too short (< 10 chars)
    with pytest.raises(ValidationError):
        AdjudicateAppealRequest(verdict="UPHELD", rationale="Upheld.")


def test_appeal_and_decision_views() -> None:
    inst_id = uuid4()
    inc_id = uuid4()
    reviewer_id = uuid4()
    student_id = uuid4()

    dec_view = ReviewDecisionView(
        institution_id=inst_id,
        incident_id=inc_id,
        reviewer_id=reviewer_id,
        decision="DISMISS",
        rationale="Benign lighting flicker caused face detector confidence drop.",
        benign_category="LIGHTING_ARTIFACT",
    )
    assert dec_view.decision == "DISMISS"
    assert dec_view.benign_category == "LIGHTING_ARTIFACT"

    evidence_view = StudentCounterevidenceView(
        institution_id=inst_id,
        incident_id=inc_id,
        student_id=student_id,
        statement="Room lighting flickered momentarily due to overcast weather.",
    )
    assert evidence_view.student_id == student_id

    appeal_view = IncidentAppealView(
        institution_id=inst_id,
        incident_id=inc_id,
        student_id=student_id,
        reason="Lighting flicker was documented; appeal requests formal dismissal.",
        requested_relief="DISMISSAL",
    )
    assert appeal_view.status == "SUBMITTED"
    assert appeal_view.supervisory_verdict is None
