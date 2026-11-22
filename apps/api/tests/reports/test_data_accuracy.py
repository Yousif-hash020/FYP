from datetime import UTC, datetime
from uuid import uuid4
import pytest
from unittest.mock import MagicMock, AsyncMock, patch

from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.reports.repository import ReportRepository
from neuroproctor.modules.reports.ports import (
    ExamReportContext,
    ExamIncidentsMetricsContext,
)
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.demo_university.models import (
    DemoExamRow,
    DemoGroupSessionRow,
    DemoSessionParticipantRow,
    DemoStudentSessionEventRow,
    SessionLifecycleEventRow,
)

INSTITUTION_ID = uuid4()
ADMIN_ID = uuid4()

def admin_user_session() -> UserSession:
    return UserSession(
        session_id="test_session",
        csrf_token="test_csrf",
        issuer="https://auth.univ.edu",
        subject=str(ADMIN_ID),
        display_name="Admin Test",
        email="admin@univ.edu",
        institution_id=INSTITUTION_ID,
        role="university_admin",
        authenticated_at=1700000000,
        expires_at=2000000000,
    )

def make_repo(exam_context: ExamReportContext | None = None) -> ReportRepository:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = ADMIN_ID
    tx.principal.role = "university_admin"
    access.transaction.return_value.__aenter__.return_value = tx

    exam_access = AsyncMock()
    if exam_context:
        exam_access.get_exam_context.return_value = exam_context
    else:
        exam_access.get_exam_context.side_effect = RuntimeError("Fallback to demo DB")

    attempt_access = AsyncMock()
    incident_access = AsyncMock()
    incident_access.get_exam_metrics.return_value = (
        ExamIncidentsMetricsContext(
            total_attempts=1,
            active_attempts=0,
            completed_attempts=1,
            ai_flags_count=1,
            verified_anomalies_count=1,
            dismissed_flags_count=0,
            pending_review_count=0,
        ),
        [uuid4()],
    )
    appeals_access = AsyncMock()
    appeals_access.get_exam_appeals_metrics.return_value = (0, 0, 0)

    return ReportRepository(access, exam_access, attempt_access, incident_access, appeals_access)

@pytest.mark.anyio
async def test_exam_summary_report_does_not_substitute_now_for_unknown_schedule_via_context() -> None:
    exam_id = uuid4()
    context = ExamReportContext(
        exam_id=exam_id,
        title="Accounting Midterm with Incomplete Timestamps",
        time_window_start=None,
        time_window_end=None,
        total_enrolled=50,
    )
    repo = make_repo(exam_context=context)

    report = await repo.get_exam_summary_report(admin_user_session(), exam_id)

    # Must be None, never substituted with now()
    assert report.time_window_start is None
    assert report.time_window_end is None
    assert report.exam_title == "Accounting Midterm with Incomplete Timestamps"

@pytest.mark.anyio
async def test_exam_summary_report_does_not_substitute_now_in_fallback_path() -> None:
    repo = make_repo()
    exam_id = uuid4()
    now_dt = datetime.now(UTC)

    with DatabaseManager.get_instance().session_scope() as session:
        exam = DemoExamRow(
            id=exam_id,
            institution_id=INSTITUTION_ID,
            course_id=uuid4(),
            course_code="ACC101",
            title="Accounting Midterm Fallback",
            duration_minutes=60,
            scheduled_start=now_dt,
            scheduled_end=now_dt,
            invigilator_id=uuid4(),
            invigilator_name="Dr. Test",
            ruleset={"rules": []},
            status="SCHEDULED",
            is_demo=True,
            timezone="UTC",
        )
        session.add(exam)
        session.commit()

    try:
        # Patch getattr on DemoExamRow to return None for scheduled_start/end
        real_getattr = getattr
        def custom_getattr(obj, name, default=None):
            if isinstance(obj, DemoExamRow) and name in ("scheduled_start", "start_time", "scheduled_end", "end_time"):
                return None
            return real_getattr(obj, name, default)

        with patch("neuroproctor.modules.reports.repository.getattr", side_effect=custom_getattr):
            report = await repo.get_exam_summary_report(admin_user_session(), exam_id)

            # Must return None, never substituting now()
            assert report.time_window_start is None
            assert report.time_window_end is None
    finally:
        with DatabaseManager.get_instance().session_scope() as session:
            row = session.get(DemoExamRow, exam_id)
            if row:
                session.delete(row)
                session.commit()

