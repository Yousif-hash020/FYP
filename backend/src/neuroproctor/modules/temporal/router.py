(
    """API router for temporal monitoring policies, """
    """sliding-window rule evaluation, and review signals."""
)

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.router import Current, csrf_guard
from neuroproctor.modules.temporal.contracts import (
    RuleType,
    SignalSeverity,
    SignalStatus,
    TemporalEvaluationRequest,
    TemporalEvaluationResult,
    TemporalMonitoringPolicy,
    TemporalSignal,
    TemporalSignalQuery,
    TemporalSummaryView,
)
from neuroproctor.modules.temporal.repository import TemporalRepository

router = APIRouter(prefix="/api/v1/temporal", tags=["temporal"])


def repository(request: Request) -> TemporalRepository:
    repo = getattr(request.app.state, "temporal_repository", None)
    if repo is None:
        raise ApiError("TEMPORAL_UNAVAILABLE", "Temporal monitoring service is unavailable", 503)
    return cast(TemporalRepository, repo)


Repository = Annotated[TemporalRepository, Depends(repository)]


@router.get(
    "/exams/{exam_id}/policy",
    response_model=TemporalMonitoringPolicy,
)
async def get_exam_policy(
    exam_id: UUID,
    current: Current,
    repo: Repository,
) -> TemporalMonitoringPolicy:
    """Retrieve active temporal monitoring policy for an exam."""
    return await repo.get_policy(current, exam_id)


@router.put(
    "/exams/{exam_id}/policy",
    response_model=TemporalMonitoringPolicy,
    dependencies=[Depends(csrf_guard)],
)
async def put_exam_policy(
    exam_id: UUID,
    body: TemporalMonitoringPolicy,
    current: Current,
    repo: Repository,
) -> TemporalMonitoringPolicy:
    """Declare or update versioned temporal monitoring rules for an exam (staff only)."""
    return await repo.put_policy(current, exam_id, body)


@router.post(
    "/attempts/{attempt_id}/evaluate",
    response_model=TemporalEvaluationResult,
    dependencies=[Depends(csrf_guard)],
)
async def evaluate_attempt(
    attempt_id: UUID,
    body: TemporalEvaluationRequest,
    current: Current,
    repo: Repository,
) -> TemporalEvaluationResult:
    """Evaluate declarative monitoring rules across recorded observation frames."""
    return await repo.evaluate_attempt(current, attempt_id, body)


@router.get(
    "/attempts/{attempt_id}/signals",
    response_model=list[TemporalSignal],
)
async def get_attempt_signals(
    attempt_id: UUID,
    current: Current,
    repo: Repository,
    rule_type: Annotated[RuleType | None, Query()] = None,
    severity: Annotated[SignalSeverity | None, Query()] = None,
    status: Annotated[SignalStatus | None, Query()] = None,
    start_pts: Annotated[int | None, Query(ge=0)] = None,
    end_pts: Annotated[int | None, Query(ge=0)] = None,
) -> list[TemporalSignal]:
    """Query explainable review signals generated for an attempt."""
    query = TemporalSignalQuery(
        rule_type=rule_type,
        severity=severity,
        status=status,
        start_pts=start_pts,
        end_pts=end_pts,
    )
    return await repo.get_signals(current, attempt_id, query)


@router.get(
    "/attempts/{attempt_id}/summary",
    response_model=TemporalSummaryView,
)
async def get_attempt_summary(
    attempt_id: UUID,
    current: Current,
    repo: Repository,
) -> TemporalSummaryView:
    """Retrieve aggregated temporal signals and stream interruption metrics."""
    return await repo.get_summary(current, attempt_id)
