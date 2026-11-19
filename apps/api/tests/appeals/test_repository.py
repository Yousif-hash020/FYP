"""Unit tests for human review decisions, counterevidence, and appeals repository."""

from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.appeals.contracts import (
    ClaimIncidentRequest,
    CreateDecisionRequest,
    SubmitAppealRequest,
    SubmitCounterevidenceRequest,
)
from neuroproctor.modules.appeals.ports import (
    IncidentReviewContext,
    StaffReviewAdmission,
    StudentAppealAdmission,
)
from neuroproctor.modules.appeals.repository import AppealsRepository
from neuroproctor.modules.identity.models import UserSession

INSTITUTION_ID = uuid4()
INCIDENT_ID = uuid4()
EXAM_ID = uuid4()
ATTEMPT_ID = uuid4()
STUDENT_ID = uuid4()
REVIEWER_ID = uuid4()
OTHER_REVIEWER_ID = uuid4()


def user_session(actor_id: UUID = REVIEWER_ID) -> UserSession:
    return UserSession(
        session_id="review_sess_test",
        csrf_token="csrf_review",  # noqa: S106 -- synthetic test value, never a credential
        issuer="https://auth.univ.edu",
        subject=str(actor_id),
        display_name="Reviewer One",
        email="reviewer@univ.edu",
        authenticated_at=1700000000,
        expires_at=2000000000,
    )


def mock_incident(
    assigned_reviewer_id: UUID | None = None,
    status: str = "DETECTED",
    student_id: UUID = STUDENT_ID,
) -> IncidentReviewContext:
    return IncidentReviewContext(
        institution_id=INSTITUTION_ID,
        incident_id=INCIDENT_ID,
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        student_id=student_id,
        incident_type="MULTIPLE_PERSONS",
        severity="HIGH",
        status=status,
        legal_hold=False,
        assigned_reviewer_id=assigned_reviewer_id,
    )


def staff_admission(
    is_reviewer: bool = True, is_supervisor: bool = False, is_admin: bool = False
) -> StaffReviewAdmission:
    return StaffReviewAdmission(
        institution_id=INSTITUTION_ID,
        actor_id=REVIEWER_ID,
        is_reviewer=is_reviewer,
        is_supervisor=is_supervisor,
        is_admin=is_admin,
    )


def student_admission(is_student: bool = True, is_admin: bool = False) -> StudentAppealAdmission:
    return StudentAppealAdmission(
        institution_id=INSTITUTION_ID,
        actor_id=STUDENT_ID,
        student_id=STUDENT_ID,
        is_student=is_student,
        is_admin=is_admin,
    )


@pytest.mark.anyio
async def test_claim_incident_success() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = REVIEWER_ID
    access.transaction.return_value.__aenter__.return_value = tx

    incidents = AsyncMock()
    incidents.get_incident_context.return_value = mock_incident(assigned_reviewer_id=None)
    staff = AsyncMock()
    staff.authorize_staff.return_value = staff_admission()
    students = AsyncMock()

    repo = AppealsRepository(access, incidents, staff, students)
    await repo.claim_incident(user_session(), INCIDENT_ID, ClaimIncidentRequest())

    incidents.claim_incident.assert_called_once_with(tx, INCIDENT_ID, REVIEWER_ID, None)


@pytest.mark.anyio
async def test_claim_incident_conflict_of_interest_denied() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = STUDENT_ID  # Reviewer is the student
    access.transaction.return_value.__aenter__.return_value = tx

    incidents = AsyncMock()
    incidents.get_incident_context.return_value = mock_incident(
        assigned_reviewer_id=None, student_id=STUDENT_ID
    )
    staff = AsyncMock()
    staff.authorize_staff.return_value = staff_admission()
    students = AsyncMock()

    repo = AppealsRepository(access, incidents, staff, students)
    with pytest.raises(ApiError) as exc_info:
        await repo.claim_incident(user_session(STUDENT_ID), INCIDENT_ID, ClaimIncidentRequest())
    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "CONFLICT_OF_INTEREST"


@pytest.mark.anyio
async def test_claim_incident_race_condition_raises_409() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = REVIEWER_ID
    access.transaction.return_value.__aenter__.return_value = tx

    incidents = AsyncMock()
    # Already claimed by OTHER_REVIEWER_ID
    incidents.get_incident_context.return_value = mock_incident(
        assigned_reviewer_id=OTHER_REVIEWER_ID
    )
    staff = AsyncMock()
    staff.authorize_staff.return_value = staff_admission()
    students = AsyncMock()

    repo = AppealsRepository(access, incidents, staff, students)
    with pytest.raises(ApiError) as exc_info:
        await repo.claim_incident(user_session(), INCIDENT_ID, ClaimIncidentRequest())
    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "INCIDENT_ALREADY_CLAIMED"


@pytest.mark.anyio
async def test_submit_decision_dismiss() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = REVIEWER_ID
    tx.session = AsyncMock()
    tx.session.add = MagicMock()
    access.transaction.return_value.__aenter__.return_value = tx

    incidents = AsyncMock()
    incidents.get_incident_context.return_value = mock_incident(assigned_reviewer_id=REVIEWER_ID)
    staff = AsyncMock()
    staff.authorize_staff.return_value = staff_admission()
    students = AsyncMock()

    repo = AppealsRepository(access, incidents, staff, students)
    req = CreateDecisionRequest(
        decision="DISMISS",
        rationale="Lighting flicker detected; candidate remained focused on exam.",
        benign_category="LIGHTING_ARTIFACT",
    )
    result = await repo.submit_decision(user_session(), INCIDENT_ID, req)

    assert result.decision == "DISMISS"
    assert result.benign_category == "LIGHTING_ARTIFACT"
    tx.session.add.assert_called_once()
    incidents.update_incident_status.assert_called_once_with(
        tx,
        INCIDENT_ID,
        new_status="DISMISSED",
        actor_id=REVIEWER_ID,
        action_type="STATUS_CHANGE",
        notes="Decision DISMISS: Lighting flicker detected; candidate remained focused on exam.",
        legal_hold=False,
    )


