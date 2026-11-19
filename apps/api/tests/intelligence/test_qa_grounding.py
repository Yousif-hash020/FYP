"""Tests for evidence-grounded question answering and speculative question rejection."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.intelligence.contracts import QuestionAnsweringRequest
from neuroproctor.modules.intelligence.ports import (
    AppealFact,
    AttemptSessionContext,
    ContinuityFact,
    DecisionFact,
    IncidentFact,
)
from neuroproctor.modules.intelligence.repository import IntelligenceRepository

INSTITUTION_ID = uuid4()
PROCTOR_ID = uuid4()
STUDENT_ID = uuid4()
ATTEMPT_ID = uuid4()
EXAM_ID = uuid4()
INCIDENT_ID = uuid4()
APPEAL_ID = uuid4()


def user_session(actor_id: UUID = PROCTOR_ID) -> UserSession:
    return UserSession(
        session_id="test_session",
        csrf_token="test_csrf",  # noqa: S106 -- synthetic test value, never a credential
        issuer="https://auth.univ.edu",
        subject=str(actor_id),
        display_name="Test User",
        email="proctor@univ.edu",
        authenticated_at=1700000000,
        expires_at=2000000000,
    )


def build_repo(
    is_authorized: bool = True,
) -> tuple[IntelligenceRepository, AsyncMock, AsyncMock, AsyncMock, AsyncMock]:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = PROCTOR_ID
    tx.principal.role = "proctor"
    tx.assignments = []
    tx.session.add = MagicMock()
    tx.session.flush = AsyncMock()
    access.transaction.return_value.__aenter__.return_value = tx

    attempt_access = AsyncMock()
    attempt_access.is_actor_authorized.return_value = (
        is_authorized,
        "proctor" if is_authorized else "unauthorized",
    )

    incident_access = AsyncMock()
    appeals_access = AsyncMock()

    repo = IntelligenceRepository(access, attempt_access, incident_access, appeals_access)
    return repo, tx, attempt_access, incident_access, appeals_access


@pytest.mark.anyio
async def test_qa_unauthorized_denied() -> None:
    repo, _, _, _, _ = build_repo(is_authorized=False)

    with pytest.raises(ApiError) as exc:
        await repo.answer_question(
            user_session(), ATTEMPT_ID, QuestionAnsweringRequest(question="How long was the exam?")
        )
    assert exc.value.status_code == 403


@pytest.mark.anyio
async def test_qa_attempt_not_found() -> None:
    repo, _, attempt_access, _, _ = build_repo(is_authorized=True)
    attempt_access.get_attempt_context.return_value = None

    with pytest.raises(ApiError) as exc:
        await repo.answer_question(
            user_session(), ATTEMPT_ID, QuestionAnsweringRequest(question="How long was the exam?")
        )
    assert exc.value.status_code == 404


@pytest.mark.anyio
async def test_qa_grounded_duration_question() -> None:
    repo, tx, attempt_access, incident_access, appeals_access = build_repo(is_authorized=True)
    now = datetime.now(UTC)

    attempt_access.get_attempt_context.return_value = AttemptSessionContext(
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        student_id=STUDENT_ID,
        student_name="Jane Doe",
        attempt_status="COMPLETED",
        started_at=now - timedelta(minutes=45),
        ended_at=now,
        duration_seconds=2700.0,
    )
    attempt_access.get_continuity_facts.return_value = []
    incident_access.get_incident_facts.return_value = []
    appeals_access.get_decision_facts.return_value = []
    appeals_access.get_appeal_facts.return_value = []

    res = await repo.answer_question(
        user_session(),
        ATTEMPT_ID,
        QuestionAnsweringRequest(question="What was the duration of this attempt?"),
    )

    assert res.is_supported is True
    assert "45 minutes" in res.answer
    assert "2700.0s" in res.citations[0].fact
    assert res.citations[0].source_domain == "ATTEMPTS"
    assert res.citations[0].record_id == str(ATTEMPT_ID)
    assert res.confidence == 1.0
    tx.session.add.assert_called_once()
    tx.session.flush.assert_called_once()


@pytest.mark.anyio
async def test_qa_grounded_connectivity_with_and_without_gaps() -> None:
    repo, tx, attempt_access, incident_access, appeals_access = build_repo(is_authorized=True)
    now = datetime.now(UTC)

    attempt_access.get_attempt_context.return_value = AttemptSessionContext(
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        student_id=STUDENT_ID,
        student_name="Jane Doe",
        attempt_status="IN_PROGRESS",
        started_at=now - timedelta(minutes=20),
        ended_at=None,
        duration_seconds=1200.0,
    )
    incident_access.get_incident_facts.return_value = []
    appeals_access.get_decision_facts.return_value = []
    appeals_access.get_appeal_facts.return_value = []

    # Case 1: with disconnections
    attempt_access.get_continuity_facts.return_value = [
        ContinuityFact(
            stream_id="stream-video-01",
            event_type="DISCONNECTED",
            timestamp=now - timedelta(minutes=10),
            details={"reason": "packet drop"},
        )
    ]

    res = await repo.answer_question(
        user_session(),
        ATTEMPT_ID,
        QuestionAnsweringRequest(question="Were there any connection gaps or disconnect events?"),
    )
    assert res.is_supported is True
    assert "1 disconnection event" in res.answer
    assert len(res.citations) == 1
    assert res.citations[0].record_id == "stream-video-01"

    # Case 2: perfectly stable (0 disconnections)
    attempt_access.get_continuity_facts.return_value = []
    res_stable = await repo.answer_question(
        user_session(),
        ATTEMPT_ID,
        QuestionAnsweringRequest(question="Did the candidate experience any offline interrupt?"),
    )
    assert res_stable.is_supported is True
    assert "No disconnection events were logged" in res_stable.answer
    assert len(res_stable.citations) == 1


@pytest.mark.anyio
async def test_qa_grounded_incidents_and_flags() -> None:
    repo, tx, attempt_access, incident_access, appeals_access = build_repo(is_authorized=True)
    now = datetime.now(UTC)

    attempt_access.get_attempt_context.return_value = AttemptSessionContext(
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        student_id=STUDENT_ID,
        student_name="Jane Doe",
        attempt_status="SUBMITTED",
        started_at=now - timedelta(minutes=50),
        ended_at=now,
        duration_seconds=3000.0,
    )
    attempt_access.get_continuity_facts.return_value = []
    appeals_access.get_decision_facts.return_value = []
    appeals_access.get_appeal_facts.return_value = []

    # With incident
    incident_access.get_incident_facts.return_value = [
        IncidentFact(
            incident_id=INCIDENT_ID,
            category="SUSPICIOUS_GAZE",
            severity="MEDIUM",
            status="OPEN",
            confidence=0.88,
            timestamp=now - timedelta(minutes=25),
            details={},
        )
    ]

    res = await repo.answer_question(
        user_session(),
        ATTEMPT_ID,
        QuestionAnsweringRequest(question="Were there any suspicious flags or gaze anomalies?"),
    )
    assert res.is_supported is True
    assert "1 automated behavioral flag" in res.answer
    assert "SUSPICIOUS_GAZE" in res.answer
    assert res.citations[0].record_id == str(INCIDENT_ID)

    # Without incidents
    incident_access.get_incident_facts.return_value = []
    res_clean = await repo.answer_question(
        user_session(),
        ATTEMPT_ID,
        QuestionAnsweringRequest(question="Did candidate have any phone or cheat incidents?"),
    )
    assert res_clean.is_supported is True
    assert "No candidate behavioral incidents" in res_clean.answer


@pytest.mark.anyio
async def test_qa_grounded_decisions_and_appeals() -> None:
    repo, tx, attempt_access, incident_access, appeals_access = build_repo(is_authorized=True)
    now = datetime.now(UTC)

    attempt_access.get_attempt_context.return_value = AttemptSessionContext(
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        student_id=STUDENT_ID,
        student_name="Jane Doe",
        attempt_status="SUBMITTED",
        started_at=now - timedelta(minutes=50),
        ended_at=now,
        duration_seconds=3000.0,
    )
    attempt_access.get_continuity_facts.return_value = []
    incident_access.get_incident_facts.return_value = []

    appeals_access.get_decision_facts.return_value = [
        DecisionFact(
            incident_id=INCIDENT_ID,
            reviewer_id=PROCTOR_ID,
            decision="CONFIRM_ANOMALY",
            rationale="Candidate communicated with unauthorized individual.",
            decided_at=now - timedelta(minutes=15),
            legal_hold=True,
        )
    ]
    appeals_access.get_appeal_facts.return_value = [
        AppealFact(
            incident_id=INCIDENT_ID,
            appeal_id=APPEAL_ID,
            status="DISMISSED",
            grounds="No third party was present.",
            supervisory_rationale="Audio recording clearly proves third party conversation.",
            decided_at=now - timedelta(minutes=5),
        )
    ]

    res = await repo.answer_question(
        user_session(),
        ATTEMPT_ID,
        QuestionAnsweringRequest(question="What was the human review verdict and appeal decision?"),
    )
    assert res.is_supported is True
    assert "CONFIRM_ANOMALY" in res.answer
    assert "DISMISSED" in res.answer
    assert len(res.citations) == 2


@pytest.mark.anyio
async def test_qa_rejects_speculative_questions() -> None:
    repo, tx, attempt_access, incident_access, appeals_access = build_repo(is_authorized=True)
    now = datetime.now(UTC)

    attempt_access.get_attempt_context.return_value = AttemptSessionContext(
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        student_id=STUDENT_ID,
        student_name="Jane Doe",
        attempt_status="SUBMITTED",
        started_at=now - timedelta(minutes=50),
        ended_at=now,
        duration_seconds=3000.0,
    )
    attempt_access.get_continuity_facts.return_value = []
    incident_access.get_incident_facts.return_value = []
    appeals_access.get_decision_facts.return_value = []
    appeals_access.get_appeal_facts.return_value = []

    # Speculative query about mental intent or unrecorded external actions
    speculative_question = (
        "What was the candidate thinking while staring at the "
        "window, and did they have hidden notes outside the room?"
    )
    res = await repo.answer_question(
        user_session(), ATTEMPT_ID, QuestionAnsweringRequest(question=speculative_question)
    )

    assert res.is_supported is False
    assert res.confidence == 0.0
    assert "cannot answer this question because no authoritative system records exist" in res.answer
    assert res.unsupported_reason is not None
    assert "mental intent" in res.unsupported_reason
    assert len(res.citations) == 0

    # Ensure even rejected questions are immutably audited
    tx.session.add.assert_called_once()
    tx.session.flush.assert_called_once()
