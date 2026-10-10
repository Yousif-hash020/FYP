import asyncio
import logging
from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, WebSocket

from neuroproctor.common.config import Settings
from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.router import Current, csrf_guard, request_id
from neuroproctor.modules.media.contracts import MediaGrant, MediaGrantRequest
from neuroproctor.modules.media.control import LiveKitControl
from neuroproctor.modules.media.repository import SQLMediaRepository
from neuroproctor.modules.media.signaling import SignalingGateway

router = APIRouter(prefix="/api/v1/media", tags=["media"])


def repository(request: Request) -> SQLMediaRepository:
    repo = request.app.state.media_repository
    if repo is None:
        raise ApiError("MEDIA_NOT_CONFIGURED", "Media service is not configured", 503)
    return cast(SQLMediaRepository, repo)


Repository = Annotated[SQLMediaRepository, Depends(repository)]


@router.post(
    "/attempts/{attempt_id}/grants", response_model=MediaGrant, dependencies=[Depends(csrf_guard)]
)
async def issue(
    attempt_id: UUID, body: MediaGrantRequest, request: Request, current: Current, repo: Repository
) -> MediaGrant:
    return await repo.issue(current, attempt_id, body, request_id(request))


@router.get("/grants/{grant_id}", response_model=MediaGrant)
async def read(grant_id: UUID, request: Request, current: Current, repo: Repository) -> MediaGrant:
    return await repo.read(current, grant_id, request_id(request))


@router.get("/grants/{grant_id}/rtc/validate", response_model=None)
async def validate_signaling(
    grant_id: UUID, request: Request, current: Current, repo: Repository
) -> None:
    # SDK probes this URL after a failed upgrade. A generic 404 is interpreted as
    # an unsupported server version and triggers protocol fallback/retry loops.
    # This is never an admission or authentication bypass: fresh cookie-authorized
    # WebSocket grants are required and failed upgrades terminate with HTTP 403.
    await repo.read(current, grant_id, request_id(request))
    raise ApiError("MEDIA_SIGNAL_UNAVAILABLE", "A fresh media connection is required", 403)


@router.delete("/grants/{grant_id}", status_code=204, dependencies=[Depends(csrf_guard)])
async def revoke(grant_id: UUID, request: Request, current: Current, repo: Repository) -> Response:
    room = await repo.revoke(current, grant_id, request_id(request))
    gateway = cast(SignalingGateway, request.app.state.media_gateway)
    await asyncio.to_thread(gateway.leases.request, grant_id)
    await cast(LiveKitControl, request.app.state.media_control).remove(room, grant_id)
    await asyncio.to_thread(gateway.leases.acknowledged, grant_id)
    return Response(status_code=204)


@router.websocket("/grants/{grant_id}/rtc")
async def signaling(browser: WebSocket, grant_id: UUID) -> None:
    settings = cast(Settings, browser.app.state.settings)
    gateway = cast(SignalingGateway | None, browser.app.state.media_gateway)
    cookie = browser.cookies.get("np_session")
    if not cookie or browser.headers.get("origin") not in settings.allowed_origins:
        await browser.close(code=1008, reason="Access is not permitted")
        return
    if gateway is None:
        await browser.close(code=1013, reason="Media service is unavailable")
        return
    try:
        await gateway.serve(browser, grant_id, cookie)
    except ApiError as exc:
        logging.getLogger("neuroproctor.media").warning("media_access_denied code=%s", exc.code)
        if browser.application_state.value != 2:
            await browser.close(code=1008, reason="Access is no longer permitted")
