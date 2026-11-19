"""Unit and integration tests for complete alert lifecycle and immutable audit trail."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.alerts.broadcaster import AlertBroadcaster
from neuroproctor.modules.alerts.contracts import (
    AcknowledgeAlertRequest,
    AddReviewNoteRequest,
    DismissAlertRequest,
    EscalateAlertRequest,
    ResolveAlertRequest,
    StartReviewRequest,
)
from neuroproctor.modules.alerts.models import AlertAuditLogRow, InvigilatorAlertRow
from neuroproctor.modules.alerts.ports import (
    AttemptAlertAdmission,
    ExamInvigilatorAdmission,
)
from neuroproctor.modules.alerts.repository import AlertRepository
from tests.alerts.fixtures import (
    ADMIN_A_ID,
    EXAM_1_ID,
    INSTITUTION_A,
    INVIGILATOR_A1_ID,
    SYNTHETIC_STUDENTS,
    make_user_session,
)


@pytest.fixture
def mock_storage():
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_A
    tx.principal.id = INVIGILATOR_A1_ID
    tx.session = AsyncMock()
    access.transaction.return_value.__aenter__.return_value = tx

    exam_port = AsyncMock()
    exam_port.authorize_exam.return_value = ExamInvigilatorAdmission(
        institution_id=INSTITUTION_A,
        exam_id=EXAM_1_ID,
        actor_id=INVIGILATOR_A1_ID,
        is_assigned=True,
        is_admin=False,
    )

    attempt_port = AsyncMock()
    attempt_port.authorize_attempt.return_value = AttemptAlertAdmission(
        institution_id=INSTITUTION_A,
        attempt_id=uuid4(),
        exam_id=EXAM_1_ID,
        student_id=SYNTHETIC_STUDENTS[0].student_id,
        actor_id=INVIGILATOR_A1_ID,
        is_staff=True,
    )

    broadcaster = AlertBroadcaster()
    repo = AlertRepository(access, exam_port, attempt_port, broadcaster)
    return repo, tx


def make_alert_row(status: str = "NEW", severity: str = "HIGH") -> InvigilatorAlertRow:
    return InvigilatorAlertRow(
        id=uuid4(),
        institution_id=INSTITUTION_A,
        exam_id=EXAM_1_ID,
        attempt_id=uuid4(),
        student_id=SYNTHETIC_STUDENTS[0].student_id,
        severity=severity,
        alert_type="PHONE_DETECTED",
        source="AI",
        title="Phone detected in workspace",
        message="Visual detector observed mobile phone with 0.91 confidence.",
        source_id=None,
        confidence=0.91,
        payload={},
        occurrence_count=1,
        status=status,
        requires_action=True,
        created_at=datetime.now(UTC),
    )


@pytest.mark.anyio
async def test_full_lifecycle_progression(mock_storage) -> None:
    repo, tx = mock_storage
    session = make_user_session()
    row = make_alert_row(status="NEW")
    tx.session.get.return_value = row

    # 1. NEW -> ACKNOWLEDGED
    ack_req = AcknowledgeAlertRequest(dismiss=False, notes="Invigilator saw the alert.")
    ack_result = await repo.acknowledge_alert(session, row.id, ack_req)
    assert ack_result.status == "ACKNOWLEDGED"
    assert row.status == "ACKNOWLEDGED"
    assert row.acknowledged_by == INVIGILATOR_A1_ID

    # 2. ACKNOWLEDGED -> UNDER_REVIEW
    rev_req = StartReviewRequest(notes="Initiating multi-angle camera inspection.")
    rev_result = await repo.start_review(session, row.id, rev_req)
    assert rev_result.status == "UNDER_REVIEW"
    assert row.status == "UNDER_REVIEW"
    assert row.reviewed_by == INVIGILATOR_A1_ID

    # 3. Add intermediate investigation notes
    note_req = AddReviewNoteRequest(notes="Candidate checked wrist watch, verifying phone angle.")
    await repo.add_review_note(session, row.id, note_req)

    # 4. UNDER_REVIEW -> RESOLVED
    res_req = ResolveAlertRequest(
        resolution_reason="Confirmed non-electronic object on desk. Candidate warned.",
        notes="Resolution completed after video playback review.",
    )
    res_result = await repo.resolve_alert(session, row.id, res_req)
    assert res_result.status == "RESOLVED"
    assert row.status == "RESOLVED"
    assert row.resolved_by == INVIGILATOR_A1_ID
    assert "Confirmed non-electronic" in row.resolution_notes


@pytest.mark.anyio
async def test_dismiss_from_new_state(mock_storage) -> None:
    repo, tx = mock_storage
    session = make_user_session()
    row = make_alert_row(status="NEW")
    tx.session.get.return_value = row

    dismiss_req = DismissAlertRequest(
        dismissal_reason="Benign reflection caused false trigger.",
        notes="Dismissed immediately after glance.",
    )
    result = await repo.dismiss_alert(session, row.id, dismiss_req)

    assert result.status == "DISMISSED"
    assert row.status == "DISMISSED"
    assert "Benign reflection" in row.dismissal_reason


@pytest.mark.anyio
async def test_dismiss_from_under_review(mock_storage) -> None:
    repo, tx = mock_storage
    session = make_user_session()
    row = make_alert_row(status="UNDER_REVIEW")
    tx.session.get.return_value = row

    dismiss_req = DismissAlertRequest(
        dismissal_reason="Investigation concluded object was a scientific calculator.",
        notes="Permitted exam material.",
    )
    result = await repo.dismiss_alert(session, row.id, dismiss_req)

    assert result.status == "DISMISSED"
    assert row.status == "DISMISSED"


@pytest.mark.anyio
async def test_terminal_state_protection(mock_storage) -> None:
    repo, tx = mock_storage
    session = make_user_session()

    # Once resolved, cannot resolve or review again
    resolved_row = make_alert_row(status="RESOLVED")
    tx.session.get.return_value = resolved_row

    with pytest.raises(ApiError) as exc_info:
        await repo.start_review(session, resolved_row.id, StartReviewRequest())
    assert exc_info.value.code == "INVALID_TRANSITION"

    with pytest.raises(ApiError) as exc_info2:
        await repo.resolve_alert(
            session, resolved_row.id, ResolveAlertRequest(resolution_reason="Double resolve.")
        )
    assert exc_info2.value.code == "INVALID_TRANSITION"

    # Once dismissed, cannot transition
    dismissed_row = make_alert_row(status="DISMISSED")
    tx.session.get.return_value = dismissed_row

    with pytest.raises(ApiError) as exc_info3:
        await repo.acknowledge_alert(
            session, dismissed_row.id, AcknowledgeAlertRequest()
        )
    assert exc_info3.value.code == "INVALID_TRANSITION"


@pytest.mark.anyio
async def test_severity_escalation(mock_storage) -> None:
    repo, tx = mock_storage
    session = make_user_session()
    row = make_alert_row(status="UNDER_REVIEW", severity="MEDIUM")
    tx.session.get.return_value = row

    esc_req = EscalateAlertRequest(
        severity="CRITICAL",
        reason="Secondary device actively unlocked by candidate during exam.",
    )
    result = await repo.escalate_alert(session, row.id, esc_req)

    assert result.severity == "CRITICAL"
    assert row.severity == "CRITICAL"
