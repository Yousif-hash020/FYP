"""Security, RBAC, manual alert creation, and statistics tests."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.alerts.broadcaster import AlertBroadcaster
from neuroproctor.modules.alerts.contracts import (
    AlertQuery,
    CreateManualAlertRequest,
    UnifiedTelemetryEvent,
)
from neuroproctor.modules.alerts.models import InvigilatorAlertRow
from neuroproctor.modules.alerts.ports import (
    AttemptAlertAdmission,
    ExamInvigilatorAdmission,
)
from neuroproctor.modules.alerts.repository import AlertRepository
from tests.alerts.fixtures import (
    ADMIN_A_ID,
    EXAM_1_ID,
    EXAM_2_ID,
    INSTITUTION_A,
    INSTITUTION_B,
    INVIGILATOR_A1_ID,
    INVIGILATOR_A2_ID,
    SESSION_ACCEPTED_1_ID,
    SESSION_ACCEPTED_2_ID,
    SYNTHETIC_STUDENTS,
    make_high_confidence_phone_event,
    make_normal_writing_event,
    make_user_session,
)


@pytest.fixture
def repo_fixture():
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_A
    tx.principal.id = INVIGILATOR_A1_ID
    tx.session = AsyncMock()
    access.transaction.return_value.__aenter__.return_value = tx

    exam_port = AsyncMock()
    attempt_port = AsyncMock()
    broadcaster = AlertBroadcaster()

    repo = AlertRepository(access, exam_port, attempt_port, broadcaster)
    return repo, tx, exam_port, attempt_port


@pytest.mark.anyio
async def test_create_manual_alert_by_assigned_invigilator(repo_fixture) -> None:
    repo, tx, exam_port, attempt_port = repo_fixture
    invig_session = make_user_session(
        subject="invig_1",
        role="invigilator",
        display_name="Sarah Invigilator",
        institution_id=INSTITUTION_A,
    )

    exam_port.authorize_exam.return_value = ExamInvigilatorAdmission(
        institution_id=INSTITUTION_A,
        exam_id=EXAM_1_ID,
        actor_id=INVIGILATOR_A1_ID,
        is_assigned=True,
        is_admin=False,
    )

    req = CreateManualAlertRequest(
        exam_id=EXAM_1_ID,
        group_session_id=SESSION_ACCEPTED_1_ID,
        student_id=SYNTHETIC_STUDENTS[0].student_id,
        severity="HIGH",
        alert_type="SUSPICIOUS_ACTIVITY",
        title="Candidate repeatedly communicating under desk",
        message="Candidate observed whispering and gesturing to someone outside camera angle.",
        evidence_ref="storage://evidence/frames/manual_flag_01.jpg",
        notes="Flagged during physical walkthrough.",
    )

    alert = await repo.create_manual_alert(invig_session, req)

    assert alert.source == "MANUAL"
    assert alert.severity == "HIGH"
    assert alert.alert_type == "SUSPICIOUS_ACTIVITY"
    assert alert.title == "Candidate repeatedly communicating under desk"
    assert alert.status == "NEW"
    assert len(alert.history) == 1
    assert alert.history[0].actor_name == "Sarah Invigilator"
    assert alert.history[0].actor_role == "invigilator"
    assert len(alert.evidence_refs) == 1


@pytest.mark.anyio
async def test_unassigned_invigilator_manual_alert_denied(repo_fixture) -> None:
    repo, tx, exam_port, attempt_port = repo_fixture
    invig_session = make_user_session(
        subject="invig_unassigned",
        role="invigilator",
        display_name="Unassigned Proctor",
        institution_id=INSTITUTION_A,
    )

    # Exam access denies unassigned invigilator
    exam_port.authorize_exam.return_value = ExamInvigilatorAdmission(
        institution_id=INSTITUTION_A,
        exam_id=EXAM_1_ID,
        actor_id=INVIGILATOR_A2_ID,
        is_assigned=False,
        is_admin=False,
    )

    req = CreateManualAlertRequest(
        exam_id=EXAM_1_ID,
        student_id=SYNTHETIC_STUDENTS[1].student_id,
        severity="MEDIUM",
        title="Unassigned alert attempt",
        message="This should be forbidden.",
    )

    with pytest.raises(ApiError) as exc_info:
        await repo.create_manual_alert(invig_session, req)
    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "AUTHORIZATION_DENIED"


@pytest.mark.anyio
async def test_ingest_telemetry_workflow(repo_fixture) -> None:
    repo, tx, exam_port, attempt_port = repo_fixture
    session = make_user_session()

    # 1. Ingest normal writing: must NOT alert
    normal_event = make_normal_writing_event(SYNTHETIC_STUDENTS[0].student_id)
    decision1, alert1 = await repo.ingest_telemetry(session, normal_event)
    assert decision1.should_alert is False
    assert alert1 is None

    # 2. Ingest high-confidence phone event: must alert
    scalars_mock = MagicMock()
    scalars_mock.first.return_value = None
    tx.session.scalars.return_value = scalars_mock

    phone_event = make_high_confidence_phone_event(SYNTHETIC_STUDENTS[1].student_id)
    decision2, alert2 = await repo.ingest_telemetry(session, phone_event)
    assert decision2.should_alert is True
    assert alert2 is not None
    assert alert2.alert_type == "PHONE_DETECTED"
    assert alert2.source == "AI"
    assert alert2.severity == "HIGH"


@pytest.mark.anyio
async def test_alert_query_filtering(repo_fixture) -> None:
    repo, tx, exam_port, attempt_port = repo_fixture
    session = make_user_session()

    exam_port.authorize_exam.return_value = ExamInvigilatorAdmission(
        institution_id=INSTITUTION_A,
        exam_id=EXAM_1_ID,
        actor_id=INVIGILATOR_A1_ID,
        is_assigned=True,
        is_admin=False,
    )

    r1 = InvigilatorAlertRow(
        id=uuid4(),
        institution_id=INSTITUTION_A,
        exam_id=EXAM_1_ID,
        attempt_id=uuid4(),
        student_id=SYNTHETIC_STUDENTS[0].student_id,
        severity="HIGH",
        alert_type="PHONE_DETECTED",
        source="AI",
        title="Phone",
        message="Phone visible",
        payload={},
        status="NEW",
        requires_action=True,
        created_at=datetime.now(UTC),
    )
    scalars_mock = MagicMock()
    scalars_mock.all.return_value = [r1]
    tx.session.scalars.return_value = scalars_mock

    query = AlertQuery(status="NEW", severity="HIGH", source="AI")
    alerts = await repo.list_alerts(session, EXAM_1_ID, query)

    assert len(alerts) == 1
    assert alerts[0].severity == "HIGH"
    assert alerts[0].source == "AI"


@pytest.mark.anyio
async def test_alert_statistics_computation(repo_fixture) -> None:
    repo, tx, exam_port, attempt_port = repo_fixture
    session = make_user_session()

    rows = [
        InvigilatorAlertRow(
            id=uuid4(),
            institution_id=INSTITUTION_A,
            exam_id=EXAM_1_ID,
            attempt_id=uuid4(),
            student_id=SYNTHETIC_STUDENTS[0].student_id,
            severity="HIGH",
            alert_type="PHONE_DETECTED",
            source="AI",
            title="A1",
            message="M1",
            payload={},
            status="NEW",
            requires_action=True,
            created_at=datetime.now(UTC),
        ),
        InvigilatorAlertRow(
            id=uuid4(),
            institution_id=INSTITUTION_A,
            exam_id=EXAM_1_ID,
            attempt_id=uuid4(),
            student_id=SYNTHETIC_STUDENTS[1].student_id,
            severity="CRITICAL",
            alert_type="MULTIPLE_FACES",
            source="AI",
            title="A2",
            message="M2",
            payload={},
            status="UNDER_REVIEW",
            requires_action=True,
            created_at=datetime.now(UTC),
        ),
        InvigilatorAlertRow(
            id=uuid4(),
            institution_id=INSTITUTION_A,
            exam_id=EXAM_1_ID,
            attempt_id=uuid4(),
            student_id=SYNTHETIC_STUDENTS[2].student_id,
            severity="MEDIUM",
            alert_type="SUSPICIOUS_ACTIVITY",
            source="MANUAL",
            title="A3",
            message="M3",
            payload={},
            status="RESOLVED",
            requires_action=True,
            created_at=datetime.now(UTC),
        ),
    ]

    scalars_mock = MagicMock()
    scalars_mock.all.return_value = rows
    tx.session.scalars.return_value = scalars_mock

    stats = await repo.get_stats(session, exam_id=EXAM_1_ID)

    assert stats.total_alerts == 3
    assert stats.new_alerts == 1
    assert stats.under_review_alerts == 1
    assert stats.resolved_alerts == 1
    assert stats.critical_severity_count == 1
    assert stats.high_severity_count == 1
    assert stats.medium_severity_count == 1
    assert stats.ai_source_count == 2
    assert stats.manual_source_count == 1