@pytest.mark.anyio
async def test_session_smart_report_separates_incidents_writing_and_camera_gaps() -> None:
    repo = make_repo()
    exam_id = uuid4()
    session_id = uuid4()
    p_id = uuid4()
    invig_id = uuid4()
    test_session_code = f"GS-ACC-{uuid4().hex[:8]}"

    sched_start = datetime(2026, 11, 20, 10, 0, 0)
    sched_end = datetime(2026, 11, 20, 11, 30, 0)

    with DatabaseManager.get_instance().session_scope() as session:
        exam = DemoExamRow(
            id=exam_id,
            institution_id=INSTITUTION_ID,
            course_id=uuid4(),
            course_code="PHY201",
            title="Physics II Final",
            duration_minutes=90,
            scheduled_start=sched_start,
            scheduled_end=sched_end,
            invigilator_id=invig_id,
            invigilator_name="Prof. Khan",
            ruleset={"rules": []},
            status="COMPLETED",
            is_demo=True,
            timezone="UTC",
        )
        session.add(exam)

        group_session = DemoGroupSessionRow(
            id=session_id,
            institution_id=INSTITUTION_ID,
            session_code=test_session_code,
            title="Physics II Sitting 1",
            exam_id=exam_id,
            exam_title="Physics II Final",
            course_id=exam.course_id,
            course_code="PHY201",
            primary_invigilator_id=invig_id,
            primary_invigilator_name="Prof. Khan",
            scheduled_start=sched_start,
            scheduled_end=sched_end,
            actual_start=None,  # Historical actual start not recorded
            actual_end=None,    # Historical actual end not recorded
            duration_minutes=90,
            status="COMPLETED",
            assignment_status="ACCEPTED",
            room_location="Hall C",
            timezone="UTC",
            is_demo=True,
            created_at=datetime(2026, 11, 20, 9, 0, 0),
        )
        session.add(group_session)

        participant = DemoSessionParticipantRow(
            id=p_id,
            institution_id=INSTITUTION_ID,
            group_session_id=session_id,
            student_id=uuid4(),
            student_name="Zahid Ahmed",
            student_number="STU-ZAHID-01",
            attendance_status="ATTENDED",
            individual_monitoring_status="CLEARED",
            compliance_score=0.95,
            total_events=3,
            critical_events=1,
            is_demo=True,
        )
        session.add(participant)

        # 3 events:
        # 1: Genuine phone detection (CRITICAL incident)
        ev1 = DemoStudentSessionEventRow(
            id=uuid4(),
            institution_id=INSTITUTION_ID,
            group_session_id=session_id,
            participant_id=p_id,
            student_id=participant.student_id,
            event_code="EVT-ACC-01",
            timestamp_offset_seconds=600,
            wall_clock_time=datetime(2026, 11, 20, 10, 10, 0),
            category="PHONE_DETECTION",
            severity="CRITICAL",
            confidence=0.98,
            bounding_box="[]",
            description="Unauthorized handset observed in lap area.",
            evidence_frame_url=None,
            is_demo=True,
        )
        # 2: Benign writing observation (even if marked HIGH, must NOT be counted as academic misconduct)
        ev2 = DemoStudentSessionEventRow(
            id=uuid4(),
            institution_id=INSTITUTION_ID,
            group_session_id=session_id,
            participant_id=p_id,
            student_id=participant.student_id,
            event_code="EVT-ACC-02",
            timestamp_offset_seconds=1200,
            wall_clock_time=datetime(2026, 11, 20, 10, 20, 0),
            category="WRITING_AT_DESK",
            severity="HIGH",
            confidence=0.91,
            bounding_box="[]",
            description="Downward angle during long-form derivation.",
            evidence_frame_url=None,
            is_demo=True,
        )
        # 3: Camera dropout / tracking gap (must NOT be counted as academic misconduct)
        ev3 = DemoStudentSessionEventRow(
            id=uuid4(),
            institution_id=INSTITUTION_ID,
            group_session_id=session_id,
            participant_id=p_id,
            student_id=participant.student_id,
            event_code="EVT-ACC-03",
            timestamp_offset_seconds=1800,
            wall_clock_time=datetime(2026, 11, 20, 10, 30, 0),
            category="CAMERA_DROPOUT",
            severity="HIGH",
            confidence=0.99,
            bounding_box="[]",
            description="Video feed dropped for 3 seconds.",
            evidence_frame_url=None,
            is_demo=True,
        )
        session.add_all([ev1, ev2, ev3])
        session.commit()

    try:
        report = await repo.get_session_smart_report(admin_user_session(), test_session_code)

        # Verify timestamps are None when unrecorded (no now() substitution)
        assert report.actual_start is None
        assert report.actual_end is None
        assert report.canceled_at is None

        # Telemetry and Incident Separation
        ai_mon = report.ai_monitoring
        # Raw detections equals actual event count, NO synthetic 14x multiplier
        assert ai_mon["raw_frame_detections_count"] == 3
        assert ai_mon["distinct_observation_events_count"] == 3

        # Only phone is confirmed misconduct/anomaly; writing & camera dropout are excluded
        assert ai_mon["confirmed_incidents_count"] == 1
        assert ai_mon["phone_observations_count"] == 1
        assert ai_mon["writing_at_desk_observations_count"] == 1
        assert ai_mon["camera_dropout_count"] == 1

        # In incident items:
        inc_map = {item.event_code: item for item in report.incidents}
        assert inc_map["EVT-ACC-01"].review_status == "CONFIRMED"
        assert inc_map["EVT-ACC-02"].review_status == "DISMISSED"
        assert inc_map["EVT-ACC-03"].review_status == "OPERATIONAL_GAP"
    finally:
        with DatabaseManager.get_instance().session_scope() as session:
            from sqlalchemy import select
            # Delete events
            evs = session.scalars(
                select(DemoStudentSessionEventRow).where(DemoStudentSessionEventRow.group_session_id == session_id)
            ).all()
            for ev in evs:
                session.delete(ev)
            # Delete participants
            parts = session.scalars(
                select(DemoSessionParticipantRow).where(DemoSessionParticipantRow.group_session_id == session_id)
            ).all()
            for p in parts:
                session.delete(p)
            # Delete group session
            gs = session.get(DemoGroupSessionRow, session_id)
            if gs:
                session.delete(gs)
            # Delete exam
            ex = session.get(DemoExamRow, exam_id)
            if ex:
                session.delete(ex)
            session.commit()
