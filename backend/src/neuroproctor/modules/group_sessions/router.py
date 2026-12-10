"""API Router for Group Examination and Session Management."""

from __future__ import annotations

import logging
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from neuroproctor.common.errors import ApiError
from neuroproctor.common.rbac import (
    get_current_session,
    require_exam_admin,
    resolve_session_role,
)
from neuroproctor.modules.group_sessions.models import (
    CancelGroupSessionRequest,
    ConflictCheckRequest,
    ConflictCheckResponse,
    CourseSummary,
    CreateAndScheduleExamRequest,
    CreateExamRequest,
    CreateGroupSessionRequest,
    EnrollStudentFaceRequest,
    EnrollStudentFaceResponse,
    ExamSummary,
    FinishGroupSessionRequest,
    GroupSessionResponse,
    InvigilatorSummary,
    ManualAttendanceReviewRequest,
    ReassignGroupSessionRequest,
    RespondAssignmentRequest,
    SessionAttendanceSummary,
    StartGroupSessionRequest,
    StudentFaceProfileStatus,
    StudentSummary,
    UpdateGroupSessionRequest,
    UpdateGroupSessionScheduleRequest,
)
from neuroproctor.modules.group_sessions.service import GroupSessionService
from neuroproctor.modules.identity.models import UserSession

logger = logging.getLogger("neuroproctor.group_sessions.router")

router = APIRouter(prefix="/api/v1/group-sessions", tags=["group_sessions"])


def get_service(request: Request) -> GroupSessionService:
    service = getattr(request.app.state, "group_session_service", None)
    if service is None:
        service = GroupSessionService()
        request.app.state.group_session_service = service
    return service


Service = Annotated[GroupSessionService, Depends(get_service)]
CurrentSession = Annotated[UserSession, Depends(get_current_session)]
AdminSession = Annotated[UserSession, Depends(require_exam_admin)]


def _require_institution_id(session: UserSession) -> UUID:
    """Extract mandatory institution UUID from authenticated session."""
    if session.institution_id is None:
        raise ApiError("INSTITUTION_REQUIRED", "Session has no institution scope.", 403)
    return session.institution_id


@router.get("/courses", response_model=list[CourseSummary])
async def list_courses(
    session: AdminSession,
    service: Service,
) -> list[CourseSummary]:
    """List available courses for examination creation."""
    return service.list_courses(_require_institution_id(session))


@router.get("/exams", response_model=list[ExamSummary])
async def list_exams(
    session: CurrentSession,
    request: Request,
    service: Service,
) -> list[ExamSummary]:
    """List examinations configured for the institution with strict role and assignment scoping."""
    role = await resolve_session_role(session, request)
    return service.list_exams(
        institution_id=_require_institution_id(session),
        role=role,
        user_id=session.subject,
        user_email=session.email,
    )


@router.post("/exams", response_model=ExamSummary, status_code=201)
async def create_exam(
    body: CreateExamRequest,
    session: AdminSession,
    service: Service,
) -> ExamSummary:
    """Create a new examination linked to an institutional course."""
    return service.create_exam(_require_institution_id(session), body)


