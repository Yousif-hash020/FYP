"""Unit tests for IncidentRepository lifecycle and chain of custody logic."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.incidents.contracts import (
    AppendActionRequest,
    CreateIncidentRequest,
)
from neuroproctor.modules.incidents.models import IncidentActionRow, IncidentRow
from neuroproctor.modules.incidents.ports import AttemptIncidentAdmission
from neuroproctor.modules.incidents.repository import (
    GENESIS_PREV_HASH,
    IncidentRepository,
    compute_event_hash,
)

INSTITUTION_ID = uuid4()
ATTEMPT_ID = uuid4()
EXAM_ID = uuid4()
STUDENT_ID = uuid4()
ACTOR_ID = uuid4()
INCIDENT_ID = uuid4()


def user_session(is_staff: bool = True) -> UserSession:
    return UserSession(
        session_id="incident_sess_test",
        csrf_token="csrf_incident",  # noqa: S106 -- synthetic test value, never a credential
        issuer="https://auth.univ.edu",
        subject="sub_staff" if is_staff else "sub_student",
        display_name="Test Staff" if is_staff else "Test Student",
        email="staff@univ.edu" if is_staff else "student@univ.edu",
        authenticated_at=1700000000,
        expires_at=2000000000,
    )


def attempt_admission(is_staff: bool = True) -> AttemptIncidentAdmission:
    return AttemptIncidentAdmission(
        institution_id=INSTITUTION_ID,
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        student_id=STUDENT_ID,
        actor_id=ACTOR_ID,
        is_staff=is_staff,
    )


@pytest.mark.anyio
async def test_create_incident_success() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.principal_id = ACTOR_ID
    tx.session = AsyncMock()
    tx.session.add = MagicMock()
    access.transaction.return_value.__aenter__.return_value = tx

    attempts = AsyncMock()
    attempts.authorize.return_value = attempt_admission(is_staff=True)

    repo = IncidentRepository(access, attempts)

    req = CreateIncidentRequest(
        incident_type="PHONE_DETECTED",
        severity="HIGH",
        title="Candidate device detected",
        summary="Candidate was seen handling an unapproved device.",
    )

    result = await repo.create_incident(user_session(is_staff=True), ATTEMPT_ID, req)

    assert result.attempt_id == ATTEMPT_ID
    assert result.exam_id == EXAM_ID
    assert result.student_id == STUDENT_ID
    assert result.incident_type == "PHONE_DETECTED"
    assert result.severity == "HIGH"
    assert result.status == "DETECTED"
    assert result.legal_hold is False
    assert result.requires_human_review is True
    assert len(result.actions) == 1

    initial_action = result.actions[0]
    assert initial_action.action_type == "CREATE"
    assert initial_action.prev_hash == GENESIS_PREV_HASH
    assert len(initial_action.event_sha256) == 64

    # Verify session added both incident row and action row
    assert tx.session.add.call_count == 2


@pytest.mark.anyio
async def test_create_incident_non_staff_forbidden() -> None:
    access = MagicMock()
    tx = AsyncMock()
    access.transaction.return_value.__aenter__.return_value = tx

    attempts = AsyncMock()
    attempts.authorize.side_effect = ApiError("FORBIDDEN", "Only staff may create incidents", 403)

    repo = IncidentRepository(access, attempts)

    req = CreateIncidentRequest(
        incident_type="MANUAL_PROCTOR_FLAG",
        severity="LOW",
        title="Student trying to self-flag",
        summary="Unauthorized attempt to flag student proctor session.",
    )

    with pytest.raises(ApiError) as exc_info:
        await repo.create_incident(user_session(is_staff=False), ATTEMPT_ID, req)
    assert exc_info.value.status_code == 403


@pytest.mark.anyio
async def test_append_action_advances_status_and_chains_hash() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.principal_id = ACTOR_ID
    tx.session = AsyncMock()
    tx.session.add = MagicMock()
    access.transaction.return_value.__aenter__.return_value = tx

    attempts = AsyncMock()
    attempts.authorize.return_value = attempt_admission(is_staff=True)

    t0 = datetime.now(UTC)
    h0 = compute_event_hash(
        GENESIS_PREV_HASH,
        INCIDENT_ID,
        "CREATE",
        ACTOR_ID,
        t0,
        "Incident opened: Background movement",
    )

    incident_row = IncidentRow(
        id=INCIDENT_ID,
        institution_id=INSTITUTION_ID,
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        student_id=STUDENT_ID,
        incident_type="MULTIPLE_PERSONS",
        severity="MEDIUM",
        status="DETECTED",
        legal_hold=False,
        title="Background movement",
        summary="Suspicious background movement observed.",
        start_pts=None,
        end_pts=None,
        evidence_data={},
        assigned_reviewer_id=ACTOR_ID,
        created_at=t0,
        updated_at=t0,
    )

    action0 = IncidentActionRow(
        id=uuid4(),
        institution_id=INSTITUTION_ID,
        incident_id=INCIDENT_ID,
        actor_id=ACTOR_ID,
        action_type="CREATE",
        from_status=None,
        to_status="DETECTED",
        notes="Incident opened: Background movement",
        prev_hash=GENESIS_PREV_HASH,
        event_sha256=h0,
        created_at=t0,
    )

    tx.session.get.return_value = incident_row
    tx.session.scalar.return_value = action0

    new_action_row = IncidentActionRow(
        id=uuid4(),
        institution_id=INSTITUTION_ID,
        incident_id=INCIDENT_ID,
        actor_id=ACTOR_ID,
        action_type="STATUS_CHANGE",
        from_status="DETECTED",
        to_status="UNDER_REVIEW",
        notes="Invigilator began manual inspection of camera feed.",
        prev_hash=h0,
        event_sha256=compute_event_hash(
            h0,
            INCIDENT_ID,
            "STATUS_CHANGE",
            ACTOR_ID,
            t0,
            "Invigilator began manual inspection of camera feed.",
        ),
        created_at=t0,
    )

    scalars_mock = MagicMock()
    scalars_mock.all.return_value = [action0, new_action_row]
    tx.session.scalars.return_value = scalars_mock

    repo = IncidentRepository(access, attempts)

    append_req = AppendActionRequest(
        action_type="STATUS_CHANGE",
        to_status="UNDER_REVIEW",
        notes="Invigilator began manual inspection of camera feed.",
    )

    res = await repo.append_action(user_session(is_staff=True), INCIDENT_ID, append_req)

    assert res.id == INCIDENT_ID
    assert res.status == "UNDER_REVIEW"
    assert len(res.actions) == 2
    assert res.actions[1].prev_hash == h0


@pytest.mark.anyio
async def test_verify_chain_detects_tamper() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.principal_id = ACTOR_ID
    tx.session = AsyncMock()
    access.transaction.return_value.__aenter__.return_value = tx

    attempts = AsyncMock()
    attempts.authorize.return_value = attempt_admission(is_staff=True)

    t0 = datetime.now(UTC)
    incident_row = IncidentRow(
        id=INCIDENT_ID,
        institution_id=INSTITUTION_ID,
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        student_id=STUDENT_ID,
        incident_type="MULTIPLE_PERSONS",
        severity="MEDIUM",
        status="DETECTED",
        legal_hold=False,
        title="Test incident",
        summary="Test incident for tamper verification.",
        start_pts=None,
        end_pts=None,
        evidence_data={},
        assigned_reviewer_id=ACTOR_ID,
        created_at=t0,
        updated_at=t0,
    )
    tx.session.get.return_value = incident_row

    action_id = uuid4()
    action0 = IncidentActionRow(
        id=action_id,
        institution_id=INSTITUTION_ID,
        incident_id=INCIDENT_ID,
        actor_id=ACTOR_ID,
        action_type="CREATE",
        from_status=None,
        to_status="DETECTED",
        notes="Initial note",
        prev_hash=GENESIS_PREV_HASH,
        event_sha256="deadbeef" * 8,  # Invalid hash!
        created_at=t0,
    )

    scalars_mock = MagicMock()
    scalars_mock.all.return_value = [action0]
    tx.session.scalars.return_value = scalars_mock

    repo = IncidentRepository(access, attempts)

    result = await repo.verify_chain(user_session(is_staff=True), INCIDENT_ID)
    assert result.is_valid is False
    assert result.total_actions == 1
    assert result.broken_at_action_id == action_id
    assert "Event content hash altered" in result.details
