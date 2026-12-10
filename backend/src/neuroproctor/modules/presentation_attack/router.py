"""Own-attempt PAD choice and unavailable metadata checks; no media ingress."""

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.router import Current, csrf_guard, request_id
from neuroproctor.modules.presentation_attack.api_contracts import PadCommand, PadView
from neuroproctor.modules.presentation_attack.repository import PadRepository

router = APIRouter(prefix="/api/v1/presentation-attack/attempts", tags=["presentation-attack"])


def repository(request: Request) -> PadRepository:
    repo = getattr(request.app.state, "pad_repository", None)
    if repo is None:
        raise ApiError("PAD_UNAVAILABLE", "PAD metadata is unavailable", 503)
    return cast(PadRepository, repo)


Repository = Annotated[PadRepository, Depends(repository)]


@router.get("/{attempt_id}", response_model=PadView)
async def read(attempt_id: UUID, current: Current, repo: Repository, request: Request) -> PadView:
    return await repo.read(current, attempt_id, request_id(request))


@router.post("/{attempt_id}/commands", response_model=PadView, dependencies=[Depends(csrf_guard)])
async def command(
    attempt_id: UUID, body: PadCommand, current: Current, repo: Repository, request: Request
) -> PadView:
    return await repo.command(current, attempt_id, body, request_id(request))
