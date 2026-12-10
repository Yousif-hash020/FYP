from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.attempts import live_requests
from neuroproctor.modules.attempts.models import (
    Attempt,
    AttemptPage,
    Command,
    EventPage,
    JoinRequest,
    LiveRequest,
    LiveRequestBody,
    LiveRequestPage,
    StudentCommand,
)
from neuroproctor.modules.attempts.repository import SQLAttemptsRepository
from neuroproctor.modules.authorization.router import Current, csrf_guard, request_id
from neuroproctor.modules.exams.models import ExamPage

router = APIRouter(prefix="/api/v1/attempts", tags=["attempts"])
Offset = Annotated[int, Query(ge=0, le=10000)]
Limit = Annotated[int, Query(ge=1, le=100)]


def repository(request: Request) -> SQLAttemptsRepository:
    value = request.app.state.attempts_repository
    if value is None:
        raise ApiError("ATTEMPTS_NOT_CONFIGURED", "Attempts are not configured", 503)
    return cast(SQLAttemptsRepository, value)


Repository = Annotated[SQLAttemptsRepository, Depends(repository)]


@router.post(
    "/{attempt_id}/live-requests", response_model=LiveRequest, dependencies=[Depends(csrf_guard)]
)
async def send_live_request(
    attempt_id: UUID, body: LiveRequestBody, request: Request, current: Current, repo: Repository
) -> LiveRequest:
    async with repo.transaction(current, write=True) as tx:
        return await live_requests.create(tx, attempt_id, body, request_id(request))


@router.get("/{attempt_id}/live-requests", response_model=LiveRequestPage)
async def read_live_requests(
    attempt_id: UUID,
    request: Request,
    current: Current,
    repo: Repository,
    offset: Offset = 0,
    limit: Limit = 20,
) -> LiveRequestPage:
    async with repo.transaction(current) as tx:
        return LiveRequestPage(
            items=await live_requests.list_requests(
                tx, attempt_id, offset, limit, request_id(request)
            ),
            offset=offset,
            limit=limit,
        )


@router.post(
    "/{attempt_id}/live-requests/{notice_id}/acknowledge",
    response_model=LiveRequest,
    dependencies=[Depends(csrf_guard)],
)
async def acknowledge_live_request(
    attempt_id: UUID, notice_id: UUID, request: Request, current: Current, repo: Repository
) -> LiveRequest:
    async with repo.transaction(current, write=True) as tx:
        return await live_requests.acknowledge(tx, attempt_id, notice_id, request_id(request))


@router.get("/eligible-exams", response_model=ExamPage)
async def eligible(
    current: Current, repo: Repository, offset: Offset = 0, limit: Limit = 50
) -> ExamPage:
    async with repo.transaction(current) as tx:
        tx.ensure_student()
        await tx.directory.student(tx.access, tx.access.principal.id)
        return ExamPage(
            items=await tx.exams.eligible(tx.access, offset, limit), offset=offset, limit=limit
        )


@router.post("/exams/{exam_id}/join", response_model=Attempt, dependencies=[Depends(csrf_guard)])
async def join(
    exam_id: UUID, body: JoinRequest, request: Request, current: Current, repo: Repository
) -> Attempt:
    async with repo.transaction(current, write=True) as tx:
        return await tx.join(exam_id, request_id(request))


@router.get("", response_model=AttemptPage)
async def list_attempts(
    request: Request,
    current: Current,
    repo: Repository,
    exam_id: UUID | None = None,
    offset: Offset = 0,
    limit: Limit = 50,
) -> AttemptPage:
    async with repo.transaction(current) as tx:
        return AttemptPage(
            items=await tx.list_attempts(exam_id, offset, limit, request_id(request)),
            offset=offset,
            limit=limit,
        )


@router.get("/{attempt_id}", response_model=Attempt)
async def read(attempt_id: UUID, request: Request, current: Current, repo: Repository) -> Attempt:
    async with repo.transaction(current) as tx:
        return await tx.read(attempt_id, request_id(request))


@router.get("/{attempt_id}/history", response_model=EventPage)
async def history(
    attempt_id: UUID,
    request: Request,
    current: Current,
    repo: Repository,
    offset: Offset = 0,
    limit: Limit = 50,
) -> EventPage:
    async with repo.transaction(current) as tx:
        return EventPage(
            items=await tx.history(attempt_id, offset, limit, request_id(request)),
            offset=offset,
            limit=limit,
        )


StudentAction = Literal[
    "check_in", "acknowledge", "ready", "start", "heartbeat", "disconnect", "rejoin", "submit"
]
StaffAction = Literal["approve_alternative", "recover", "end"]


@router.post(
    "/{attempt_id}/student-actions/{action}",
    response_model=Attempt,
    dependencies=[Depends(csrf_guard)],
)
async def student_action(
    attempt_id: UUID,
    action: StudentAction,
    body: StudentCommand,
    request: Request,
    current: Current,
    repo: Repository,
) -> Attempt:
    async with repo.transaction(current, write=True) as tx:
        return await tx.command(attempt_id, action, body, request_id(request), staff=False)


@router.post(
    "/{attempt_id}/staff-actions/{action}",
    response_model=Attempt,
    dependencies=[Depends(csrf_guard)],
)
async def staff_action(
    attempt_id: UUID,
    action: StaffAction,
    body: Command,
    request: Request,
    current: Current,
    repo: Repository,
) -> Attempt:
    async with repo.transaction(current, write=True) as tx:
        return await tx.command(attempt_id, action, body, request_id(request), staff=True)
