"""API router for visual proctoring observation sessions, ingestion, and queries."""

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.router import Current, csrf_guard
from neuroproctor.modules.observations.contracts import (
    BatchIngestRequest,
    CreateSessionRequest,
    FrameObservation,
    ObservationQuery,
    ObservationSessionView,
    ObservationSummaryView,
    Source,
)
from neuroproctor.modules.observations.repository import ObservationRepository

router = APIRouter(prefix="/api/v1/observations/attempts", tags=["observations"])


def repository(request: Request) -> ObservationRepository:
    repo = getattr(request.app.state, "observation_repository", None)
    if repo is None:
        raise ApiError("OBSERVATIONS_UNAVAILABLE", "Observation service is unavailable", 503)
    return cast(ObservationRepository, repo)


Repository = Annotated[ObservationRepository, Depends(repository)]


@router.post(
    "/{attempt_id}/sessions",
    response_model=ObservationSessionView,
    dependencies=[Depends(csrf_guard)],
)
async def create_session(
    attempt_id: UUID,
    body: CreateSessionRequest,
    current: Current,
    repo: Repository,
) -> ObservationSessionView:
    """Initialize or retrieve active observation session for an attempt."""
    return await repo.create_session(current, attempt_id, body)


@router.post(
    "/{attempt_id}/sessions/{stream_id}/frames",
    dependencies=[Depends(csrf_guard)],
)
async def ingest_frames(
    attempt_id: UUID,
    stream_id: UUID,
    body: BatchIngestRequest,
    current: Current,
    repo: Repository,
) -> dict[str, object]:
    """Ingest a batch of frame observations for an active session."""
    if body.session_id != stream_id:
        raise ApiError("SESSION_ID_MISMATCH", "Body session_id does not match route path", 422)
    count, last_pts = await repo.ingest_frames(current, attempt_id, body)
    return {"status": "INGESTED", "count": count, "last_pts": last_pts}


@router.get(
    "/{attempt_id}",
    response_model=list[FrameObservation],
)
async def list_frames(
    attempt_id: UUID,
    current: Current,
    repo: Repository,
    start_pts: int | None = Query(default=None, ge=0),
    end_pts: int | None = Query(default=None, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    latest: bool = Query(default=False),
    source: Annotated[Source | None, Query()] = None,
    worker_only: bool = Query(default=False),
    min_uncertainty: float | None = Query(default=None, ge=0.0, le=1.0),
) -> list[FrameObservation]:
    """Retrieve frame observations within specified time/uncertainty window."""
    query = ObservationQuery(
        start_pts=start_pts,
        end_pts=end_pts,
        limit=limit,
        latest=latest,
        source=source,
        worker_only=worker_only,
        min_uncertainty=min_uncertainty,
    )
    frames = await repo.list_frames(current, attempt_id, query)
    return list(frames)


@router.get(
    "/{attempt_id}/summary",
    response_model=ObservationSummaryView,
)
async def get_summary(
    attempt_id: UUID,
    current: Current,
    repo: Repository,
) -> ObservationSummaryView:
    """Retrieve aggregate observation metrics for downstream temporal confirmation."""
    return await repo.get_summary(current, attempt_id)
