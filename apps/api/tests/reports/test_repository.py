"""Unit tests for access-controlled reports, operational analytics, and secure exports."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.reports.contracts import (
    ContinuityEventSummary,
    CreateExportRequest,
    ExportFormat,
    ExportJobStatus,
    ReportScopeType,
)
from neuroproctor.modules.reports.models import ReportExportRow
from neuroproctor.modules.reports.ports import (
    AttemptReportContext,
    ExamIncidentsMetricsContext,
    ExamReportContext,
    IncidentAdjudicationContext,
    IncidentItemContext,
    OperationalAnalyticsContext,
)
from neuroproctor.modules.reports.repository import ReportRepository

INSTITUTION_ID = uuid4()
ADMIN_ID = uuid4()
PROCTOR_ID = uuid4()
STUDENT_ID = uuid4()
EXAM_ID = uuid4()
ATTEMPT_ID = uuid4()
INCIDENT_ID = uuid4()


def user_session(actor_id: UUID = ADMIN_ID) -> UserSession:
    return UserSession(
        session_id="test_session",
        csrf_token="test_csrf",  # noqa: S106 -- synthetic test value, never a credential
        issuer="https://auth.univ.edu",
        subject=str(actor_id),
        display_name="Test User",
        email="user@univ.edu",
        authenticated_at=1700000000,
        expires_at=2000000000,
    )


def build_repo(
    actor_id: UUID = ADMIN_ID, is_admin: bool = True
) -> tuple[ReportRepository, AsyncMock, AsyncMock, AsyncMock, AsyncMock, AsyncMock]:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = actor_id
    tx.principal.role = "university_admin" if is_admin else "student"
    tx.assignments = []
    tx.session.add = MagicMock()
    tx.session.flush = AsyncMock()
    access.transaction.return_value.__aenter__.return_value = tx

    exam_access = AsyncMock()
    attempt_access = AsyncMock()
    incident_access = AsyncMock()
    appeals_access = AsyncMock()

    repo = ReportRepository(access, exam_access, attempt_access, incident_access, appeals_access)
    return repo, tx, exam_access, attempt_access, incident_access, appeals_access


@pytest.mark.anyio
async def test_get_exam_summary_report_success() -> None:
    repo, tx, exam_access, _, incident_access, appeals_access = build_repo()
    now = datetime.now(UTC)

    exam_access.get_exam_context.return_value = ExamReportContext(
        exam_id=EXAM_ID,
        title="Physics 201 Midterm",
        time_window_start=now - timedelta(hours=2),
        time_window_end=now + timedelta(hours=1),
        total_enrolled=50,
    )
    incident_access.get_exam_metrics.return_value = (
        ExamIncidentsMetricsContext(
            total_attempts=48,
            active_attempts=2,
            completed_attempts=46,
            ai_flags_count=10,
            verified_anomalies_count=3,
            dismissed_flags_count=6,
            pending_review_count=1,
        ),
        [INCIDENT_ID],
    )
    appeals_access.get_exam_appeals_metrics.return_value = (2, 1, 1)

    report = await repo.get_exam_summary_report(user_session(ADMIN_ID), EXAM_ID)

    assert report.exam_id == EXAM_ID
    assert report.total_enrolled == 50
    assert report.total_attempts == 48
    assert report.ai_flags_count == 10
    assert report.verified_anomalies_count == 3
    assert report.dismissed_flags_count == 6
    assert report.appeals_count == 2
    assert report.upheld_appeals_count == 1
    assert report.overturned_appeals_count == 1


@pytest.mark.anyio
async def test_get_exam_summary_report_not_found() -> None:
    repo, _, exam_access, _, _, _ = build_repo()
    exam_access.get_exam_context.return_value = None

    with pytest.raises(ApiError) as exc:
        await repo.get_exam_summary_report(user_session(ADMIN_ID), EXAM_ID)
    assert exc.value.status_code == 404


@pytest.mark.anyio
async def test_get_attempt_activity_timeline_report_success() -> None:
    repo, _, _, attempt_access, incident_access, appeals_access = build_repo()
    now = datetime.now(UTC)

    attempt_access.get_attempt_context.return_value = AttemptReportContext(
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        student_id=STUDENT_ID,
        student_name="Candidate 123",
        status="SUBMITTED",
        started_at=now - timedelta(minutes=50),
        ended_at=now,
        duration_seconds=3000.0,
    )
    attempt_access.get_continuity_events.return_value = [
        ContinuityEventSummary(
            stream_id=str(ATTEMPT_ID),
            event_type="DISCONNECTED",
            timestamp=now - timedelta(minutes=20),
            details={"to_state": "DISCONNECTED"},
        )
    ]
    incident_access.get_attempt_incidents.return_value = [
        IncidentItemContext(
            incident_id=INCIDENT_ID,
            category="MULTIPLE_PERSONS",
            status="CONFIRMED",
            severity="HIGH",
            ai_confidence=0.92,
            ai_uncertainty=0.08,
            model_version="v2.0",
            created_at=now - timedelta(minutes=25),
            legal_hold=True,
            details={"person_count": 2},
        )
    ]
    appeals_access.get_incident_adjudications.return_value = {
        INCIDENT_ID: IncidentAdjudicationContext(
            decision="CONFIRM_ANOMALY",
            reviewer_id=PROCTOR_ID,
            decision_rationale="Second individual clearly visible communicating answers.",
            decided_at=now - timedelta(minutes=10),
            legal_hold=True,
        )
    }

    report = await repo.get_attempt_activity_timeline_report(user_session(ADMIN_ID), ATTEMPT_ID)

    assert report.attempt_id == ATTEMPT_ID
    assert report.verdict_summary == "CONFIRMED_ANOMALY"
    assert len(report.continuity_events) == 1
    assert len(report.ai_signals) == 1
    assert len(report.human_reviews) == 1
    assert report.human_reviews[0].decision == "CONFIRM_ANOMALY"


@pytest.mark.anyio
async def test_get_attempt_activity_timeline_cleared_on_appeal() -> None:
    repo, _, _, attempt_access, incident_access, appeals_access = build_repo()
    now = datetime.now(UTC)

    attempt_access.get_attempt_context.return_value = AttemptReportContext(
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        student_id=STUDENT_ID,
        student_name="Candidate 123",
        status="SUBMITTED",
        started_at=now - timedelta(minutes=50),
        ended_at=now,
        duration_seconds=3000.0,
    )
    attempt_access.get_continuity_events.return_value = []
    incident_access.get_attempt_incidents.return_value = [
        IncidentItemContext(
            incident_id=INCIDENT_ID,
            category="OBJECT_DETECTED",
            status="DISMISSED",
            severity="MEDIUM",
            ai_confidence=0.82,
            ai_uncertainty=0.18,
            model_version="v1.0",
            created_at=now - timedelta(minutes=30),
            legal_hold=False,
            details={},
        )
    ]
    appeals_access.get_incident_adjudications.return_value = {
        INCIDENT_ID: IncidentAdjudicationContext(
            decision="CONFIRM_ANOMALY",
            reviewer_id=PROCTOR_ID,
            decision_rationale="Initial reviewer flagged handheld device.",
            decided_at=now - timedelta(minutes=15),
            appeal_id=uuid4(),
            appeal_grounds="It was a scientific calculator approved by exam policy.",
            appeal_status="OVERTURNED",
            appeal_rationale=(
                "Policy allows approved scientific calculators; "
                "confirmed model matches approved list."
            ),
            appeal_decided_at=now - timedelta(minutes=5),
        )
    }

    report = await repo.get_attempt_activity_timeline_report(user_session(ADMIN_ID), ATTEMPT_ID)
    assert report.verdict_summary == "CLEARED_ON_APPEAL"


@pytest.mark.anyio
async def test_get_operational_analytics_report_success() -> None:
    repo, _, _, _, incident_access, appeals_access = build_repo()

    incident_access.get_institution_analytics.return_value = OperationalAnalyticsContext(
        total_ai_flags_generated=100,
        total_human_reviews_completed=80,
        dismissed_flags_count=60,
        confirmed_anomalies_count=20,
        mean_review_latency_seconds=420.0,
    )
    appeals_access.get_appeals_analytics.return_value = (10, 4)

    analytics = await repo.get_operational_analytics_report(user_session(ADMIN_ID))

    assert analytics.total_ai_flags_generated == 100
    assert analytics.total_human_reviews_completed == 80
    assert analytics.false_alarm_rate == 0.75  # 60 / 80
    assert analytics.anomaly_confirmation_rate == 0.25  # 20 / 80
    assert analytics.total_appeals == 10
    assert analytics.appeal_overturn_rate == 0.40  # 4 / 10
    assert analytics.mean_review_latency_seconds == 420.0


@pytest.mark.anyio
async def test_create_export_json_success() -> None:
    repo, tx, exam_access, _, incident_access, appeals_access = build_repo()
    now = datetime.now(UTC)

    exam_access.get_exam_context.return_value = ExamReportContext(
        exam_id=EXAM_ID,
        title="Test Exam",
        time_window_start=now,
        time_window_end=now,
        total_enrolled=20,
    )
    incident_access.get_exam_metrics.return_value = (
        ExamIncidentsMetricsContext(
            total_attempts=18,
            active_attempts=0,
            completed_attempts=18,
            ai_flags_count=2,
            verified_anomalies_count=0,
            dismissed_flags_count=2,
            pending_review_count=0,
        ),
        [],
    )
    appeals_access.get_exam_appeals_metrics.return_value = (0, 0, 0)

    req = CreateExportRequest(
        report_type=ReportScopeType.EXAM,
        format=ExportFormat.JSON,
        exam_id=EXAM_ID,
    )
    manifest = await repo.create_export(user_session(ADMIN_ID), req)

    assert manifest.status == ExportJobStatus.COMPLETED
    assert manifest.format == ExportFormat.JSON
    assert manifest.file_size_bytes > 0
    assert len(manifest.manifest_sha256) == 64
    tx.session.add.assert_called_once()
    tx.session.flush.assert_called_once()


@pytest.mark.anyio
async def test_create_export_csv_success() -> None:
    repo, tx, exam_access, _, incident_access, appeals_access = build_repo()
    now = datetime.now(UTC)

    exam_access.get_exam_context.return_value = ExamReportContext(
        exam_id=EXAM_ID,
        title="Test Exam",
        time_window_start=now,
        time_window_end=now,
        total_enrolled=20,
    )
    incident_access.get_exam_metrics.return_value = (
        ExamIncidentsMetricsContext(
            total_attempts=18,
            active_attempts=0,
            completed_attempts=18,
            ai_flags_count=2,
            verified_anomalies_count=0,
            dismissed_flags_count=2,
            pending_review_count=0,
        ),
        [],
    )
    appeals_access.get_exam_appeals_metrics.return_value = (0, 0, 0)

    req = CreateExportRequest(
        report_type=ReportScopeType.EXAM,
        format=ExportFormat.CSV,
        exam_id=EXAM_ID,
    )
    manifest = await repo.create_export(user_session(ADMIN_ID), req)

    assert manifest.status == ExportJobStatus.COMPLETED
    assert manifest.format == ExportFormat.CSV
    assert manifest.file_size_bytes > 0
    assert len(manifest.manifest_sha256) == 64


@pytest.mark.anyio
async def test_get_export_manifest_and_download_flow() -> None:
    repo, tx, _, _, _, _ = build_repo()
    export_id = uuid4()
    now = datetime.now(UTC)

    export_row = ReportExportRow(
        id=export_id,
        institution_id=INSTITUTION_ID,
        requested_by_id=ADMIN_ID,
        report_type="EXAM",
        export_format="JSON",
        status="COMPLETED",
        payload_bytes=b'{"test": "data"}',
        manifest_sha256="b" * 64,
        file_size_bytes=16,
        download_count=0,
        expires_at=now + timedelta(hours=12),
        created_at=now,
    )
    tx.session.scalar.return_value = export_row

    manifest = await repo.get_export_manifest(user_session(ADMIN_ID), export_id)
    assert manifest.export_id == export_id
    assert manifest.status == ExportJobStatus.COMPLETED

    # Download export
    payload, sha, content_type, filename = await repo.download_export(
        user_session(ADMIN_ID), export_id, client_ip="192.168.1.50"
    )
    assert payload == b'{"test": "data"}'
    assert sha == "b" * 64
    assert content_type == "application/json"
    assert export_row.download_count == 1
    tx.session.add.assert_called_once()  # audit record


@pytest.mark.anyio
async def test_download_export_expired_raises_410() -> None:
    repo, tx, _, _, _, _ = build_repo()
    export_id = uuid4()
    now = datetime.now(UTC)

    export_row = ReportExportRow(
        id=export_id,
        institution_id=INSTITUTION_ID,
        requested_by_id=ADMIN_ID,
        report_type="EXAM",
        export_format="JSON",
        status="COMPLETED",
        payload_bytes=b'{"test": "data"}',
        manifest_sha256="b" * 64,
        file_size_bytes=16,
        download_count=0,
        expires_at=now - timedelta(minutes=5),  # expired
        created_at=now - timedelta(hours=25),
    )
    tx.session.scalar.return_value = export_row

    with pytest.raises(ApiError) as exc:
        await repo.download_export(user_session(ADMIN_ID), export_id)
    assert exc.value.status_code == 410