@router.get("/students", response_model=list[StudentSummary])
async def list_students(
    session: AdminSession,
    service: Service,
    search: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[StudentSummary]:
    """List institution students for multi-student session assignment."""
    return service.list_students(_require_institution_id(session), search=search, limit=limit, offset=offset)


@router.post("/students/{student_id}/face-enrollment", response_model=EnrollStudentFaceResponse)
async def enroll_student_face(
    student_id: str,
    body: EnrollStudentFaceRequest,
    session: AdminSession,
    service: Service,
) -> EnrollStudentFaceResponse:
    """Admin-initiated student face photo enrollment using SCRFD and ArcFace ResNet-50."""
    import base64
    from neuroproctor.common.errors import ApiError

    if not body or not body.image_base64:
        raise ApiError("MISSING_IMAGE", "Please provide image_base64 in payload.", 400)

    b64 = body.image_base64.strip()
    if "," in b64:
        b64 = b64.split(",", 1)[1]
    try:
        image_bytes = base64.b64decode(b64)
    except Exception:
        raise ApiError("INVALID_BASE64", "The provided image data is not valid base64.", 400)

    res = service.enroll_student_face(_require_institution_id(session), student_id, image_bytes)
    return EnrollStudentFaceResponse(**res)


@router.get("/students/{student_id}/face-enrollment", response_model=StudentFaceProfileStatus)
async def get_student_face_status(
    student_id: str,
    session: AdminSession,
    service: Service,
) -> StudentFaceProfileStatus:
    """Query student biometric face enrollment status."""
    res = service.get_student_face_status(_require_institution_id(session), student_id)
    return StudentFaceProfileStatus(**res)


@router.get("/invigilators", response_model=list[InvigilatorSummary])
async def list_invigilators(
    session: AdminSession,
    service: Service,
    active_only: bool = False,
) -> list[InvigilatorSummary]:
    """List institution invigilators with their account status."""
    return service.list_invigilators(_require_institution_id(session), active_only=active_only)


@router.post("/check-conflicts", response_model=ConflictCheckResponse)
async def check_conflicts(
    body: ConflictCheckRequest,
    session: AdminSession,
    service: Service,
) -> ConflictCheckResponse:
    """Validate student and invigilator availability without creating a session."""
    return service.check_conflicts(_require_institution_id(session), body)


@router.post("", response_model=GroupSessionResponse, status_code=201)
async def create_group_session(
    body: CreateGroupSessionRequest,
    session: AdminSession,
    service: Service,
) -> GroupSessionResponse:
    """Create a group examination session with enrolled student participants and assign an invigilator."""
    admin_id = UUID(str(session.subject)) if session.subject else None
    return await service.create_group_session(
        institution_id=_require_institution_id(session),
        admin_id=admin_id,
        admin_email=session.email,
        req=body,
    )


@router.post("/create-and-schedule", response_model=GroupSessionResponse, status_code=201)
async def create_and_schedule_exam(
    body: CreateAndScheduleExamRequest,
    session: AdminSession,
    service: Service,
) -> GroupSessionResponse:
    """Atomically creates an examination, schedules its group session, enlists students, and assigns primary invigilator."""
    admin_id = UUID(str(session.subject)) if session.subject else None
    return await service.create_and_schedule_exam(
        institution_id=_require_institution_id(session),
        admin_id=admin_id,
        admin_email=session.email,
        req=body,
    )


@router.patch("/{session_id}/schedule", response_model=GroupSessionResponse)
async def update_group_session_schedule(
    session_id: str,
    body: UpdateGroupSessionScheduleRequest,
    session: AdminSession,
    service: Service,
) -> GroupSessionResponse:
    """Administrator updates scheduled start, end, and room location for an examination session."""
    return service.update_group_session_schedule(
        institution_id=_require_institution_id(session),
        session_identifier=session_id,
        req=body,
    )


@router.put("/{session_id}", response_model=GroupSessionResponse)
@router.patch("/{session_id}", response_model=GroupSessionResponse)
async def update_group_session(
    session_id: str,
    body: UpdateGroupSessionRequest,
    session: AdminSession,
    service: Service,
) -> GroupSessionResponse:
    """Administrator updates full examination session details (title, schedule, invigilator, participants, room)."""
    admin_id = UUID(str(session.subject)) if session.subject else None
    return service.update_group_session(
        institution_id=_require_institution_id(session),
        session_identifier=session_id,
        admin_id=admin_id,
        admin_email=session.email,
        req=body,
    )


@router.get("", response_model=list[GroupSessionResponse])
async def list_group_sessions(
    session: CurrentSession,
    request: Request,
    service: Service,
    status: str | None = None,
    assignment_status: str | None = None,
    invigilator_id: UUID | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[GroupSessionResponse]:
    """List group sessions.

    Invigilators only receive sessions assigned to them.
    Admins can view and filter all institutional sessions.
    """
    role = await resolve_session_role(session, request)
    return service.list_group_sessions(
        institution_id=_require_institution_id(session),
        role=role,
        user_id=session.subject,
        user_email=session.email,
        status=status,
        assignment_status=assignment_status,
        invigilator_id=invigilator_id,
        limit=limit,
        offset=offset,
    )


@router.get("/{session_id}", response_model=GroupSessionResponse)
async def get_group_session(
    session_id: str,
    session: CurrentSession,
    request: Request,
    service: Service,
) -> GroupSessionResponse:
    """Get group session details, participant roster, and assignment history."""
    role = await resolve_session_role(session, request)
    return service.get_group_session(
        institution_id=_require_institution_id(session),
        session_identifier=session_id,
        role=role,
        user_id=session.subject,
        user_email=session.email,
    )


@router.post("/{session_id}/respond", response_model=GroupSessionResponse)
async def respond_to_assignment(
    session_id: str,
    body: RespondAssignmentRequest,
    session: CurrentSession,
    request: Request,
    service: Service,
) -> GroupSessionResponse:
    """Invigilator accepts or declines an assigned examination session."""
    role = await resolve_session_role(session, request)
    if role.lower() != "invigilator":
        raise ApiError(
            "ACCESS_DENIED",
            f"Only assigned invigilators can accept or decline assignments. Current role: '{role}'.",
            403,
        )

    return await service.respond_to_assignment(
        institution_id=_require_institution_id(session),
        session_identifier=session_id,
        user_id=session.subject,
        user_email=session.email,
        action=body.action,
        decline_reason=body.decline_reason,
    )


@router.post("/{session_id}/reassign", response_model=GroupSessionResponse)
async def reassign_group_session(
    session_id: str,
    body: ReassignGroupSessionRequest,
    session: AdminSession,
    service: Service,
) -> GroupSessionResponse:
    """Administrator reassigns a group session to a different active invigilator."""
    admin_id = UUID(str(session.subject)) if session.subject else None
    return await service.reassign_group_session(
        institution_id=_require_institution_id(session),
        session_identifier=session_id,
        admin_id=admin_id,
        admin_email=session.email,
        new_invigilator_id=body.new_invigilator_id,
        reason=body.reason,
    )


@router.post("/{session_id}/cancel", response_model=GroupSessionResponse)
async def cancel_group_session(
    session_id: str,
    body: CancelGroupSessionRequest,
    session: AdminSession,
    service: Service,
) -> GroupSessionResponse:
    """Administrator cancels an examination session."""
    admin_id = UUID(str(session.subject)) if session.subject else None
    return service.cancel_group_session(
        institution_id=_require_institution_id(session),
        session_identifier=session_id,
        admin_id=admin_id,
        reason=body.reason,
    )


@router.post("/{session_id}/start", response_model=GroupSessionResponse)
async def start_group_session(
    session_id: str,
    session: CurrentSession,
    request: Request,
    service: Service,
    body: StartGroupSessionRequest | None = None,
) -> GroupSessionResponse:
    """Start an examination session and transition it to LIVE.

    Authorized assigned invigilators (or administrators with explicit override)
    activate monitoring once the scheduled start time has arrived.
    """
    role = await resolve_session_role(session, request)
    return service.start_group_session(
        institution_id=_require_institution_id(session),
        session_identifier=session_id,
        user_id=session.subject,
        user_email=session.email,
        role=role,
        req=body,
    )


@router.post("/{session_id}/finish", response_model=GroupSessionResponse)
async def finish_group_session(
    session_id: str,
    session: CurrentSession,
    request: Request,
    service: Service,
    body: FinishGroupSessionRequest | None = None,
) -> GroupSessionResponse:
    """Finalize an examination session and transition it to COMPLETED.

    Authorized assigned invigilators or administrators complete monitoring.
    Historical telemetry, alerts, and evidence remain permanently accessible for review.
    """
    role = await resolve_session_role(session, request)
    # Flush pending async AI telemetry & queued alerts BEFORE finalizing the historical snapshot
    try:
        from neuroproctor.modules.ai_orchestrator.risk_engine import ReliableAlertIngestionQueue
        from neuroproctor.modules.ai_orchestrator.telemetry_tracker import SessionTelemetryTracker

        await ReliableAlertIngestionQueue.get_instance().flush(timeout=5.0)
        SessionTelemetryTracker.get_instance().flush_all()
    except Exception:
        pass
    return service.finish_group_session(
        institution_id=_require_institution_id(session),
        session_identifier=session_id,
        user_id=session.subject,
        user_email=session.email,
        role=role,
        req=body,
    )


@router.get("/{session_id}/attendance", response_model=SessionAttendanceSummary)
async def get_session_attendance(
    session_id: str,
    session: CurrentSession,
    service: Service,
) -> SessionAttendanceSummary:
    """Retrieve session-specific automatic attendance records and summary (NP-FEATURE-21)."""
    return service.get_session_attendance_summary(
        institution_id=_require_institution_id(session),
        session_identifier=session_id,
    )


@router.post("/{session_id}/attendance/manual-review", response_model=SessionAttendanceSummary)
async def manual_review_attendance(
    session_id: str,
    body: ManualAttendanceReviewRequest,
    session: CurrentSession,
    request: Request,
    service: Service,
) -> SessionAttendanceSummary:
    """Authorized manual review and override of student session attendance (NP-FEATURE-21)."""
    role = await resolve_session_role(session, request)
    reviewer_id = UUID(str(session.subject)) if session.subject else None
    return service.manual_review_attendance(
        institution_id=_require_institution_id(session),
        session_identifier=session_id,
        student_id=body.student_id,
        new_status=body.new_status,
        reason=body.reason,
        reviewer_id=reviewer_id,
        reviewer_email=session.email,
        reviewer_role=role,
    )


@router.get("/{session_id}/candidate-risk")
async def get_group_session_candidate_risk(
    session_id: str,
    session: CurrentSession,
    request: Request,
    service: Service,
) -> dict[str, Any]:
    """Retrieve candidate review-priority scores and flag breakdowns for this session."""
    from neuroproctor.modules.ai_orchestrator.risk_engine import CandidateRiskEngine
    engine = CandidateRiskEngine.get_instance()
    target_uuid = session_id
    try:
        UUID(session_id)
    except ValueError:
        role = await resolve_session_role(session, request)
        gs = service.get_group_session(
            institution_id=_require_institution_id(session),
            session_identifier=session_id,
            role=role,
            user_id=session.subject,
            user_email=session.email,
        )
        if gs:
            target_uuid = str(gs.id)

    profiles = [p.to_dict() for p in engine.get_session_profiles(target_uuid)]
    unattributed = engine.get_unattributed_events(target_uuid)
    return {
        "status": "SUCCESS",
        "group_session_id": target_uuid,
        "session_identifier": session_id,
        "profiles": profiles,
        "total_candidates": len(profiles),
        "unattributed_room_observations": unattributed,
        "policy_version": "v1.0-preliminary",
    }

