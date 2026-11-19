"""Unit tests verifying independent supervisory review and conflict-of-interest prevention."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.appeals.contracts import AdjudicateAppealRequest
from neuroproctor.modules.appeals.models import IncidentAppealRow, ReviewDecisionRow
from neuroproctor.modules.appeals.ports import IncidentReviewContext, StaffReviewAdmission
from neuroproctor.modules.appeals.repository import AppealsRepository
from neuroproctor.modules.identity.models import UserSession

INSTITUTION_ID = uuid4()
INCIDENT_ID = uuid4()
EXAM_ID = uuid4()
ATTEMPT_ID = uuid4()
STUDENT_ID = uuid4()
ORIGINAL_REVIEWER_ID = uuid4()
SUPERVISOR_ID = uuid4()
APPEAL_ID = uuid4()


def user_session(actor_id: UUID) -> UserSession:
    return UserSession(
        session_id="appeal_sess_test",
        csrf_token="csrf_appeal",  # noqa: S106 -- synthetic test value, never a credential
        issuer="https://auth.univ.edu",
        subject=str(actor_id),
        display_name="Supervisor One",
        email="supervisor@univ.edu",
        authenticated_at=1700000000,
        expires_at=2000000000,
    )


def mock_incident() -> IncidentReviewContext:
    return IncidentReviewContext(
        institution_id=INSTITUTION_ID,
        incident_id=INCIDENT_ID,
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        student_id=STUDENT_ID,
        incident_type="MULTIPLE_PERSONS",
        severity="HIGH",
        status="VERIFIED_ANOMALY",
        legal_hold=True,
        assigned_reviewer_id=ORIGINAL_REVIEWER_ID,
    )


def mock_appeal_row() -> IncidentAppealRow:
    return IncidentAppealRow(
        id=APPEAL_ID,
        institution_id=INSTITUTION_ID,
        incident_id=INCIDENT_ID,
        student_id=STUDENT_ID,
        reason="Calculator was permitted under approved accommodations.",
        requested_relief="DISMISSAL",
        status="SUBMITTED",
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )


def mock_original_decision_row() -> ReviewDecisionRow:
    return ReviewDecisionRow(
        id=uuid4(),
        institution_id=INSTITUTION_ID,
        incident_id=INCIDENT_ID,
        reviewer_id=ORIGINAL_REVIEWER_ID,
        decision="CONFIRM_ANOMALY",
        rationale="Second object identified on desk.",
        created_at=datetime.now(UTC),
    )


@pytest.mark.anyio
async def test_adjudicate_appeal_independent_supervisor_overturned() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = SUPERVISOR_ID
    appeal_row = mock_appeal_row()
    tx.session.get.return_value = appeal_row

    # Scalar mock for original decision query returns decision made by ORIGINAL_REVIEWER_ID
    scalars_mock = MagicMock()
    scalars_mock.first.return_value = mock_original_decision_row()
    tx.session.scalars.return_value = scalars_mock

    access.transaction.return_value.__aenter__.return_value = tx

    incidents = AsyncMock()
    incidents.get_incident_context.return_value = mock_incident()

    staff = AsyncMock()
    # SUPERVISOR_ID has supervisor rights
    staff.authorize_staff.return_value = StaffReviewAdmission(
        institution_id=INSTITUTION_ID,
        actor_id=SUPERVISOR_ID,
        is_reviewer=True,
        is_supervisor=True,
        is_admin=False,
    )
    students = AsyncMock()

    repo = AppealsRepository(access, incidents, staff, students)
    req = AdjudicateAppealRequest(
        verdict="OVERTURNED",
        rationale="Supervisory inspection confirmed approved calculator accommodation on file.",
    )
    res = await repo.adjudicate_appeal(user_session(SUPERVISOR_ID), APPEAL_ID, req)

    assert res.status == "OVERTURNED"
    assert res.supervisory_reviewer_id == SUPERVISOR_ID
    assert res.supervisory_verdict == "OVERTURNED"
    # When appeal is overturned, incident must be dismissed and legal hold released
    incidents.update_incident_status.assert_called_once_with(
        tx,
        INCIDENT_ID,
        new_status="DISMISSED",
        actor_id=SUPERVISOR_ID,
        action_type="STATUS_CHANGE",
        notes=(
            "Appeal OVERTURNED by supervisor: Supervisory inspection "
            "confirmed approved calculator accommodation on file."
        ),
        legal_hold=False,
    )


@pytest.mark.anyio
async def test_adjudicate_appeal_same_reviewer_conflict_of_interest_rejected_403() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    # Actor attempting to adjudicate is the ORIGINAL REVIEWER!
    tx.principal.id = ORIGINAL_REVIEWER_ID
    appeal_row = mock_appeal_row()
    tx.session.get.return_value = appeal_row

    scalars_mock = MagicMock()
    scalars_mock.first.return_value = mock_original_decision_row()
    tx.session.scalars.return_value = scalars_mock

    access.transaction.return_value.__aenter__.return_value = tx

    incidents = AsyncMock()
    incidents.get_incident_context.return_value = mock_incident()

    staff = AsyncMock()
    # Even if they hold supervisor flag, independent review check MUST block them
    staff.authorize_staff.return_value = StaffReviewAdmission(
        institution_id=INSTITUTION_ID,
        actor_id=ORIGINAL_REVIEWER_ID,
        is_reviewer=True,
        is_supervisor=True,
        is_admin=False,
    )
    students = AsyncMock()

    repo = AppealsRepository(access, incidents, staff, students)
    req = AdjudicateAppealRequest(
        verdict="UPHELD",
        rationale="I am upholding my own decision.",
    )
    with pytest.raises(ApiError) as exc_info:
        await repo.adjudicate_appeal(user_session(ORIGINAL_REVIEWER_ID), APPEAL_ID, req)
    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "CONFLICT_OF_INTEREST"
    assert "independent reviewer" in exc_info.value.message


@pytest.mark.anyio
async def test_adjudicate_appeal_non_supervisor_denied_403() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = SUPERVISOR_ID
    appeal_row = mock_appeal_row()
    tx.session.get.return_value = appeal_row
    access.transaction.return_value.__aenter__.return_value = tx

    incidents = AsyncMock()
    incidents.get_incident_context.return_value = mock_incident()

    staff = AsyncMock()
    # Neither supervisor nor admin
    staff.authorize_staff.return_value = StaffReviewAdmission(
        institution_id=INSTITUTION_ID,
        actor_id=SUPERVISOR_ID,
        is_reviewer=True,
        is_supervisor=False,
        is_admin=False,
    )
    students = AsyncMock()

    repo = AppealsRepository(access, incidents, staff, students)
    req = AdjudicateAppealRequest(
        verdict="UPHELD",
        rationale="Valid rationale for testing non-supervisor denial.",
    )
    with pytest.raises(ApiError) as exc_info:
        await repo.adjudicate_appeal(user_session(SUPERVISOR_ID), APPEAL_ID, req)
    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "AUTHORIZATION_DENIED"
