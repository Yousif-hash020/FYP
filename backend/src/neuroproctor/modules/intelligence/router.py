"""FastAPI router for evidence-grounded session intelligence and Q&A."""

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.router import Current, csrf_guard
from neuroproctor.modules.intelligence.contracts import (
    GenerateSummaryRequest,
    QuestionAnsweringRequest,
    QuestionAnsweringResponse,
    SessionSummaryView,
)
from neuroproctor.modules.intelligence.repository import IntelligenceRepository

router = APIRouter(prefix="/api/v1/intelligence", tags=["intelligence"])


def repository(request: Request) -> IntelligenceRepository:
    repo = getattr(request.app.state, "intelligence_repository", None)
    if repo is None:
        raise ApiError(
            "INTELLIGENCE_UNAVAILABLE", "Session intelligence service is unavailable", 503
        )
    return cast(IntelligenceRepository, repo)


Repository = Annotated[IntelligenceRepository, Depends(repository)]


@router.post(
    "/attempts/{attempt_id}/summary",
    response_model=SessionSummaryView,
    dependencies=[Depends(csrf_guard)],
)
async def generate_or_get_summary(
    attempt_id: UUID,
    body: GenerateSummaryRequest,
    current: Current,
    repo: Repository,
) -> SessionSummaryView:
    """Generate or retrieve a cached evidence-grounded summary for an examination attempt."""
    return await repo.generate_or_get_summary(current, attempt_id, body)


@router.post(
    "/attempts/{attempt_id}/qa",
    response_model=QuestionAnsweringResponse,
    dependencies=[Depends(csrf_guard)],
)
async def answer_question(
    attempt_id: UUID,
    body: QuestionAnsweringRequest,
    current: Current,
    repo: Repository,
) -> QuestionAnsweringResponse:
    """Answer a factual question about the attempt citing authenticated system logs."""
    return await repo.answer_question(current, attempt_id, body)
