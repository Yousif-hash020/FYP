import asyncio
import json
import logging
from typing import Annotated, Any, Literal, cast
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request, Response, WebSocket, WebSocketDisconnect

from neuroproctor.common.config import Settings
from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.router import Current, csrf_guard, request_id
from neuroproctor.modules.media.contracts import MediaGrant, MediaGrantRequest
from neuroproctor.modules.media.control import LiveKitControl
from neuroproctor.modules.media.repository import SQLMediaRepository
from neuroproctor.modules.media.signaling import SignalingGateway

router = APIRouter(prefix="/api/v1/media", tags=["media"])
logger = logging.getLogger("neuroproctor.media")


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


# =============================================================================
# Invigilator Mobile Camera Pairing & WebRTC Streaming Hub
# =============================================================================

from pydantic import BaseModel, Field
from neuroproctor.modules.media.mobile_pairing import MobilePairingService
from neuroproctor.modules.media.webrtc_hub import WebRTCRelayHub
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.demo_university.models import DemoGroupSessionRow
from sqlalchemy import select


class ClaimPairingRequest(BaseModel):
    pair_token: str = Field(min_length=3, max_length=120)
    device_id: str = Field(min_length=3, max_length=120)
    device_label: str = Field(default="Mobile Camera", max_length=120)
    facing_mode: str = Field(default="environment", max_length=32)


class UpdateStreamMetricsRequest(BaseModel):
    stream_ticket: str = Field(min_length=10)
    fps: float | None = None
    width: int | None = None
    height: int | None = None
    status: str | None = None


def _resolve_session_for_invigilator(current: Current, session_id: UUID) -> tuple[str, str, str, UUID]:
    """Ensures caller is authorized to monitor session (assigned invigilator or university admin).

    Returns: (session_title, exam_title, invigilator_name, institution_id)
    """
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        gs = session.scalar(select(DemoGroupSessionRow).where(DemoGroupSessionRow.id == session_id))
        if not gs:
            raise ApiError("SESSION_NOT_FOUND", f"Group examination session {session_id} not found", 404)

        # Multi-tenant institution isolation
        if current.institution_id and current.institution_id != gs.institution_id:
            raise ApiError("ACCESS_DENIED", "Cross-institution examination access is prohibited", 403)

        # Authorization check: Admin has global access; Invigilator must be assigned
        if current.role not in ("university_admin", "admin", "superadmin"):
            # Check invigilator match
            is_assigned = (
                str(gs.primary_invigilator_id) == str(current.subject)
                or getattr(current, "email", None) == getattr(gs, "primary_invigilator_email", None)
            )
            if not is_assigned:
                raise ApiError(
                    "AUTHORIZATION_DENIED",
                    "Invigilator is not assigned to this examination group session",
                    403,
                )

        return gs.title, gs.exam_title, gs.primary_invigilator_name, gs.institution_id


@router.post(
    "/group-sessions/{group_session_id}/mobile-pairing",
    dependencies=[Depends(csrf_guard)],
)
async def create_mobile_pairing(group_session_id: UUID, current: Current, request: Request) -> dict[str, Any]:
    """Generate a temporary, session-bound mobile camera pairing token and 6-digit code."""
    session_title, exam_title, invigilator_name, inst_id = _resolve_session_for_invigilator(current, group_session_id)
    service = MobilePairingService.get_instance()
    record = await service.create_pairing(
        group_session_id=group_session_id,
        institution_id=inst_id,
        invigilator_id=UUID(str(current.subject)) if isinstance(current.subject, (UUID, str)) and len(str(current.subject)) == 36 else uuid4(),
        invigilator_name=invigilator_name,
        session_title=session_title,
        exam_title=exam_title,
    )
    base_url = str(request.base_url).rstrip("/")
    pair_url = f"{base_url}/mobile-camera?pair_token={record.pair_token}&session_id={group_session_id}"
    lan_ip = service.get_lan_ip()
    lan_url = f"http://{lan_ip}:5173/mobile-camera?pair_token={record.pair_token}&session_id={group_session_id}"
    return {
        **record.to_dict(),
        "pairing_url": pair_url,
        "lan_pairing_url": lan_url,
        "ice_servers": [
            {"urls": "stun:stun.l.google.com:19302"},
            {"urls": "stun:stun1.l.google.com:19302"},
        ],
    }


@router.get("/group-sessions/{group_session_id}/mobile-pairing")
async def get_mobile_pairing_status(group_session_id: UUID, current: Current) -> dict[str, Any]:
    """Retrieve active mobile camera connection status and pairing state for an assigned session."""
    _resolve_session_for_invigilator(current, group_session_id)
    service = MobilePairingService.get_instance()
    record = await service.get_active_session_pairing(group_session_id)
    if not record:
        return {"paired": False, "status": "DISCONNECTED", "group_session_id": str(group_session_id)}
    return {
        "paired": True,
        **record.to_dict(),
    }


@router.delete(
    "/group-sessions/{group_session_id}/mobile-pairing",
    status_code=204,
    dependencies=[Depends(csrf_guard)],
)
async def revoke_mobile_pairing(group_session_id: UUID, current: Current) -> Response:
    """Revoke active mobile camera pairing and immediately disconnect the phone stream."""
    _resolve_session_for_invigilator(current, group_session_id)
    service = MobilePairingService.get_instance()
    await service.revoke_pairing(group_session_id)
    return Response(status_code=204)