@pytest.mark.anyio
async def test_submit_decision_confirm_anomaly() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = REVIEWER_ID
    tx.session = AsyncMock()
    tx.session.add = MagicMock()
    access.transaction.return_value.__aenter__.return_value = tx

    incidents = AsyncMock()
    incidents.get_incident_context.return_value = mock_incident(assigned_reviewer_id=REVIEWER_ID)
    staff = AsyncMock()
    staff.authorize_staff.return_value = staff_admission()
    students = AsyncMock()

    repo = AppealsRepository(access, incidents, staff, students)
    req = CreateDecisionRequest(
        decision="CONFIRM_ANOMALY",
        rationale="Secondary device screen clearly visible in frame reflection.",
    )
    result = await repo.submit_decision(user_session(), INCIDENT_ID, req)

    assert result.decision == "CONFIRM_ANOMALY"
    incidents.update_incident_status.assert_called_once_with(
        tx,
        INCIDENT_ID,
        new_status="VERIFIED_ANOMALY",
        actor_id=REVIEWER_ID,
        action_type="STATUS_CHANGE",
        notes=(
            "Decision CONFIRM_ANOMALY: Secondary device screen clearly visible in frame reflection."
        ),
        legal_hold=True,
    )


@pytest.mark.anyio
async def test_submit_decision_unassigned_reviewer_denied_403() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = OTHER_REVIEWER_ID
    access.transaction.return_value.__aenter__.return_value = tx

    incidents = AsyncMock()
    incidents.get_incident_context.return_value = mock_incident(assigned_reviewer_id=REVIEWER_ID)
    staff = AsyncMock()
    staff.authorize_staff.return_value = staff_admission(is_admin=False)
    students = AsyncMock()

    repo = AppealsRepository(access, incidents, staff, students)
    req = CreateDecisionRequest(
        decision="DISMISS",
        rationale="Valid length rationale message for testing denial.",
    )
    with pytest.raises(ApiError) as exc_info:
        await repo.submit_decision(user_session(OTHER_REVIEWER_ID), INCIDENT_ID, req)
    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "AUTHORIZATION_DENIED"


@pytest.mark.anyio
async def test_submit_counterevidence_by_student() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = STUDENT_ID
    tx.session = AsyncMock()
    tx.session.add = MagicMock()
    access.transaction.return_value.__aenter__.return_value = tx

    incidents = AsyncMock()
    incidents.get_incident_context.return_value = mock_incident(status="UNDER_REVIEW")
    staff = AsyncMock()
    students = AsyncMock()
    students.authorize_student.return_value = student_admission()

    repo = AppealsRepository(access, incidents, staff, students)
    req = SubmitCounterevidenceRequest(
        statement="The noise was caused by lawn mowing outside the window during exam.",
    )
    res = await repo.submit_counterevidence(user_session(STUDENT_ID), INCIDENT_ID, req)

    assert res.student_id == STUDENT_ID
    assert "lawn mowing" in res.statement
    tx.session.add.assert_called_once()
    incidents.update_incident_status.assert_called_once()


@pytest.mark.anyio
async def test_submit_appeal_on_unverified_incident_denied_400() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = STUDENT_ID
    access.transaction.return_value.__aenter__.return_value = tx

    incidents = AsyncMock()
    # Still DETECTED, not yet verified or escalated
    incidents.get_incident_context.return_value = mock_incident(status="DETECTED")
    staff = AsyncMock()
    students = AsyncMock()
    students.authorize_student.return_value = student_admission()

    repo = AppealsRepository(access, incidents, staff, students)
    req = SubmitAppealRequest(
        reason="I want to appeal before the reviewer has even looked at it.",
        requested_relief="DISMISSAL",
    )
    with pytest.raises(ApiError) as exc_info:
        await repo.submit_appeal(user_session(STUDENT_ID), INCIDENT_ID, req)
    assert exc_info.value.status_code == 400
    assert exc_info.value.code == "INVALID_APPEAL_STATE"


@pytest.mark.anyio
async def test_submit_appeal_success_on_verified_anomaly() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = STUDENT_ID
    tx.session = AsyncMock()
    tx.session.add = MagicMock()
    scalars_mock = MagicMock()
    scalars_mock.first.return_value = None
    tx.session.scalars.return_value = scalars_mock
    access.transaction.return_value.__aenter__.return_value = tx

    incidents = AsyncMock()
    incidents.get_incident_context.return_value = mock_incident(status="VERIFIED_ANOMALY")
    staff = AsyncMock()
    students = AsyncMock()
    students.authorize_student.return_value = student_admission()

    repo = AppealsRepository(access, incidents, staff, students)
    req = SubmitAppealRequest(
        reason="The observed object was a calculator permitted under exam accommodation policy.",
        requested_relief="DISMISSAL",
    )
    res = await repo.submit_appeal(user_session(STUDENT_ID), INCIDENT_ID, req)

    assert res.status == "SUBMITTED"
    assert res.requested_relief == "DISMISSAL"
    tx.session.add.assert_called_once()
    incidents.update_incident_status.assert_called_once()
