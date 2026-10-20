"""Enrollment metadata API; no capture route and no vector/image request body."""

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.router import Current, csrf_guard, request_id
from neuroproctor.modules.enrollment.api_contracts import (
    AssistanceDecision,
    AssistancePage,
    ChoiceCommand,
    EnrollmentCommand,
    EnrollmentPolicy,
    EnrollmentView,
    PolicyCreate,
)
from neuroproctor.modules.enrollment.repository import EnrollmentRepository

router = APIRouter(prefix="/api/v1/enrollment", tags=["enrollment"])


def repository(request: Request) -> EnrollmentRepository:
    value = request.app.state.enrollment_repository
    if value is None:
        raise ApiError("ENROLLMENT_NOT_CONFIGURED", "Enrollment service is unavailable", 503)
    return cast(EnrollmentRepository, value)


Repository = Annotated[EnrollmentRepository, Depends(repository)]


@router.get("/policy", response_model=EnrollmentPolicy | None)
async def policy(current: Current, repo: Repository, request: Request) -> EnrollmentPolicy | None:
    return await repo.policy(current, request_id(request))


@router.post(
    "/policies",
    response_model=EnrollmentPolicy,
    status_code=201,
    dependencies=[Depends(csrf_guard)],
)
async def create_policy(
    body: PolicyCreate, current: Current, repo: Repository, request: Request
) -> EnrollmentPolicy:
    return await repo.create_policy(current, body, request_id(request))


@router.get("/me", response_model=EnrollmentView)
async def me(current: Current, repo: Repository, request: Request) -> EnrollmentView:
    return await repo.me(current, request_id(request))


@router.post("/choices", response_model=EnrollmentView, dependencies=[Depends(csrf_guard)])
async def choose(
    body: ChoiceCommand, current: Current, repo: Repository, request: Request
) -> EnrollmentView:
    return await repo.choose(current, body, request_id(request))


@router.post("/withdraw", response_model=EnrollmentView, dependencies=[Depends(csrf_guard)])
async def withdraw(
    body: EnrollmentCommand, current: Current, repo: Repository, request: Request
) -> EnrollmentView:
    return await repo.withdraw(current, body, request_id(request))


@router.post("/assistance", response_model=EnrollmentView, dependencies=[Depends(csrf_guard)])
async def assistance(
    body: EnrollmentCommand, current: Current, repo: Repository, request: Request
) -> EnrollmentView:
    return await repo.assistance(current, body, request_id(request))


@router.get("/assistance", response_model=AssistancePage)
async def queue(
    current: Current,
    repo: Repository,
    request: Request,
    offset: Annotated[int, Query(ge=0, le=10000)] = 0,
    limit: Annotated[int, Query(ge=1, le=20)] = 20,
) -> AssistancePage:
    return await repo.assistance_queue(current, offset, limit, request_id(request))


@router.post(
    "/students/{student_id}/assistance",
    response_model=EnrollmentView,
    dependencies=[Depends(csrf_guard)],
)
async def decision(
    student_id: UUID, body: AssistanceDecision, current: Current, repo: Repository, request: Request
) -> EnrollmentView:
    return await repo.assist_decision(current, student_id, body, request_id(request))


@router.post(
    "/references/{reference_id}/delete",
    response_model=EnrollmentView,
    dependencies=[Depends(csrf_guard)],
)
async def delete(
    reference_id: UUID,
    body: EnrollmentCommand,
    current: Current,
    repo: Repository,
    request: Request,
) -> EnrollmentView:
    return await repo.delete_reference(current, reference_id, body, request_id(request))
