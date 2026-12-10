"""FastAPI router for access-controlled reports and operational analytics."""

from datetime import datetime
from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.router import Current, csrf_guard
from neuroproctor.modules.reports.contracts import (
    AttemptActivityTimelineReport,
    CreateExportRequest,
    DashboardStatsResponse,
    ExamSummaryReport,
    OperationalAnalyticsReport,
    ReportExportManifest,
    SessionSmartReportResponse,
)
from neuroproctor.modules.reports.repository import ReportRepository

router = APIRouter(prefix="/api/v1/reports", tags=["reports"])


def repository(request: Request) -> ReportRepository:
    repo = getattr(request.app.state, "reports_repository", None)
    if repo is None:
        raise ApiError("REPORTS_UNAVAILABLE", "Reports service is unavailable", 503)
    return cast(ReportRepository, repo)


Repository = Annotated[ReportRepository, Depends(repository)]


@router.get(
    "/dashboard-stats",
    response_model=DashboardStatsResponse,
)
async def get_dashboard_stats(
    current: Current,
    repo: Repository,
) -> DashboardStatsResponse:
    """Retrieve genuine institutional session metrics for reports dashboard."""
    return await repo.get_dashboard_stats(current)


@router.get(
    "/sessions/{session_identifier}",
    response_model=SessionSmartReportResponse,
)
async def get_session_smart_report(
    session_identifier: str,
    current: Current,
    repo: Repository,
) -> SessionSmartReportResponse:
    """Retrieve a smart, status-specific examination session report."""
    return await repo.get_session_smart_report(current, session_identifier)


@router.get(
    "/exams/{exam_id}",
    response_model=ExamSummaryReport,
)
async def get_exam_summary_report(
    exam_id: UUID,
    current: Current,
    repo: Repository,
) -> ExamSummaryReport:
    """Retrieve an aggregated institutional report for an examination."""
    return await repo.get_exam_summary_report(current, exam_id)


@router.get(
    "/attempts/{attempt_id}",
    response_model=AttemptActivityTimelineReport,
)
async def get_attempt_activity_timeline_report(
    attempt_id: UUID,
    current: Current,
    repo: Repository,
) -> AttemptActivityTimelineReport:
    """Retrieve an attempt activity timeline reconciling AI observations and human outcomes."""
    return await repo.get_attempt_activity_timeline_report(current, attempt_id)


@router.get(
    "/analytics",
    response_model=OperationalAnalyticsReport,
)
async def get_operational_analytics_report(
    current: Current,
    repo: Repository,
    start_time: Annotated[datetime | None, Query()] = None,
    end_time: Annotated[datetime | None, Query()] = None,
) -> OperationalAnalyticsReport:
    """Retrieve institutional operational analytics on review latency and AI false-alarm rates."""
    return await repo.get_operational_analytics_report(current, start_time, end_time)


@router.post(
    "/exports",
    response_model=ReportExportManifest,
    dependencies=[Depends(csrf_guard)],
)
async def create_export(
    body: CreateExportRequest,
    current: Current,
    repo: Repository,
) -> ReportExportManifest:
    """Request a verifiable CSV or JSON report export job."""
    return await repo.create_export(current, body)


@router.get(
    "/exports/{export_id}",
    response_model=ReportExportManifest,
)
async def get_export_manifest(
    export_id: UUID,
    current: Current,
    repo: Repository,
) -> ReportExportManifest:
    """Get the cryptographic manifest and status for a report export artifact."""
    return await repo.get_export_manifest(current, export_id)


@router.get(
    "/exports/{export_id}/download",
)
async def download_export(
    export_id: UUID,
    request: Request,
    current: Current,
    repo: Repository,
) -> Response:
    """Download an exported report artifact with audit logging and integrity headers."""
    client_ip = request.client.host if request.client else None
    data, sha256, content_type, filename = await repo.download_export(current, export_id, client_ip)

    headers = {
        "Content-Disposition": f'attachment; filename="{filename}"',
        "X-Manifest-Sha256": sha256,
        "Cache-Control": "no-store, no-cache, must-revalidate, private",
    }
    return Response(content=data, media_type=content_type, headers=headers)
