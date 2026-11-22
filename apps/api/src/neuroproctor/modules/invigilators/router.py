"""FastAPI router for Invigilator Account Management, Invitations, and Assignment Access."""

from __future__ import annotations

import logging
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response

from neuroproctor.common.errors import ApiError
from neuroproctor.common.rbac import (
    ADMIN_ROLES,
    get_current_session,
    require_exam_admin,
    require_university_admin,
    resolve_session_role,
)
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.invigilators.models import (
    AcceptInvitationRequest,
    AdminResetInvigilatorPasswordRequest,
    ChangePasswordRequest,
    CreateInvigilatorRequest,
    InvitationDetailsResponse,
    InvigilatorCreateResponse,
    InvigilatorPageResponse,
    InvigilatorProfile,
    InvigilatorReinviteResponse,
    SetInvigilatorStatusRequest,
    UpdateInvigilatorRequest,
)
from neuroproctor.modules.invigilators.service import InvigilatorService

logger = logging.getLogger("neuroproctor.invigilators.router")

router = APIRouter(prefix="/api/v1/invigilators", tags=["invigilators"])

_invigilator_service: InvigilatorService | None = None


def get_invigilator_service() -> InvigilatorService:
    global _invigilator_service
    if _invigilator_service is None:
        _invigilator_service = InvigilatorService()
    return _invigilator_service


def _get_base_url(request: Request) -> str:
    """Resolve base URL for activation links."""
    origin = request.headers.get("origin")
    if origin:
        return origin.rstrip("/")
    # Default to web app URL or current host
    host = request.headers.get("host")
    proto = request.headers.get("x-forwarded-proto", "http")
    if host and "5173" in host:
        return f"{proto}://{host}"
    return "http://localhost:5173"


# =============================================================================
# 1. Directory & Administrative Management Endpoints
# =============================================================================

@router.get("", response_model=InvigilatorPageResponse)
async def list_invigilators(
    session: Annotated[UserSession, Depends(require_exam_admin)],
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    search: str | None = Query(default=None),
    service: InvigilatorService = Depends(get_invigilator_service),
) -> InvigilatorPageResponse:
    """List invigilators within the administrator's institution (paginated & searchable)."""
    if session.institution_id is None:
        raise ApiError("INSTITUTION_CONTEXT_REQUIRED", "Institution identity is required.", 403)

    items, total = service.list_invigilators(
        institution_id=session.institution_id,
        offset=offset,
        limit=limit,
        search=search,
    )
    return InvigilatorPageResponse(items=items, total=total, offset=offset, limit=limit)


@router.post("", response_model=InvigilatorCreateResponse, status_code=201)
async def create_invigilator(
    request: Request,
    body: CreateInvigilatorRequest,
    session: Annotated[UserSession, Depends(require_university_admin)],
    service: InvigilatorService = Depends(get_invigilator_service),
) -> InvigilatorCreateResponse:
    """Create a new invigilator account and issue an onboarding invitation.

    Strictly restricted to University Administrators (exam_admin is forbidden).
    """
    if session.institution_id is None:
        raise ApiError("INSTITUTION_CONTEXT_REQUIRED", "Institution identity is required.", 403)

    try:
        admin_id = UUID(session.subject)
    except Exception:
        admin_id = session.institution_id

    base_url = _get_base_url(request)
    profile, raw_token = await service.create_invigilator(
        institution_id=session.institution_id,
        data=body,
        created_by_admin_id=admin_id,
        base_url=base_url,
    )

    return InvigilatorCreateResponse(
        profile=profile,
        message=f"Invigilator account for {profile.email} created successfully. The invigilator can log in immediately.",
        invitation_token=raw_token,
    )


