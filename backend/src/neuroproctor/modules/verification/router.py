"""Own-attempt verification notice/choice and unavailable scheduling metadata."""

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.router import Current, csrf_guard, request_id
from neuroproctor.modules.verification.api_contracts import VerificationCommand, VerificationView
from neuroproctor.modules.verification.repository import VerificationRepository

router = APIRouter(prefix="/api/v1/verification/attempts", tags=["verification"])


def repository(request: Request) -> VerificationRepository:
    repo = getattr(request.app.state, "verification_repository", None)
    if repo is None:
        raise ApiError("VERIFICATION_UNAVAILABLE", "Verification metadata is unavailable", 503)
    return cast(VerificationRepository, repo)


Repository = Annotated[VerificationRepository, Depends(repository)]


@router.get("/{attempt_id}", response_model=VerificationView)
async def read(
    attempt_id: UUID, current: Current, repo: Repository, request: Request
) -> VerificationView:
    return await repo.read(current, attempt_id, request_id(request))


@router.post(
    "/{attempt_id}/commands", response_model=VerificationView, dependencies=[Depends(csrf_guard)]
)
async def command(
    attempt_id: UUID,
    body: VerificationCommand,
    current: Current,
    repo: Repository,
    request: Request,
) -> VerificationView:
    return await repo.command(current, attempt_id, body, request_id(request))
