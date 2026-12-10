from __future__ import annotations

import hmac
from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response

from neuroproctor.common.config import Settings
from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.models import (
    Assignment,
    AssignmentPage,
    AuditPage,
    AuthorizationContext,
    GrantRequest,
    Principal,
    StatusRequest,
)
from neuroproctor.modules.authorization.repository import AuthorizationRepository
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.identity.router import _service, _session
from neuroproctor.modules.identity.service import IdentityService

router = APIRouter(prefix="/api/v1/authorization", tags=["authorization"])
Current = Annotated[UserSession, Depends(_session)]


def repository(request: Request) -> AuthorizationRepository:
    resolved = request.app.state.authorization_repository
    if resolved is None:
        raise ApiError(
            "AUTHORIZATION_NOT_CONFIGURED", "Institutional access is not configured", 503
        )
    return cast(AuthorizationRepository, resolved)


Repository = Annotated[AuthorizationRepository, Depends(repository)]


def request_id(request: Request) -> UUID:
    return UUID(request.state.request_id)


async def csrf_guard(
    request: Request,
    current: Current,
    identity: Annotated[IdentityService, Depends(_service)],
    origin: Annotated[str | None, Header()] = None,
    csrf_token: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
) -> None:
    settings = cast(Settings, request.app.state.settings)
    allowed = set(settings.allowed_origins)
    for o in list(allowed):
        if "localhost" in o:
            allowed.add(o.replace("localhost", "127.0.0.1"))
        if "127.0.0.1" in o:
            allowed.add(o.replace("127.0.0.1", "localhost"))
    if origin and origin not in allowed:
        raise ApiError("ORIGIN_DENIED", "Request origin is not allowed", 403)
    if not csrf_token or not hmac.compare_digest(csrf_token.encode(), current.csrf_token.encode()):
        raise ApiError("CSRF_INVALID", "CSRF validation failed", 403)
    await identity.enforce_action_rate(current, "authorization_mutation")


@router.get("/context", response_model=AuthorizationContext)
async def context(current: Current, repo: Repository) -> AuthorizationContext:
    async with repo.transaction(current) as transaction:
        return AuthorizationContext(
            principal=transaction.principal, assignments=transaction.assignments
        )


@router.get("/principals/{principal_id}", response_model=Principal)
async def principal(principal_id: UUID, current: Current, repo: Repository) -> Principal:
    async with repo.transaction(current) as transaction:
        return await transaction.read_principal(principal_id)


@router.get("/assignments", response_model=AssignmentPage)
async def assignments(
    current: Current,
    repo: Repository,
    principal_id: UUID | None = None,
    offset: Annotated[int, Query(ge=0, le=10000)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> AssignmentPage:
    async with repo.transaction(current) as transaction:
        items = await transaction.list_assignments(
            principal_id or transaction.principal.id, offset, limit
        )
        return AssignmentPage(items=items, offset=offset, limit=limit)


@router.post(
    "/assignments", response_model=Assignment, status_code=201, dependencies=[Depends(csrf_guard)]
)
async def grant(
    body: GrantRequest, request: Request, current: Current, repo: Repository
) -> Assignment:
    async with repo.transaction(current, write=True) as transaction:
        return await transaction.grant(body, request_id(request))


@router.delete("/assignments/{assignment_id}", status_code=204, dependencies=[Depends(csrf_guard)])
async def revoke(
    assignment_id: UUID, request: Request, current: Current, repo: Repository
) -> Response:
    async with repo.transaction(current, write=True) as transaction:
        await transaction.revoke(assignment_id, request_id(request))
    return Response(status_code=204)


@router.patch(
    "/principals/{principal_id}/status",
    response_model=Principal,
    dependencies=[Depends(csrf_guard)],
)
async def status(
    principal_id: UUID,
    body: StatusRequest,
    request: Request,
    current: Current,
    repo: Repository,
) -> Principal:
    async with repo.transaction(current, write=True) as transaction:
        return await transaction.set_status(principal_id, body.status, request_id(request))


@router.get("/audit", response_model=AuditPage)
async def audit(
    current: Current,
    repo: Repository,
    offset: Annotated[int, Query(ge=0, le=10000)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> AuditPage:
    async with repo.transaction(current) as transaction:
        return AuditPage(items=await transaction.audit(offset, limit), offset=offset, limit=limit)
