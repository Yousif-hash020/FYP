"""API router for incident lifecycle, reviewer actions, and chain of custody verification."""

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.router import Current, csrf_guard
from neuroproctor.modules.incidents.contracts import (
    AppendActionRequest,
    ChainVerificationResult,
    CreateIncidentRequest,
    IncidentQuery,
    IncidentSeverity,
    IncidentStatus,
    IncidentType,
    IncidentView,
)
from neuroproctor.modules.incidents.repository import IncidentRepository

router = APIRouter(prefix="/api/v1/incidents", tags=["incidents"])


def repository(request: Request) -> IncidentRepository:
    repo = getattr(request.app.state, "incident_repository", None)
    if repo is None:
        raise ApiError("INCIDENTS_UNAVAILABLE", "Incident management service is unavailable", 503)
    return cast(IncidentRepository, repo)


Repository = Annotated[IncidentRepository, Depends(repository)]


@router.post(
    "/attempts/{attempt_id}",
    response_model=IncidentView,
    dependencies=[Depends(csrf_guard)],
)
async def create_incident(
    attempt_id: UUID,
    body: CreateIncidentRequest,
    current: Current,
    repo: Repository,
) -> IncidentView:
    """Create a new reviewable incident for an attempt (staff only)."""
    return await repo.create_incident(current, attempt_id, body)


@router.get(
    "/attempts/{attempt_id}",
    response_model=list[IncidentView],
)
async def list_incidents(
    attempt_id: UUID,
    current: Current,
    repo: Repository,
    status: Annotated[IncidentStatus | None, Query()] = None,
    severity: Annotated[IncidentSeverity | None, Query()] = None,
    incident_type: Annotated[IncidentType | None, Query()] = None,
    legal_hold: Annotated[bool | None, Query()] = None,
) -> list[IncidentView]:
    """List reviewable incidents for an attempt."""
    query = IncidentQuery(
        status=status,
        severity=severity,
        incident_type=incident_type,
        legal_hold=legal_hold,
    )
    return await repo.list_incidents(current, attempt_id, query)


@router.get(
    "/{incident_id}",
    response_model=IncidentView,
)
async def get_incident(
    incident_id: UUID,
    current: Current,
    repo: Repository,
) -> IncidentView:
    """Retrieve full incident details including all audit actions in chain of custody."""
    view = await repo.get_incident(current, incident_id)
    if view is None:
        raise ApiError("RESOURCE_NOT_FOUND", "Incident not found", 404)
    return view


@router.post(
    "/{incident_id}/actions",
    response_model=IncidentView,
    dependencies=[Depends(csrf_guard)],
)
async def append_action(
    incident_id: UUID,
    body: AppendActionRequest,
    current: Current,
    repo: Repository,
) -> IncidentView:
    """Append a human reviewer action, status transition, or note to the chain of custody."""
    return await repo.append_action(current, incident_id, body)


@router.get(
    "/{incident_id}/chain",
    response_model=ChainVerificationResult,
)
async def verify_chain(
    incident_id: UUID,
    current: Current,
    repo: Repository,
) -> ChainVerificationResult:
    """Verify the cryptographic SHA-256 hash chain of the incident actions."""
    return await repo.verify_chain(current, incident_id)
