from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from neuroproctor.modules.intelligence.contracts import (
    EvidenceCitation,
    GenerateSummaryRequest,
    QuestionAnsweringRequest,
    QuestionAnsweringResponse,
    SessionSummarySection,
    SessionSummaryView,
    SummaryGenerationMode,
)


def test_generate_summary_request_defaults() -> None:
    req = GenerateSummaryRequest()
    assert req.force_regenerate is False
    assert req.preferred_mode == SummaryGenerationMode.DETERMINISTIC_TEMPLATE

    req_custom = GenerateSummaryRequest(
        force_regenerate=True, preferred_mode=SummaryGenerationMode.MODEL_ASSISTED
    )
    assert req_custom.force_regenerate is True
    assert req_custom.preferred_mode == SummaryGenerationMode.MODEL_ASSISTED


def test_qa_request_bounds() -> None:
    # Valid
    req = QuestionAnsweringRequest(question="How many times was the candidate disconnected?")
    assert req.question == "How many times was the candidate disconnected?"

    # Too short (< 3)
    with pytest.raises(ValidationError):
        QuestionAnsweringRequest(question="Hi")

    # Too long (> 500)
    with pytest.raises(ValidationError):
        QuestionAnsweringRequest(question="A" * 501)


def test_session_summary_view_contract() -> None:
    now = datetime.now(UTC)
    view = SessionSummaryView(
        attempt_id=uuid4(),
        student_id=uuid4(),
        exam_id=uuid4(),
        generated_at=now,
        generation_mode=SummaryGenerationMode.DETERMINISTIC_TEMPLATE,
        cache_valid=True,
        cache_hash="d" * 64,
        time_in_exam_seconds=3600.0,
        connectivity_status="STABLE",
        continuity_gap_count=0,
        verification_status="VERIFIED",
        observed_incident_count=1,
        human_reviewed_incident_count=1,
        confirmed_anomaly_count=0,
        overturned_appeals_count=0,
        executive_summary="Candidate completed attempt cleanly.",
        sections=[
            SessionSummarySection(
                title="Exam Session Duration",
                content="Duration was 60 minutes.",
                citations=[
                    EvidenceCitation(
                        source_domain="ATTEMPTS",
                        record_id="att_1",
                        timestamp=now,
                        fact="Active duration 3600s",
                    )
                ],
            )
        ],
        unsupported_claims_rejected=0,
    )
    assert view.time_in_exam_seconds == 3600.0
    assert len(view.cache_hash) == 64
    assert len(view.sections) == 1
    assert "strictly from authenticated system logs" in view.distinction_disclaimer


def test_qa_response_confidence_bounds() -> None:
    now = datetime.now(UTC)
    resp = QuestionAnsweringResponse(
        attempt_id=uuid4(),
        question="Was candidate active?",
        answer="Yes, candidate was active.",
        is_supported=True,
        confidence=1.0,
        answered_at=now,
    )
    assert resp.confidence == 1.0

    with pytest.raises(ValidationError):
        QuestionAnsweringResponse(
            attempt_id=uuid4(),
            question="Question",
            answer="Answer",
            is_supported=True,
            confidence=1.5,  # Out of bounds > 1.0
            answered_at=now,
        )
