from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from neuroproctor.modules.reports.contracts import (
    AISignalSummary,
    AppealSummary,
    AttemptActivityTimelineReport,
    ContinuityEventSummary,
    CounterevidenceSummary,
    CreateExportRequest,
    ExamSummaryReport,
    ExportFormat,
    ExportJobStatus,
    HumanReviewSummary,
    OperationalAnalyticsReport,
    ReportExportManifest,
    ReportScopeType,
)


def test_create_export_request_validation() -> None:
    exam_id = uuid4()
    att_id = uuid4()

    # Valid EXAM export request
    req1 = CreateExportRequest(
        report_type=ReportScopeType.EXAM,
        format=ExportFormat.JSON,
        exam_id=exam_id,
    )
    assert req1.exam_id == exam_id

    # EXAM without exam_id raises validation error
    with pytest.raises(ValidationError):
        CreateExportRequest(
            report_type=ReportScopeType.EXAM,
            format=ExportFormat.CSV,
        )

    # ATTEMPT without attempt_id raises validation error
    with pytest.raises(ValidationError):
        CreateExportRequest(
            report_type=ReportScopeType.ATTEMPT,
            format=ExportFormat.JSON,
        )

    # Valid ATTEMPT export request
    req2 = CreateExportRequest(
        report_type=ReportScopeType.ATTEMPT,
        format=ExportFormat.CSV,
        attempt_id=att_id,
    )
    assert req2.attempt_id == att_id

    # Valid INSTITUTION_ANALYTICS request without IDs
    req3 = CreateExportRequest(
        report_type=ReportScopeType.INSTITUTION_ANALYTICS,
        format=ExportFormat.JSON,
    )
    assert req3.report_type == ReportScopeType.INSTITUTION_ANALYTICS


def test_exam_summary_report_contract() -> None:
    now = datetime.now(UTC)
    report = ExamSummaryReport(
        exam_id=uuid4(),
        exam_title="Computer Science 101 Final Exam",
        time_window_start=now,
        time_window_end=now,
        total_enrolled=150,
        total_attempts=142,
        active_attempts=0,
        completed_attempts=142,
        ai_flags_count=12,
        verified_anomalies_count=2,
        dismissed_flags_count=8,
        pending_review_count=2,
        appeals_count=1,
        upheld_appeals_count=1,
        overturned_appeals_count=0,
        generated_at=now,
    )
    assert report.total_enrolled == 150
    assert report.ai_flags_count == 12
    assert (
        "AI observations reflect unadjudicated statistical anomalies" in report.distinction_notice
    )


def test_attempt_activity_timeline_report_contract() -> None:
    now = datetime.now(UTC)
    student_id = uuid4()
    exam_id = uuid4()
    att_id = uuid4()

    report = AttemptActivityTimelineReport(
        attempt_id=att_id,
        exam_id=exam_id,
        student_id=student_id,
        student_name="Candidate John Doe",
        status="SUBMITTED",
        started_at=now,
        ended_at=now,
        duration_seconds=3600.0,
        continuity_events=[
            ContinuityEventSummary(
                stream_id=str(att_id),
                event_type="DISCONNECTED",
                timestamp=now,
                details={"reason": "network timeout"},
            )
        ],
        ai_signals=[
            AISignalSummary(
                signal_type="TEMPORAL_SIGNAL",
                timestamp=now,
                confidence=0.88,
                uncertainty=0.12,
                model_version="v2.1",
            )
        ],
        human_reviews=[
            HumanReviewSummary(
                reviewer_id=uuid4(),
                decision="DISMISS",
                rationale="Candidate reached for authorized water bottle on side table.",
                decided_at=now,
                legal_hold=False,
            )
        ],
        counterevidence=[
            CounterevidenceSummary(
                statement="I was adjusting my desk lamp due to glare.",
                submitted_at=now,
                has_attachment=False,
            )
        ],
        appeals=[
            AppealSummary(
                appeal_id=uuid4(),
                grounds="Decision was made under mistaken lighting inference.",
                status="OVERTURNED",
                supervisory_rationale=(
                    "Overturned upon independent review of lamp glare counterevidence."
                ),
                decided_at=now,
            )
        ],
        verdict_summary="CLEARED_ON_APPEAL",
        generated_at=now,
    )
    assert len(report.continuity_events) == 1
    assert len(report.ai_signals) == 1
    assert len(report.human_reviews) == 1
    assert report.verdict_summary == "CLEARED_ON_APPEAL"


def test_operational_analytics_contract() -> None:
    now = datetime.now(UTC)
    analytics = OperationalAnalyticsReport(
        institution_id=uuid4(),
        time_window_start=now,
        time_window_end=now,
        total_ai_flags_generated=100,
        total_human_reviews_completed=90,
        false_alarm_rate=0.75,
        anomaly_confirmation_rate=0.20,
        mean_review_latency_seconds=345.5,
        total_appeals=8,
        appeal_overturn_rate=0.25,
        generated_at=now,
    )
    assert analytics.false_alarm_rate == 0.75
    assert analytics.anomaly_confirmation_rate == 0.20


def test_report_export_manifest_hash_length() -> None:
    now = datetime.now(UTC)
    manifest = ReportExportManifest(
        export_id=uuid4(),
        institution_id=uuid4(),
        requested_by_id=uuid4(),
        report_type=ReportScopeType.EXAM,
        format=ExportFormat.JSON,
        status=ExportJobStatus.COMPLETED,
        manifest_sha256="a" * 64,
        file_size_bytes=1024,
        expires_at=now,
        created_at=now,
    )
    assert len(manifest.manifest_sha256) == 64

    with pytest.raises(ValidationError):
        ReportExportManifest(
            export_id=uuid4(),
            institution_id=uuid4(),
            requested_by_id=uuid4(),
            report_type=ReportScopeType.EXAM,
            format=ExportFormat.JSON,
            status=ExportJobStatus.COMPLETED,
            manifest_sha256="invalid_short_hash",
            file_size_bytes=1024,
            expires_at=now,
            created_at=now,
        )
