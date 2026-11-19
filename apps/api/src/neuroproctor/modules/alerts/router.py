"""API router for real-time assigned-invigilator alerts and recovery streams."""

from datetime import datetime
from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import StreamingResponse

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.alerts.contracts import (
    AcknowledgeAlertRequest,
    AlertQuery,
    AlertSeverity,
    AlertStatus,
    AlertType,
    CreateAlertRequest,
    InvigilatorAlert,
)
from neuroproctor.modules.alerts.repository import AlertRepository
from neuroproctor.modules.authorization.router import Current, csrf_guard

router = APIRouter(prefix="/api/v1/alerts", tags=["alerts"])


def repository(request: Request) -> AlertRepository:
    repo = getattr(request.app.state, "alert_repository", None)
    if repo is None:
        raise ApiError("ALERTS_UNAVAILABLE", "Invigilator alerts service is unavailable", 503)
    return cast(AlertRepository, repo)


Repository = Annotated[AlertRepository, Depends(repository)]


@router.post(
    "/exams/{exam_id}",
    response_model=InvigilatorAlert,
    dependencies=[Depends(csrf_guard)],
)
async def create_alert(
    exam_id: UUID,
    body: CreateAlertRequest,
    current: Current,
    repo: Repository,
) -> InvigilatorAlert:
    """Generate and dispatch a real-time alert for an exam attempt."""
    return await repo.create_alert(current, exam_id, body)


@router.get(
    "/exams/{exam_id}",
    response_model=list[InvigilatorAlert],
)
async def list_alerts(
    exam_id: UUID,
    current: Current,
    repo: Repository,
    status: Annotated[AlertStatus | None, Query()] = None,
    severity: Annotated[AlertSeverity | None, Query()] = None,
    alert_type: Annotated[AlertType | None, Query()] = None,
    since: Annotated[datetime | None, Query()] = None,
    limit: int = Query(default=50, ge=1, le=200),
) -> list[InvigilatorAlert]:
    """Retrieve durable alert history or catch up on missed alerts."""
    query = AlertQuery(
        status=status,
        severity=severity,
        alert_type=alert_type,
        since=since,
        limit=limit,
    )
    return await repo.list_alerts(current, exam_id, query)


@router.post(
    "/{alert_id}/acknowledge",
    response_model=InvigilatorAlert,
    dependencies=[Depends(csrf_guard)],
)
async def acknowledge_alert(
    alert_id: UUID,
    body: AcknowledgeAlertRequest,
    current: Current,
    repo: Repository,
) -> InvigilatorAlert:
    """Acknowledge or dismiss an alert; records invigilator identity and timestamp."""
    return await repo.acknowledge_alert(current, alert_id, body)


@router.get(
    "/exams/{exam_id}/stream",
)
async def stream_alerts(
    exam_id: UUID,
    request: Request,
    current: Current,
    repo: Repository,
    since: Annotated[datetime | None, Query()] = None,
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
) -> StreamingResponse:
    """Authenticated Server-Sent Events (SSE) feed for assigned invigilators."""
    del last_event_id
    await repo.authorize_exam_access(current, exam_id)
    stream = repo.stream_alerts(
        current, exam_id, since=since, is_disconnected=request.is_disconnected
    )
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