@router.post("/{invigilator_id}/reinvite", response_model=InvigilatorReinviteResponse)
async def reinvite_invigilator(
    invigilator_id: UUID,
    request: Request,
    session: Annotated[UserSession, Depends(require_university_admin)],
    service: InvigilatorService = Depends(get_invigilator_service),
) -> InvigilatorReinviteResponse:
    """Revoke previous pending invitations and issue a fresh invitation email with 24h validity."""
    if session.institution_id is None:
        raise ApiError("INSTITUTION_CONTEXT_REQUIRED", "Institution identity is required.", 403)

    try:
        admin_id = UUID(session.subject)
    except Exception:
        admin_id = session.institution_id

    base_url = _get_base_url(request)
    profile, raw_token = await service.reinvite_invigilator(
        institution_id=session.institution_id,
        invigilator_id=invigilator_id,
        created_by_admin_id=admin_id,
        base_url=base_url,
    )

    return InvigilatorReinviteResponse(
        profile=profile,
        message=f"Fresh invitation token issued to {profile.email}.",
        invitation_token=raw_token,
    )


@router.get("/{invigilator_id}", response_model=InvigilatorProfile)
async def get_invigilator_profile(
    invigilator_id: UUID,
    request: Request,
    session: Annotated[UserSession, Depends(get_current_session)],
    service: InvigilatorService = Depends(get_invigilator_service),
) -> InvigilatorProfile:
    """Fetch profile details for an invigilator."""
    if session.institution_id is None:
        raise ApiError("INSTITUTION_CONTEXT_REQUIRED", "Institution identity is required.", 403)

    role = await resolve_session_role(session, request)
    is_admin = role.lower() in ADMIN_ROLES
    is_self = str(invigilator_id) == str(session.subject)

    if not is_admin and not is_self:
        raise ApiError("ACCESS_DENIED", "You are not authorized to view this invigilator profile.", 403)

    profile = service.get_invigilator(session.institution_id, invigilator_id)
    if not profile:
        raise ApiError("INVIGILATOR_NOT_FOUND", "Invigilator record not found.", 404)

    return profile


@router.patch("/{invigilator_id}", response_model=InvigilatorProfile)
async def update_invigilator(
    invigilator_id: UUID,
    body: UpdateInvigilatorRequest,
    session: Annotated[UserSession, Depends(require_university_admin)],
    service: InvigilatorService = Depends(get_invigilator_service),
) -> InvigilatorProfile:
    """Update invigilator profile fields (name, department, staff number)."""
    if session.institution_id is None:
        raise ApiError("INSTITUTION_CONTEXT_REQUIRED", "Institution identity is required.", 403)

    try:
        admin_id = UUID(session.subject)
    except Exception:
        admin_id = session.institution_id

    return service.update_invigilator(
        institution_id=session.institution_id,
        invigilator_id=invigilator_id,
        data=body,
        actor_admin_id=admin_id,
    )


@router.post("/{invigilator_id}/status", response_model=InvigilatorProfile)
async def set_invigilator_status(
    invigilator_id: UUID,
    body: SetInvigilatorStatusRequest,
    session: Annotated[UserSession, Depends(require_university_admin)],
    service: InvigilatorService = Depends(get_invigilator_service),
) -> InvigilatorProfile:
    """Activate, deactivate, or suspend an invigilator account.

    Deactivation immediately revokes all active session cookies across all workers.
    """
    if session.institution_id is None:
        raise ApiError("INSTITUTION_CONTEXT_REQUIRED", "Institution identity is required.", 403)

    try:
        admin_id = UUID(session.subject)
    except Exception:
        admin_id = session.institution_id

    return await service.set_invigilator_status(
        institution_id=session.institution_id,
        invigilator_id=invigilator_id,
        new_status=body.status,
        actor_admin_id=admin_id,
    )


