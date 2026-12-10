"""Cookie-authorized metadata API. Recording and replay bytes use a separate service."""

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.router import Current, csrf_guard, request_id
from neuroproctor.modules.evidence.models import (
    EvidenceSegment,
    Recording,
    RecordingCommand,
    RecordingCreate,
    RecordingHold,
    RecordingNotice,
    RecordingPage,
    ReplayGrant,
)
from neuroproctor.modules.evidence.observation_port import RecordingObserver
from neuroproctor.modules.evidence.repository import RecordingRepository

router = APIRouter(prefix="/api/v1/evidence", tags=["evidence"])


def repository(request: Request) -> RecordingRepository:
    resolved = request.app.state.evidence_repository
    if resolved is None:
        raise ApiError("RECORDING_NOT_CONFIGURED", "Private recording service is unavailable", 503)
    return cast(RecordingRepository, resolved)


Repository = Annotated[RecordingRepository, Depends(repository)]


@router.get("/attempts/{attempt_id}/recording-status", response_model=list[RecordingNotice])
async def student_status(
    attempt_id: UUID, current: Current, repo: Repository
) -> list[RecordingNotice]:
    return await repo.student_status(current, attempt_id)


@router.post(
    "/attempts/{attempt_id}/recordings",
    response_model=Recording,
    dependencies=[Depends(csrf_guard)],
)
async def create(
    attempt_id: UUID, body: RecordingCreate, request: Request, current: Current, repo: Repository
) -> Recording:
    # A configured worker must accept this bounded job. A metadata row alone is
    # REQUESTED, never evidence that a source has actually been recorded.
    dispatcher = request.app.state.evidence_dispatcher
    if dispatcher is None:
        raise ApiError("RECORDING_NOT_CONFIGURED", "Private recording worker is unavailable", 503)
    row = await repo.create(current, attempt_id, body, request_id(request))
    await dispatcher.start(current, row)
    camera = cast(RecordingObserver | None, getattr(request.app.state, "camera_dispatcher", None))
    if camera is not None:
        await camera.start(current, row)
    return row


@router.get("/attempts/{attempt_id}/recordings", response_model=RecordingPage)
async def listing(
    attempt_id: UUID,
    exam_id: UUID,
    request: Request,
    current: Current,
    repo: Repository,
    offset: Annotated[int, Query(ge=0, le=10000)] = 0,
    limit: Annotated[int, Query(ge=1, le=10)] = 10,
) -> RecordingPage:
    items = await repo.listing(current, attempt_id, exam_id, offset, limit, request_id(request))
    return RecordingPage(items=items, offset=offset, limit=limit)


@router.get("/recordings/{recording_id}", response_model=Recording)
async def read(
    recording_id: UUID, request: Request, current: Current, repo: Repository
) -> Recording:
    return await repo.read(current, recording_id, request_id(request))


@router.post(
    "/recordings/{recording_id}/stop", response_model=Recording, dependencies=[Depends(csrf_guard)]
)
async def stop(
    recording_id: UUID, body: RecordingCommand, request: Request, current: Current, repo: Repository
) -> Recording:
    row = await repo.command(current, recording_id, "stop", body, request_id(request))
    camera = cast(RecordingObserver | None, getattr(request.app.state, "camera_dispatcher", None))
    if camera is not None:
        await camera.stop(row.id)
    return row


@router.post(
    "/recordings/{recording_id}/hold", response_model=Recording, dependencies=[Depends(csrf_guard)]
)
async def hold(
    recording_id: UUID, body: RecordingHold, request: Request, current: Current, repo: Repository
) -> Recording:
    return await repo.command(current, recording_id, "hold", body, request_id(request))


@router.post(
    "/recordings/{recording_id}/delete",
    response_model=Recording,
    dependencies=[Depends(csrf_guard)],
)
async def delete(
    recording_id: UUID, body: RecordingCommand, request: Request, current: Current, repo: Repository
) -> Recording:
    row = await repo.command(current, recording_id, "delete", body, request_id(request))
    camera = cast(RecordingObserver | None, getattr(request.app.state, "camera_dispatcher", None))
    if camera is not None:
        await camera.stop(row.id)
    dispatcher = request.app.state.evidence_dispatcher
    if dispatcher is None:
        raise ApiError("RECORDING_NOT_CONFIGURED", "Private deletion worker is unavailable", 503)
    await dispatcher.delete(current, row)
    return await repo.read(current, recording_id, request_id(request))


@router.get("/recordings/{recording_id}/segments", response_model=list[EvidenceSegment])
async def segments(
    recording_id: UUID, request: Request, current: Current, repo: Repository
) -> list[EvidenceSegment]:
    return await repo.segments(current, recording_id, request_id(request))


@router.post(
    "/recordings/{recording_id}/segments/{segment_id}/replay",
    response_model=ReplayGrant,
    dependencies=[Depends(csrf_guard)],
)
async def replay(
    recording_id: UUID, segment_id: UUID, request: Request, current: Current, repo: Repository
) -> ReplayGrant:
    return await repo.replay(current, recording_id, segment_id, request_id(request))
