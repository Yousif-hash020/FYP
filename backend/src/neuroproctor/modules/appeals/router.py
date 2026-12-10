"""FastAPI router for human review decisions, student counterevidence, and appeals."""

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.appeals.contracts import (
    AdjudicateAppealRequest,
    ClaimIncidentRequest,
    CreateDecisionRequest,
    IncidentAppealView,
    ReviewDecisionView,
    StudentCounterevidenceView,
    SubmitAppealRequest,
    SubmitCounterevidenceRequest,
)
from neuroproctor.modules.appeals.repository import AppealsRepository
from neuroproctor.modules.authorization.router import Current, csrf_guard

router = APIRouter(prefix="/api/v1/appeals", tags=["appeals"])


def repository(request: Request) -> AppealsRepository:
    repo = getattr(request.app.state, "appeals_repository", None)
    if repo is None:
        raise ApiError("APPEALS_UNAVAILABLE", "Appeals service is unavailable", 503)
    return cast(AppealsRepository, repo)


Repository = Annotated[AppealsRepository, Depends(repository)]


@router.post(
    "/incidents/{incident_id}/claim",
    dependencies=[Depends(csrf_guard)],
)
async def claim_incident(
    incident_id: UUID,
    body: ClaimIncidentRequest,
    current: Current,
    repo: Repository,
) -> dict[str, str]:
    """Claim an unassigned incident in the queue with race protection."""
    await repo.claim_incident(current, incident_id, body)
    return {"status": "CLAIMED", "incident_id": str(incident_id)}


@router.post(
    "/incidents/{incident_id}/decisions",
    response_model=ReviewDecisionView,
    dependencies=[Depends(csrf_guard)],
)
async def submit_decision(
    incident_id: UUID,
    body: CreateDecisionRequest,
    current: Current,
    repo: Repository,
) -> ReviewDecisionView:
    """Submit a formal human review adjudication with mandatory rationale and audit trail."""
    return await repo.submit_decision(current, incident_id, body)


@router.get(
    "/incidents/{incident_id}/decisions",
    response_model=list[ReviewDecisionView],
)
async def list_decisions(
    incident_id: UUID,
    current: Current,
    repo: Repository,
) -> list[ReviewDecisionView]:
    """List historical human review decisions for an incident."""
    return await repo.list_decisions(current, incident_id)


@router.post(
    "/incidents/{incident_id}/counterevidence",
    response_model=StudentCounterevidenceView,
    dependencies=[Depends(csrf_guard)],
)
async def submit_counterevidence(
    incident_id: UUID,
    body: SubmitCounterevidenceRequest,
    current: Current,
    repo: Repository,
) -> StudentCounterevidenceView:
    """Submit student explanation and supporting counterevidence for an incident."""
    return await repo.submit_counterevidence(current, incident_id, body)


@router.get(
    "/incidents/{incident_id}/counterevidence",
    response_model=list[StudentCounterevidenceView],
)
async def list_counterevidence(
    incident_id: UUID,
    current: Current,
    repo: Repository,
) -> list[StudentCounterevidenceView]:
    """List submitted counterevidence statements for an incident."""
    return await repo.list_counterevidence(current, incident_id)


@router.post(
    "/incidents/{incident_id}/appeals",
    response_model=IncidentAppealView,
    dependencies=[Depends(csrf_guard)],
)
async def submit_appeal(
    incident_id: UUID,
    body: SubmitAppealRequest,
    current: Current,
    repo: Repository,
) -> IncidentAppealView:
    """File a formal appeal against a confirmed infraction or escalation."""
    return await repo.submit_appeal(current, incident_id, body)


@router.get(
    "/incidents/{incident_id}/appeals",
    response_model=list[IncidentAppealView],
)
async def list_appeals(
    incident_id: UUID,
    current: Current,
    repo: Repository,
) -> list[IncidentAppealView]:
    """List appeals filed for an incident."""
    return await repo.list_appeals(current, incident_id)


@router.post(
    "/{appeal_id}/adjudicate",
    response_model=IncidentAppealView,
    dependencies=[Depends(csrf_guard)],
)
async def adjudicate_appeal(
    appeal_id: UUID,
    body: AdjudicateAppealRequest,
    current: Current,
    repo: Repository,
) -> IncidentAppealView:
    """Adjudicate an appeal with independent supervisory review guarantee."""
    return await repo.adjudicate_appeal(current, appeal_id, body)