@router.post("/{invigilator_id}/reset-password", response_model=InvigilatorProfile)
async def reset_invigilator_password(
    invigilator_id: UUID,
    body: AdminResetInvigilatorPasswordRequest,
    request: Request,
    session: Annotated[UserSession, Depends(require_university_admin)],
    service: InvigilatorService = Depends(get_invigilator_service),
) -> InvigilatorProfile:
    """Reset password and activate an invigilator account.

    Strictly restricted to University Administrators. An Invigilator caller will be rejected with HTTP 403 FORBIDDEN.
    Actor identity is derived strictly from the verified session principal.
    """
    if session.institution_id is None:
        raise ApiError("INSTITUTION_CONTEXT_REQUIRED", "Institution identity is required.", 403)

    try:
        admin_id = UUID(session.subject)
    except Exception:
        admin_id = session.institution_id

    client_ip = request.client.host if request.client else None
    return service.reset_invigilator_password(
        institution_id=session.institution_id,
        invigilator_id=invigilator_id,
        new_password=body.new_password,
        actor_admin_id=admin_id,
        actor_admin_email=session.email or "system_admin",
        client_ip=client_ip,
    )


# =============================================================================
# 2. Assignment-Level Queries
# =============================================================================

@router.get("/{invigilator_id}/sessions")
async def get_invigilator_assigned_sessions(
    invigilator_id: UUID,
    request: Request,
    session: Annotated[UserSession, Depends(get_current_session)],
    service: InvigilatorService = Depends(get_invigilator_service),
) -> list[dict[str, Any]]:
    """Retrieve all examination sessions explicitly assigned to this invigilator."""
    if session.institution_id is None:
        raise ApiError("INSTITUTION_CONTEXT_REQUIRED", "Institution identity is required.", 403)

    role = await resolve_session_role(session, request)
    is_admin = role.lower() in ADMIN_ROLES
    is_self = str(invigilator_id) == str(session.subject)

    profile = service.get_invigilator(session.institution_id, invigilator_id)
    if not profile:
        raise ApiError("INVIGILATOR_NOT_FOUND", "Invigilator record not found.", 404)

    if not is_admin and not is_self and session.email != profile.email:
        raise ApiError("ACCESS_DENIED", "You cannot view sessions assigned to another invigilator.", 403)

    return service.get_assigned_session_references(
        institution_id=session.institution_id,
        invigilator_email=profile.email,
    )


# =============================================================================
# 3. Public Invitation Onboarding Endpoints
# =============================================================================

@router.get("/invitation/{token}", response_model=InvitationDetailsResponse)
async def get_invitation_details(
    token: str,
    service: InvigilatorService = Depends(get_invigilator_service),
) -> InvitationDetailsResponse:
    """Inspect invitation token status, target email, and expiry (public onboarding verification)."""
    return service.get_invitation_details(token)


@router.post("/accept-invitation", response_model=InvigilatorProfile)
async def accept_invitation(
    body: AcceptInvitationRequest,
    service: InvigilatorService = Depends(get_invigilator_service),
) -> InvigilatorProfile:
    """Validate single-use token, establish Argon2id password hash, and transition account to ACTIVE."""
    return await service.accept_invitation(raw_token=body.token, password=body.password)


# =============================================================================
# 4. Self-Service Credentials Management
# =============================================================================

@router.post("/change-password")
async def change_password(
    body: ChangePasswordRequest,
    request: Request,
    session: Annotated[UserSession, Depends(get_current_session)],
    service: InvigilatorService = Depends(get_invigilator_service),
) -> dict[str, str]:
    """Allow an authenticated invigilator to securely change their password."""
    # Find invigilator credential record
    invig = service.get_invigilator_by_email(session.email or "")
    if not invig:
        try:
            invig_id = UUID(session.subject)
            with service._db.session_scope() as db_sess:
                invig = db_sess.get(service._db_models.InvigilatorCredentialRow if hasattr(service, "_db_models") else None, invig_id) # type: ignore
        except Exception:
            pass

    if not invig:
        raise ApiError("ACCESS_DENIED", "No invigilator credential associated with current session.", 403)

    service.change_password(
        invigilator_id=invig.id,
        current_password=body.current_password,
        new_password=body.new_password,
    )

    return {"status": "success", "message": "Password updated successfully."}
