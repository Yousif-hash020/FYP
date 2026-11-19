"""Unit tests for session intelligence repository and caching lifecycle."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.intelligence.contracts import (
    GenerateSummaryRequest,
)
from neuroproctor.modules.intelligence.models import SessionSummaryCacheRow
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
async def test_generate_summary_unauthorized_denied() -> None:
    repo, _, _, _, _ = build_repo(is_authorized=False)

    with pytest.raises(ApiError) as exc:
        await repo.generate_or_get_summary(user_session(), ATTEMPT_ID, GenerateSummaryRequest())
    assert exc.value.status_code == 403


@pytest.mark.anyio
async def test_generate_summary_not_found() -> None:
    repo, _, attempt_access, _, _ = build_repo(is_authorized=True)
    attempt_access.get_attempt_context.return_value = None

    with pytest.raises(ApiError) as exc:
        await repo.generate_or_get_summary(user_session(), ATTEMPT_ID, GenerateSummaryRequest())
    assert exc.value.status_code == 404


@pytest.mark.anyio
async def test_generate_summary_fresh_success() -> None:
    repo, tx, attempt_access, incident_access, appeals_access = build_repo(is_authorized=True)
    now = datetime.now(UTC)

    attempt_access.get_attempt_context.return_value = AttemptSessionContext(
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        student_id=STUDENT_ID,
        student_name="Candidate Alpha",
        attempt_status="SUBMITTED",
        started_at=now - timedelta(hours=1),
        ended_at=now,
        duration_seconds=3600.0,
    )
    attempt_access.get_continuity_facts.return_value = [
        ContinuityFact(
            stream_id=str(ATTEMPT_ID),
            event_type="DISCONNECTED",
            timestamp=now - timedelta(minutes=30),
            details={"reason": "network timeout"},
        )
    ]
    incident_access.get_incident_facts.return_value = [
        IncidentFact(
            incident_id=INCIDENT_ID,
            category="MULTIPLE_PERSONS",
            severity="HIGH",
            status="CONFIRMED_ANOMALY",
            confidence=0.91,
            timestamp=now - timedelta(minutes=35),
            details={},
        )
    ]
    appeals_access.get_decision_facts.return_value = [
        DecisionFact(
            incident_id=INCIDENT_ID,
            reviewer_id=PROCTOR_ID,
            decision="CONFIRM_ANOMALY",
            rationale="Second face entered frame and communicated answers.",
            decided_at=now - timedelta(minutes=15),
            legal_hold=True,
        )
    ]
    appeals_access.get_counterevidence_facts.return_value = []
    appeals_access.get_appeal_facts.return_value = [
        AppealFact(
            incident_id=INCIDENT_ID,
            appeal_id=uuid4(),
            status="OVERTURNED",
            grounds="Family member accidentally entered room with medicine.",
            supervisory_rationale=(
                "Overturned upon independent review; audio confirms brief medical intervention."
            ),
            decided_at=now - timedelta(minutes=5),
        )
    ]
    tx.session.scalar.return_value = None  # No existing cache

    view = await repo.generate_or_get_summary(user_session(), ATTEMPT_ID, GenerateSummaryRequest())

    assert view.attempt_id == ATTEMPT_ID
    assert view.time_in_exam_seconds == 3600.0
    assert view.continuity_gap_count == 1
    assert "INTERMITTENT" in view.connectivity_status
    assert view.observed_incident_count == 1
    assert view.human_reviewed_incident_count == 1
    assert view.confirmed_anomaly_count == 1
    assert view.overturned_appeals_count == 1
    assert len(view.sections) == 4
    assert len(view.cache_hash) == 64
    tx.session.add.assert_called_once()
    tx.session.flush.assert_called_once()


@pytest.mark.anyio
async def test_generate_summary_cache_hit() -> None:
    repo, tx, attempt_access, incident_access, appeals_access = build_repo(is_authorized=True)
    now = datetime.now(UTC)

    attempt_access.get_attempt_context.return_value = AttemptSessionContext(
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        student_id=STUDENT_ID,
        student_name="Candidate Alpha",
        attempt_status="SUBMITTED",
        started_at=now - timedelta(hours=1),
        ended_at=now,
        duration_seconds=3600.0,
    )
    attempt_access.get_continuity_facts.return_value = []
    incident_access.get_incident_facts.return_value = []
    appeals_access.get_decision_facts.return_value = []
    appeals_access.get_counterevidence_facts.return_value = []
    appeals_access.get_appeal_facts.return_value = []

    # First call generates and computes hash
    tx.session.scalar.return_value = None
    fresh_view = await repo.generate_or_get_summary(
        user_session(), ATTEMPT_ID, GenerateSummaryRequest()
    )

    # Mock existing cache with identical hash
    cached_row = SessionSummaryCacheRow(
        id=uuid4(),
        institution_id=INSTITUTION_ID,
        attempt_id=ATTEMPT_ID,
        generation_mode="DETERMINISTIC_TEMPLATE",
        cache_hash=fresh_view.cache_hash,
        summary_payload=fresh_view.model_dump(mode="json"),
        is_invalidated=False,
        created_at=now,
        updated_at=now,
    )
    tx.session.scalar.return_value = cached_row

    cached_view = await repo.generate_or_get_summary(
        user_session(), ATTEMPT_ID, GenerateSummaryRequest(force_regenerate=False)
    )
    assert cached_view.cache_hash == fresh_view.cache_hash
    assert cached_view.attempt_id == ATTEMPT_ID
