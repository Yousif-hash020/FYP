from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.router import Current, csrf_guard, request_id
from neuroproctor.modules.exams.models import (
    Exam,
    ExamCreate,
    ExamPage,
    ExamUpdate,
    ParticipantPage,
    PolicyPage,
    PolicyWrite,
    RevisionRequest,
    RosterEnrollment,
)
from neuroproctor.modules.exams.repository import SQLExamsRepository

router = APIRouter(prefix="/api/v1/exams", tags=["exams"])
Offset = Annotated[int, Query(ge=0, le=10000)]
Limit = Annotated[int, Query(ge=1, le=100)]


def repository(request: Request) -> SQLExamsRepository:
    value = request.app.state.exams_repository
    if value is None:
        raise ApiError("EXAMS_NOT_CONFIGURED", "Exams are not configured", 503)
    return cast(SQLExamsRepository, value)


Repository = Annotated[SQLExamsRepository, Depends(repository)]


@router.get("", response_model=ExamPage)
async def list_exams(
    request: Request, current: Current, repo: Repository, offset: Offset = 0, limit: Limit = 50
) -> ExamPage:
    async with repo.transaction(current) as tx:
        return ExamPage(
            items=await tx.list_exams(offset, limit, request_id(request)),
            offset=offset,
            limit=limit,
        )


@router.post("", response_model=Exam, status_code=201, dependencies=[Depends(csrf_guard)])
async def create(body: ExamCreate, request: Request, current: Current, repo: Repository) -> Exam:
    async with repo.transaction(current, write=True) as tx:
        return await tx.create(body, request_id(request))


@router.get("/{exam_id}", response_model=Exam)
async def read(exam_id: UUID, request: Request, current: Current, repo: Repository) -> Exam:
    async with repo.transaction(current) as tx:
        return await tx.read(exam_id, request_id(request))


@router.patch("/{exam_id}", response_model=Exam, dependencies=[Depends(csrf_guard)])
async def update(
    exam_id: UUID, body: ExamUpdate, request: Request, current: Current, repo: Repository
) -> Exam:
    async with repo.transaction(current, write=True) as tx:
        return await tx.update(exam_id, body, request_id(request))


@router.get("/{exam_id}/policies", response_model=PolicyPage)
async def policies(
    exam_id: UUID,
    request: Request,
    current: Current,
    repo: Repository,
    offset: Offset = 0,
    limit: Limit = 50,
) -> PolicyPage:
    async with repo.transaction(current) as tx:
        return PolicyPage(
            items=await tx.policies(exam_id, offset, limit, request_id(request)),
            offset=offset,
            limit=limit,
        )


@router.put("/{exam_id}/policy", response_model=Exam, dependencies=[Depends(csrf_guard)])
async def policy(
    exam_id: UUID, body: PolicyWrite, request: Request, current: Current, repo: Repository
) -> Exam:
    async with repo.transaction(current, write=True) as tx:
        return await tx.policy(exam_id, body.policy, body.expected_revision, request_id(request))


@router.get("/{exam_id}/enrollments", response_model=ParticipantPage)
async def enrollments(
    exam_id: UUID,
    request: Request,
    current: Current,
    repo: Repository,
    offset: Offset = 0,
    limit: Limit = 50,
) -> ParticipantPage:
    async with repo.transaction(current) as tx:
        row = await tx.row(exam_id)
        await tx.access.record_exam_audit("exam.participants.read", exam_id, request_id(request))
        return ParticipantPage(
            principal_ids=await tx.ids(row, False, offset, limit), offset=offset, limit=limit
        )


@router.get("/{exam_id}/invigilators", response_model=ParticipantPage)
async def invigilators(
    exam_id: UUID,
    request: Request,
    current: Current,
    repo: Repository,
    offset: Offset = 0,
    limit: Limit = 50,
) -> ParticipantPage:
    async with repo.transaction(current) as tx:
        row = await tx.row(exam_id)
        await tx.access.record_exam_audit("exam.participants.read", exam_id, request_id(request))
        return ParticipantPage(
            principal_ids=await tx.ids(row, True, offset, limit), offset=offset, limit=limit
        )


@router.put(
    "/{exam_id}/enrollments/{principal_id}", response_model=Exam, dependencies=[Depends(csrf_guard)]
)
async def enroll(
    exam_id: UUID,
    principal_id: UUID,
    body: RevisionRequest,
    request: Request,
    current: Current,
    repo: Repository,
) -> Exam:
    async with repo.transaction(current, write=True) as tx:
        return await tx.member(
            exam_id, principal_id, False, False, body.expected_revision, request_id(request)
        )


@router.delete(
    "/{exam_id}/enrollments/{principal_id}", response_model=Exam, dependencies=[Depends(csrf_guard)]
)
async def unenroll(
    exam_id: UUID,
    principal_id: UUID,
    body: RevisionRequest,
    request: Request,
    current: Current,
    repo: Repository,
) -> Exam:
    async with repo.transaction(current, write=True) as tx:
        return await tx.member(
            exam_id, principal_id, False, True, body.expected_revision, request_id(request)
        )


@router.post(
    "/{exam_id}/roster-enrollment", response_model=Exam, dependencies=[Depends(csrf_guard)]
)
async def roster(
    exam_id: UUID, body: RosterEnrollment, request: Request, current: Current, repo: Repository
) -> Exam:
    async with repo.transaction(current, write=True) as tx:
        return await tx.roster(exam_id, body.roster_id, body.expected_revision, request_id(request))


@router.put(
    "/{exam_id}/invigilators/{principal_id}",
    response_model=Exam,
    dependencies=[Depends(csrf_guard)],
)
async def assign(
    exam_id: UUID,
    principal_id: UUID,
    body: RevisionRequest,
    request: Request,
    current: Current,
    repo: Repository,
) -> Exam:
    async with repo.transaction(current, write=True) as tx:
        return await tx.member(
            exam_id, principal_id, True, False, body.expected_revision, request_id(request)
        )


@router.delete(
    "/{exam_id}/invigilators/{principal_id}",
    response_model=Exam,
    dependencies=[Depends(csrf_guard)],
)
async def unassign(
    exam_id: UUID,
    principal_id: UUID,
    body: RevisionRequest,
    request: Request,
    current: Current,
    repo: Repository,
) -> Exam:
    async with repo.transaction(current, write=True) as tx:
        return await tx.member(
            exam_id, principal_id, True, True, body.expected_revision, request_id(request)
        )


@router.post("/{exam_id}/publish", response_model=Exam, dependencies=[Depends(csrf_guard)])
async def publish(
    exam_id: UUID, body: RevisionRequest, request: Request, current: Current, repo: Repository
) -> Exam:
    async with repo.transaction(current, write=True) as tx:
        return await tx.publish(exam_id, body.expected_revision, request_id(request))


@router.post("/{exam_id}/close", response_model=Exam, dependencies=[Depends(csrf_guard)])
async def close(
    exam_id: UUID, body: RevisionRequest, request: Request, current: Current, repo: Repository
) -> Exam:
    async with repo.transaction(current, write=True) as tx:
        return await tx.close(exam_id, body.expected_revision, request_id(request))