@router.get("/mobile-pairing/verify")
async def verify_mobile_pairing(
    request: Request,
    pair_token: str | None = None,
    pair_code: str | None = None,
) -> dict[str, Any]:
    """Public verification endpoint called by the mobile camera browser to validate pairing credentials."""
    identifier = pair_token or pair_code
    if not identifier:
        raise ApiError("INVALID_ARGUMENT", "Pairing token or code must be provided", 400)
    service = MobilePairingService.get_instance()
    client_ip = request.client.host if request.client else None
    try:
        record = await service.get_by_token_or_code(identifier, client_ip=client_ip)
    except ValueError as e:
        if "RATE_LIMITED" in str(e):
            raise ApiError("RATE_LIMITED", str(e), 429) from e
        raise ApiError("INVALID_PAIRING", str(e), 400) from e

    if not record:
        raise ApiError("PAIRING_NOT_FOUND", "Mobile pairing invitation code is invalid or expired", 404)
    return record.to_public_dict()


@router.post("/mobile-pairing/claim")
async def claim_mobile_pairing(body: ClaimPairingRequest, request: Request) -> dict[str, Any]:
    """Mobile device claims the pairing token and receives a session-bound streaming ticket."""
    service = MobilePairingService.get_instance()
    client_ip = request.client.host if request.client else None
    try:
        record, stream_ticket = await service.claim_pairing(
            identifier=body.pair_token,
            device_id=body.device_id,
            device_label=body.device_label,
            facing_mode=body.facing_mode,
            client_ip=client_ip,
        )
    except ValueError as e:
        msg = str(e)
        code = "PAIRING_INVALID"
        status_code = 400
        if "RATE_LIMITED" in msg:
            code = "RATE_LIMITED"
            status_code = 429
        elif "ALREADY_CLAIMED" in msg:
            code = "ALREADY_CLAIMED"
            status_code = 409
        elif "EXPIRED" in msg:
            code = "PAIRING_EXPIRED"
            status_code = 410
        elif "REVOKED" in msg:
            code = "PAIRING_REVOKED"
            status_code = 403
        raise ApiError(code, msg, status_code) from e

    return {
        "success": True,
        "stream_ticket": stream_ticket,
        "group_session_id": str(record.group_session_id),
        "status": record.status,
        "ice_servers": [
            {"urls": "stun:stun.l.google.com:19302"},
            {"urls": "stun:stun1.l.google.com:19302"},
        ],
    }


@router.post("/mobile-pairing/metrics")
async def update_mobile_stream_metrics(body: UpdateStreamMetricsRequest) -> dict[str, Any]:
    """Heartbeat and telemetry metrics pushed by the mobile camera during streaming."""
    service = MobilePairingService.get_instance()
    record = await service.update_stream_metrics(
        body.stream_ticket,
        fps=body.fps,
        width=body.width,
        height=body.height,
        status=cast(Any, body.status) if body.status else None,
    )
    if not record:
        raise ApiError("INVALID_TICKET", "Stream ticket is invalid or unassigned", 401)
    return {"status": record.status, "last_heartbeat": record.last_heartbeat.isoformat() if record.last_heartbeat else None}


@router.websocket("/group-sessions/{group_session_id}/webrtc-relay")
async def webrtc_signaling_relay(
    websocket: WebSocket,
    group_session_id: UUID,
    peer_role: str = "laptop_dashboard",
    stream_ticket: str | None = None,
) -> None:
    """Real-time WebRTC Offer/Answer/ICE signaling and fallback frame transport hub.

    Connects Invigilator Mobile Camera (publisher) to Invigilator Laptop Dashboard (subscriber).
    """
    await websocket.accept()

    # Authentication / Authorization check
    pairing_service = MobilePairingService.get_instance()
    relay_hub = WebRTCRelayHub.get_instance()

    if peer_role == "mobile_camera":
        if not stream_ticket:
            await websocket.close(code=1008, reason="Missing mobile stream ticket")
            return
        record = await pairing_service.verify_stream_ticket(stream_ticket)
        if not record or record.group_session_id != group_session_id:
            await websocket.close(code=1008, reason="Invalid or expired stream ticket")
            return
        await pairing_service.update_stream_metrics(stream_ticket, status="STREAMING")
    else:
        # Laptop dashboard role: verify cookie session or token parameter
        cookie = websocket.cookies.get("np_session")
        token = websocket.query_params.get("token") or cookie
        identity_service = getattr(websocket.app.state, "identity_service", None)
        if identity_service is not None:
            if not token:
                await websocket.close(code=1008, reason="Authentication required for dashboard stream")
                return
            try:
                user_session = await identity_service.session(token)
                if not user_session:
                    await websocket.close(code=1008, reason="Invalid or expired session token")
                    return
            except Exception:
                await websocket.close(code=1008, reason="Invalid or expired session token")
                return

    role_literal: Literal["laptop_dashboard", "mobile_camera"] = (
        "mobile_camera" if peer_role == "mobile_camera" else "laptop_dashboard"
    )
    await relay_hub.register_peer(group_session_id, websocket, role_literal)

    try:
        while True:
            text_data = await websocket.receive_text()
            try:
                data = json.loads(text_data)
            except Exception:
                continue

            msg_type = data.get("type")
            if msg_type == "ping":
                await websocket.send_json({"type": "pong"})
                continue

            # Forward signaling or stream frame to counter-peer
            await relay_hub.relay_message(group_session_id, role_literal, data)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.warning("WebSocket exception in relay session %s: %s", group_session_id, e)
    finally:
        await relay_hub.unregister_peer(group_session_id, websocket, role_literal)
        if peer_role == "mobile_camera" and stream_ticket:
            await pairing_service.update_stream_metrics(stream_ticket, status="DISCONNECTED")

