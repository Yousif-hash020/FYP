"""FastAPI routes for NeuroProctor Central AI Ecosystem."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
import asyncio
import base64
import json
import logging
import os
import time
from typing import Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Cookie, Depends, Header, Query, Request
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field

from neuroproctor.common.config import get_settings
from neuroproctor.common.errors import ApiError
from neuroproctor.modules.ai_orchestrator.contracts import (
    AIChatRequest,
    AIChatResponse,
)
from neuroproctor.modules.ai_orchestrator.orchestrator import CentralAIOrchestrator
from neuroproctor.modules.demo_university.store import DemoUniversityStore
from neuroproctor.modules.gemini.diagnostics import run_gemini_diagnostics
from neuroproctor.modules.lms.contracts import LMSConnectionConfig, LMSSyncSummary
from neuroproctor.modules.lms.service import LMSService
from neuroproctor.modules.rag.contracts import RAGQueryResult
from neuroproctor.modules.report_intelligence.contracts import (
    AlertTimelineStatusReport,
    ExaminationSessionSummaryReport,
    FullInvigilatorReport,
    InstitutionAdminSummaryReport,
    SessionComparisonResult,
    StudentActivitySummaryReport,
    SuspiciousIncidentSummaryReport,
)
from neuroproctor.modules.report_intelligence.exporters import ReportExporter
from neuroproctor.modules.session_intelligence.contracts import (
    SessionQARequest,
    SessionQAResponse,
)

router = APIRouter(prefix="/api/v1/ai", tags=["ai_intelligence"])
demo_router = APIRouter(prefix="/api/v1/demo", tags=["demo_university"])
logger = logging.getLogger(__name__)

# Singletons
_orchestrator: CentralAIOrchestrator | None = None
_lms_service: LMSService | None = None
_session_inst_cache: dict[UUID, tuple[float, UUID]] = {}


def get_orchestrator() -> CentralAIOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = CentralAIOrchestrator()
    return _orchestrator


def get_lms_service() -> LMSService:
    global _lms_service
    if _lms_service is None:
        _lms_service = LMSService()
    return _lms_service


async def resolve_authenticated_institution_context(
    request: Request,
    authorization: str | None,
    session_cookie: str | None,
) -> tuple[Any, UUID]:
    """Resolves and verifies trusted backend institution identity for the requesting user."""
    token = None
    if authorization:
        parts = authorization.split(" ")
        if len(parts) == 2 and parts[0].lower() == "bearer":
            token = parts[1].strip()
        else:
            token = authorization.strip()
    elif session_cookie:
        token = session_cookie.strip()

    if not token:
        raise ApiError(
            "AUTHENTICATION_REQUIRED",
            "Session authentication credentials are required to query institutional knowledge base.",
            401,
        )

    identity_service = getattr(request.app.state, "identity_service", None)
    if identity_service is None:
        raise ApiError(
            "OIDC_NOT_CONFIGURED",
            "Institutional identity service is not configured.",
            503,
        )

    session = await identity_service.session(token)

    # 1. First check explicit institution_id on UserSession
    auth_inst: UUID | None = getattr(session, "institution_id", None)

    # 2. Check AuthorizationRepository principal mapping if configured
    if auth_inst is None and hasattr(request.app.state, "authorization_repository") and request.app.state.authorization_repository is not None:
        try:
            async with request.app.state.authorization_repository.transaction(session) as tx:
                auth_inst = tx.principal.institution_id
        except Exception:
            pass

    # 3. Check persistent database (InvigilatorCredentialRow, AdminCredentialRow) & DemoUniversityStore
    if auth_inst is None:
        from sqlalchemy import func, or_, select
        from neuroproctor.modules.demo_university.persistence import DatabaseManager
        from neuroproctor.modules.invigilators.models import InvigilatorCredentialRow
        from neuroproctor.modules.identity.admin_models import AdminCredentialRow

        with DatabaseManager.get_instance().session_scope() as db_session:
            # Check invigilator credentials
            invig_conds = []
            if session.email:
                invig_conds.append(func.lower(InvigilatorCredentialRow.email) == session.email.lower().strip())
            if session.subject:
                try:
                    s_uuid = UUID(str(session.subject))
                    invig_conds.append(InvigilatorCredentialRow.id == s_uuid)
                    invig_conds.append(InvigilatorCredentialRow.invigilator_id == s_uuid)
                except Exception:
                    pass
            if invig_conds:
                invig = db_session.scalar(select(InvigilatorCredentialRow).where(or_(*invig_conds)))
                if invig and invig.institution_id:
                    auth_inst = invig.institution_id if isinstance(invig.institution_id, UUID) else UUID(str(invig.institution_id))

            # Check admin credentials
            if auth_inst is None:
                adm_conds = []
                if session.email:
                    adm_conds.append(func.lower(AdminCredentialRow.email) == session.email.lower().strip())
                if session.subject:
                    try:
                        adm_conds.append(AdminCredentialRow.id == UUID(str(session.subject)))
                    except Exception:
                        pass
                if adm_conds:
                    adm = db_session.scalar(select(AdminCredentialRow).where(or_(*adm_conds)))
                    if adm and adm.institution_id:
                        auth_inst = adm.institution_id if isinstance(adm.institution_id, UUID) else UUID(str(adm.institution_id))

        if auth_inst is None:
            from neuroproctor.modules.demo_university.generator import INSTITUTION_ID
            from neuroproctor.modules.demo_university.store import DemoUniversityStore
            store = DemoUniversityStore.get_instance()
            if (
                any(s.email == session.email or str(s.id) == session.subject for s in store.students)
                or any(i.email == session.email or str(i.id) == session.subject for i in store.invigilators)
                or any(a.email == session.email or str(a.id) == session.subject for a in store.admins)
            ):
                auth_inst = INSTITUTION_ID

    # 4. Fail-closed if no trusted institution identity could be resolved
    if auth_inst is None:
        raise ApiError(
            "INSTITUTION_CONTEXT_REQUIRED",
            "Authenticated user session has no verified institutional affiliation. Institution-specific retrieval is forbidden.",
            403,
        )

    session_with_inst = session.model_copy(update={"institution_id": auth_inst})
    return session_with_inst, auth_inst


async def _verify_session_authorization(
    request: Request,
    session_identifiers: str | list[str],
    authorization: str | None = None,
    session_cookie: str | None = None,
) -> tuple[Any, str]:
    """Verifies assignment-level authorization if an active user session is present."""
    token = None
    if authorization:
        parts = authorization.split(" ")
        token = parts[1].strip() if len(parts) == 2 and parts[0].lower() == "bearer" else authorization.strip()
    elif session_cookie:
        token = session_cookie.strip()

    if not token and request.cookies.get("np_session"):
        token = request.cookies.get("np_session")

    if not token:
        raise ApiError(
            "AUTHENTICATION_REQUIRED",
            "Authentication is required to access examination session intelligence and reports.",
            401,
        )

    session, auth_inst = await resolve_authenticated_institution_context(
        request, authorization, session_cookie
    )

    from neuroproctor.common.rbac import resolve_session_role, validate_session_access

    role = await resolve_session_role(session, request)
    session_with_role = session.model_copy(update={"role": role, "institution_id": auth_inst})

    idents = [session_identifiers] if isinstance(session_identifiers, str) else session_identifiers
    for ident in idents:
        if ident and str(ident).strip():
            validate_session_access(str(ident).strip(), session_with_role, request)

    return session_with_role, role


async def _resolve_ai_request_identity(
    request: Request,
    query_text: str,
    target_sess: str | None,
    role_default: str,
    target_inst: UUID | None,
    authorization: str | None,
    session_cookie: str | None,
) -> dict[str, Any]:
    """Resolve authenticated identity, canonical invigilator UUIDs, RBAC role, and session auth."""
    from neuroproctor.modules.demo_university.persistence import DatabaseManager
    from neuroproctor.common.rbac import resolve_invigilator_identity_ids, resolve_session_role
    from neuroproctor.modules.rag.query_optimizer import QueryOptimizer

    request_id = getattr(request.state, "request_id", None) or str(uuid4())
    has_auth = bool(authorization or session_cookie or request.cookies.get("np_session"))
    is_agg = QueryOptimizer.is_aggregate_session_query(query_text)
    _, in_text_ref = QueryOptimizer._extract_session_reference(query_text, None)
    eff_role = role_default
    eff_inst: UUID | None = None
    invigilator_id: UUID | None = None
    invigilator_ids: list[UUID] = []
    student_id: UUID | None = None
    user_id: str | None = None
    user_email: str | None = None

    if has_auth:
        session, auth_inst = await resolve_authenticated_institution_context(
            request, authorization, session_cookie
        )
        if target_inst is not None and target_inst != auth_inst:
            client_ip = request.client.host if request.client else "unknown"
            logger.warning(
                "AUDIT ALERT [CROSS_TENANT_VIOLATION]: request_id=%s institution=%s attempted AI query for %s IP=%s",
                request_id,
                auth_inst,
                target_inst,
                client_ip,
            )
            raise ApiError(
                "CROSS_TENANT_DENIED",
                f"Forbidden: Authenticated institution {auth_inst} cannot query context for institution {target_inst}.",
                403,
            )
        eff_inst = auth_inst
        eff_role = await resolve_session_role(session, request)
        user_id = str(session.subject)
        user_email = getattr(session, "email", None)
        if eff_role == "invigilator":
            try:
                invigilator_id = UUID(user_id)
            except Exception:
                invigilator_id = None
            try:
                db = DatabaseManager.get_instance()
                with db.session_scope() as db_sess:
                    invigilator_ids = resolve_invigilator_identity_ids(
                        db_sess,
                        institution_id=eff_inst,
                        user_id=user_id,
                        user_email=user_email,
                    )
            except Exception as exc:
                logger.warning("Failed to resolve canonical invigilator IDs request_id=%s: %s", request_id, exc)
            if invigilator_id and invigilator_id not in invigilator_ids:
                invigilator_ids.insert(0, invigilator_id)
        elif eff_role == "student":
            try:
                student_id = UUID(user_id)
            except Exception:
                student_id = None
    elif target_inst is not None or is_agg or in_text_ref:
        raise ApiError(
            "AUTHENTICATION_REQUIRED",
            "Authentication session credentials are required to access personal history or examination sessions.",
            401,
        )

    # Individual session authorization check (bypassed ONLY when query is aggregate without explicit session ref in text)
    if target_sess and (not is_agg or in_text_ref):
        sess, verified_role = await _verify_session_authorization(request, target_sess, authorization, session_cookie)
        eff_role = verified_role
        eff_inst = eff_inst or getattr(sess, "institution_id", None)
        user_id = user_id or str(sess.subject)
        user_email = user_email or getattr(sess, "email", None)
        if verified_role == "invigilator" and not invigilator_id:
            try:
                invigilator_id = UUID(str(sess.subject))
            except Exception:
                pass
            if invigilator_id and invigilator_id not in invigilator_ids:
                invigilator_ids.append(invigilator_id)
        elif verified_role == "student" and not student_id:
            try:
                student_id = UUID(str(sess.subject))
            except Exception:
                pass

    return {
        "request_id": request_id,
        "eff_role": eff_role,
        "eff_inst": eff_inst,
        "invigilator_id": invigilator_id,
        "invigilator_ids": invigilator_ids,
        "student_id": student_id,
        "user_id": user_id,
        "user_email": user_email,
    }


# 1. Central AI Chat
@router.post("/chat", response_model=AIChatResponse)
async def chat_with_ai(
    request: Request,
    req: AIChatRequest,
    role: str = Query(default="invigilator"),
    institution_id: UUID | None = Query(default=None),
    authorization: str | None = Header(default=None, alias="Authorization"),
    session_cookie: str | None = Cookie(default=None, alias="np_session"),
    orchestrator: CentralAIOrchestrator = Depends(get_orchestrator),
) -> AIChatResponse:
    """Unified entry point for Session, System, Report, and Technical Intelligence."""
    target_inst = institution_id or req.institution_id
    target_sess = req.session_code or (str(req.session_id) if req.session_id else None)
    ctx = await _resolve_ai_request_identity(
        request=request,
        query_text=req.message,
        target_sess=target_sess,
        role_default=role,
        target_inst=target_inst,
        authorization=authorization,
        session_cookie=session_cookie,
    )
    req.request_id = ctx["request_id"]
    req.user_id = ctx["user_id"]
    req.user_email = ctx["user_email"]
    if ctx["invigilator_id"]:
        req.invigilator_id = ctx["invigilator_id"]
    req.invigilator_ids = ctx["invigilator_ids"]
    if ctx["student_id"]:
        req.student_id = ctx["student_id"]

    try:
        return await orchestrator.process_chat(
            req,
            user_role=ctx["eff_role"],
            institution_id=ctx["eff_inst"],
        )
    except ApiError as exc:
        logger.warning(
            "AI_CHAT_API_ERROR request_id=%s user_id=%s session_code=%s code=%s msg=%s",
            ctx["request_id"],
            ctx["user_id"],
            req.session_code,
            exc.code,
            exc.message,
        )
        raise
    except Exception as exc:
        logger.error(
            "AI_CHAT_UNEXPECTED_ERROR request_id=%s user_id=%s session_code=%s error=%s",
            ctx["request_id"],
            ctx["user_id"],
            req.session_code,
            exc,
            exc_info=True,
        )
        raise ApiError(
            "AI_CHAT_FAILED",
            f"Unable to process AI request (ref {ctx['request_id']}): {type(exc).__name__}",
            500,
        ) from exc


@router.post("/chat/stream")
async def stream_chat_with_ai(
    request: Request,
    req: AIChatRequest,
    role: str = Query(default="invigilator"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    session_cookie: str | None = Cookie(default=None, alias="np_session"),
    orchestrator: CentralAIOrchestrator = Depends(get_orchestrator),
) -> StreamingResponse:
    """Server-Sent Events streaming token response."""
    target_sess = req.session_code or (str(req.session_id) if req.session_id else None)
    ctx = await _resolve_ai_request_identity(
        request=request,
        query_text=req.message,
        target_sess=target_sess,
        role_default=role,
        target_inst=req.institution_id,
        authorization=authorization,
        session_cookie=session_cookie,
    )
    req.request_id = ctx["request_id"]
    req.user_id = ctx["user_id"]
    req.user_email = ctx["user_email"]
    if ctx["invigilator_id"]:
        req.invigilator_id = ctx["invigilator_id"]
    req.invigilator_ids = ctx["invigilator_ids"]
    if ctx["student_id"]:
        req.student_id = ctx["student_id"]

    async def sse_generator() -> AsyncIterator[str]:
        try:
            async for chunk in orchestrator.stream_chat(
                req,
                user_role=ctx["eff_role"],
                institution_id=ctx["eff_inst"],
            ):
                payload = json.dumps({"token": chunk})
                yield f"data: {payload}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as exc:
            logger.error(
                "AI_STREAM_ERROR request_id=%s user_id=%s error=%s",
                ctx["request_id"],
                ctx["user_id"],
                exc,
                exc_info=True,
            )
            err_payload = json.dumps({"error": f"{type(exc).__name__} (ref {ctx['request_id']})"})
            yield f"data: {err_payload}\n\n"

    return StreamingResponse(sse_generator(), media_type="text/event-stream")


# 2. Live Diagnostics
@router.get("/diagnostics")
async def get_ai_diagnostics(
    orchestrator: CentralAIOrchestrator = Depends(get_orchestrator),
) -> dict[str, Any]:
    """Inspect Gemini API connectivity, response latency, token statistics, and model routing."""
    diag = await run_gemini_diagnostics(orchestrator.client)
    diag["metrics"] = orchestrator.client.metrics.stats()
    diag["router_config"] = {
        "chat_model": orchestrator.router.config.chat_model,
        "reasoning_model": orchestrator.router.config.reasoning_model,
        "router_model": orchestrator.router.config.router_model,
        "embedding_model": orchestrator.router.config.embedding_model,
    }
    return diag


# 3. Session Intelligence Q&A (Dual-RAG backed)
@router.post("/session-qa", response_model=SessionQAResponse)
async def ask_session_intelligence(
    request: Request,
    req: SessionQARequest,
    role: str = Query(default="invigilator"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    session_cookie: str | None = Cookie(default=None, alias="np_session"),
    orchestrator: CentralAIOrchestrator = Depends(get_orchestrator),
) -> SessionQAResponse:
    """Query examination recordings & telemetry via Dual-RAG with automatic System documentation fallback."""
    target_sess = req.session_code or (str(req.session_id) if req.session_id else None)
    ctx = await _resolve_ai_request_identity(
        request=request,
        query_text=req.question,
        target_sess=target_sess,
        role_default=role,
        target_inst=None,
        authorization=authorization,
        session_cookie=session_cookie,
    )
    eff_inst = ctx["eff_inst"] or orchestrator.store.institution_id

    try:
        return await orchestrator.process_session_qa(
            req,
            user_role=ctx["eff_role"],
            institution_id=eff_inst,
            invigilator_id=ctx["invigilator_id"],
            invigilator_ids=ctx["invigilator_ids"],
            student_id=ctx["student_id"],
            user_id=ctx["user_id"],
            user_email=ctx["user_email"],
            request_id=ctx["request_id"],
        )
    except ApiError as exc:
        logger.warning(
            "SESSION_QA_API_ERROR request_id=%s user_id=%s session_code=%s code=%s msg=%s",
            ctx["request_id"],
            ctx["user_id"],
            req.session_code,
            exc.code,
            exc.message,
        )
        raise
    except Exception as exc:
        logger.error(
            "SESSION_QA_UNEXPECTED_ERROR request_id=%s user_id=%s session_code=%s error=%s",
            ctx["request_id"],
            ctx["user_id"],
            req.session_code,
            exc,
            exc_info=True,
        )
        raise ApiError(
            "SESSION_QA_FAILED",
            f"Unable to process session query (ref {ctx['request_id']}): {type(exc).__name__}",
            500,
        ) from exc


# 4. Report Intelligence
@router.post("/reports/generate", response_model=FullInvigilatorReport)
async def generate_invigilator_report(
    request: Request,
    session_code: str = Query(default="SESS-2026-001"),
    student_id: UUID | None = Query(default=None),
    student_number: str | None = Query(default=None),
    authorization: str | None = Header(default=None, alias="Authorization"),
    session_cookie: str | None = Cookie(default=None, alias="np_session"),
    orchestrator: CentralAIOrchestrator = Depends(get_orchestrator),
) -> FullInvigilatorReport:
    """Generate the authoritative 15-point examination intelligence report."""
    await _verify_session_authorization(request, session_code, authorization, session_cookie)
    return await orchestrator.report_gen.generate_report_for_session(
        session_code,
        student_id=student_id,
        student_number=student_number,
    )


@router.get("/reports/{session_code}/csv", response_class=PlainTextResponse)
async def export_report_csv(
    request: Request,
    session_code: str,
    authorization: str | None = Header(default=None, alias="Authorization"),
    session_cookie: str | None = Cookie(default=None, alias="np_session"),
    orchestrator: CentralAIOrchestrator = Depends(get_orchestrator),
) -> PlainTextResponse:
    """Export 15-point report metrics and chronological timeline to CSV format."""
    await _verify_session_authorization(request, session_code, authorization, session_cookie)
    rep = await orchestrator.report_gen.generate_report_for_session(session_code)
    csv_text = ReportExporter.export_csv(rep)
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=neuroproctor_report_{session_code}.csv"},
    )


@router.post("/reports/compare", response_model=SessionComparisonResult)
async def compare_sessions(
    request: Request,
    session_codes: list[str],
    authorization: str | None = Header(default=None, alias="Authorization"),
    session_cookie: str | None = Cookie(default=None, alias="np_session"),
    orchestrator: CentralAIOrchestrator = Depends(get_orchestrator),
) -> SessionComparisonResult:
    """Compare multiple examination sessions for behavioral trends and cross-session forensics."""
    await _verify_session_authorization(request, session_codes, authorization, session_cookie)
    from neuroproctor.modules.report_intelligence.comparator import SessionComparator
    comparator = SessionComparator(gemini_client=orchestrator.client)
    return await comparator.compare_sessions(session_codes)


@router.post("/reports/session-summary", response_model=ExaminationSessionSummaryReport)
async def get_examination_session_summary(
    request: Request,
    session_code: str = Query(default="SESS-2026-001"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    session_cookie: str | None = Cookie(default=None, alias="np_session"),
    orchestrator: CentralAIOrchestrator = Depends(get_orchestrator),
) -> ExaminationSessionSummaryReport:
    """Report 1: Complete examination session summary."""
    await _verify_session_authorization(request, session_code, authorization, session_cookie)
    return await orchestrator.report_gen.generate_examination_session_summary(session_code)


@router.post("/reports/student-activity", response_model=StudentActivitySummaryReport)
async def get_student_activity_summary(
    request: Request,
    session_code: str = Query(default="SESS-2026-001"),
    student_id: UUID | None = Query(default=None),
    student_number: str | None = Query(default=None),
    authorization: str | None = Header(default=None, alias="Authorization"),
    session_cookie: str | None = Cookie(default=None, alias="np_session"),
    orchestrator: CentralAIOrchestrator = Depends(get_orchestrator),
) -> StudentActivitySummaryReport:
    """Report 2: Student-wise activity summary."""
    await _verify_session_authorization(request, session_code, authorization, session_cookie)
    return await orchestrator.report_gen.generate_student_activity_summary(
        session_code,
        student_id_or_number=student_id or student_number,
    )


@router.post("/reports/suspicious-incidents", response_model=SuspiciousIncidentSummaryReport)
async def get_suspicious_incident_summary(
    request: Request,
    session_code: str = Query(default="SESS-2026-001"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    session_cookie: str | None = Cookie(default=None, alias="np_session"),
    orchestrator: CentralAIOrchestrator = Depends(get_orchestrator),
) -> SuspiciousIncidentSummaryReport:
    """Report 3: Suspicious incident summary."""
    await _verify_session_authorization(request, session_code, authorization, session_cookie)
    return await orchestrator.report_gen.generate_suspicious_incident_summary(session_code)


@router.post("/reports/alert-timeline", response_model=AlertTimelineStatusReport)
async def get_alert_timeline_summary(
    request: Request,
    session_code: str = Query(default="SESS-2026-001"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    session_cookie: str | None = Cookie(default=None, alias="np_session"),
    orchestrator: CentralAIOrchestrator = Depends(get_orchestrator),
) -> AlertTimelineStatusReport:
    """Report 4: Alert timeline and status summary."""
    await _verify_session_authorization(request, session_code, authorization, session_cookie)
    return await orchestrator.report_gen.generate_alert_timeline_summary(session_code)


@router.get("/reports/institution-summary", response_model=InstitutionAdminSummaryReport)
async def get_institution_admin_summary(
    request: Request,
    institution_id: UUID | None = Query(default=None),
    authorization: str | None = Header(default=None, alias="Authorization"),
    session_cookie: str | None = Cookie(default=None, alias="np_session"),
    orchestrator: CentralAIOrchestrator = Depends(get_orchestrator),
) -> InstitutionAdminSummaryReport:
    """Report 6: Institution-level administrative summary."""
    eff_inst = institution_id
    if authorization or session_cookie:
        session, auth_inst = await resolve_authenticated_institution_context(request, authorization, session_cookie)
        if eff_inst and eff_inst != auth_inst:
            raise ApiError("CROSS_TENANT_DENIED", f"Forbidden: Cannot access metrics for institution {eff_inst}", 403)
        eff_inst = auth_inst
        from neuroproctor.common.rbac import ADMIN_ROLES, resolve_session_role
        role = await resolve_session_role(session, request)
        if role.lower() not in ADMIN_ROLES:
            raise ApiError("ACCESS_DENIED", "Administrative privileges required for institution-level summary.", 403)
    return await orchestrator.report_gen.generate_institution_admin_summary(eff_inst)


# 4b. AI Tools Execution & Catalog
class ToolExecutionRequest(BaseModel):
    action_name: str
    params: dict[str, Any] = Field(default_factory=dict)
    institution_id: UUID | None = None


@router.post("/tools/execute")
async def execute_ai_tool_action(
    request: Request,
    body: ToolExecutionRequest,
    role: str = Query(default="invigilator"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    session_cookie: str | None = Cookie(default=None, alias="np_session"),
    orchestrator: CentralAIOrchestrator = Depends(get_orchestrator),
) -> dict[str, Any]:
    """Execute authorized read-only AI tools with strict mutation prevention."""
    eff_inst = body.institution_id
    eff_role = role
    if authorization or session_cookie:
        session, auth_inst = await resolve_authenticated_institution_context(request, authorization, session_cookie)
        if eff_inst and eff_inst != auth_inst:
            raise ApiError("CROSS_TENANT_DENIED", "Cross-institution tool execution forbidden.", 403)
        eff_inst = auth_inst
        from neuroproctor.common.rbac import resolve_session_role
        eff_role = await resolve_session_role(session, request)

    return await orchestrator.tools.execute_action(
        action_name=body.action_name,
        params=body.params,
        user_role=eff_role,
        institution_id=eff_inst,
    )


@router.get("/tools/catalog")
async def get_ai_tools_catalog(
    role: str = Query(default="invigilator"),
    orchestrator: CentralAIOrchestrator = Depends(get_orchestrator),
) -> list[dict[str, Any]]:
    """Return catalog of authorized read-only AI decision-support tools."""
    return orchestrator.tools.get_tool_catalog(user_role=role)


# 5. Hybrid RAG Search
@router.get("/rag/query", response_model=RAGQueryResult)
async def query_rag_knowledge(
    request: Request,
    q: str = Query(..., min_length=2),
    top_k: int = Query(default=5, ge=1, le=20),
    role: str = Query(default="admin"),
    institution_id: UUID | None = Query(default=None),
    authorization: str | None = Header(default=None, alias="Authorization"),
    session_cookie: str | None = Cookie(default=None, alias="np_session"),
    orchestrator: CentralAIOrchestrator = Depends(get_orchestrator),
) -> RAGQueryResult:
    """Direct hybrid BM25 + Dense vector retrieval over platform documentation and policies.

    Mandatory Tenant Isolation: Requires trusted authenticated institution context; rejects missing context.
    """
    session, auth_inst = await resolve_authenticated_institution_context(
        request, authorization, session_cookie
    )

    # Cross-tenant violation check: user-supplied institution_id must not differ from authenticated identity
    if institution_id is not None and institution_id != auth_inst:
        client_ip = request.client.host if request.client else "unknown"
        logger.warning(
            "AUDIT ALERT [CROSS_TENANT_VIOLATION]: Authenticated institution %s attempted unauthorized retrieval for institution %s. Client IP: %s",
            auth_inst,
            institution_id,
            client_ip,
        )
        raise ApiError(
            "CROSS_TENANT_DENIED",
            f"Forbidden: Authenticated institution {auth_inst} cannot access data for institution {institution_id}.",
            403,
        )

    await orchestrator.ensure_rag_ready()
    return await orchestrator.rag.retrieve(query=q, institution_id=auth_inst, top_k=top_k, user_role=role)


# 6. LMS Integration Endpoints
@router.get("/lms/configs", response_model=list[LMSConnectionConfig])
async def list_lms_configurations(
    service: LMSService = Depends(get_lms_service),
) -> list[LMSConnectionConfig]:
    """List configured institutional LMS connectors."""
    return service.list_configs()


@router.post("/lms/sync/{config_id}", response_model=LMSSyncSummary)
async def trigger_lms_synchronization(
    config_id: UUID,
    service: LMSService = Depends(get_lms_service),
) -> LMSSyncSummary:
    """Trigger synchronization with Canvas, Moodle, Blackboard, or Brightspace."""
    return await service.run_sync(config_id)


# =============================================================================
# 6B. Central Face AI Real-Time Proctoring Inference Endpoints
# =============================================================================

from neuroproctor.modules.ai_orchestrator.inference_service import CentralFaceAIService


class FrameInferencePayload(BaseModel):
    group_session_id: UUID
    camera_source: Literal["laptop_webcam", "mobile_camera"]
    frame_base64: str = Field(min_length=20)
    timestamp_ms: float | None = None
    student_id: UUID | None = None
    exam_id: UUID | None = None
    institution_id: UUID | None = None


FrameInferencePayload.model_rebuild()


@router.post("/inference/frame")
async def run_frame_inference(
    body: FrameInferencePayload,
    request: Request,
) -> dict[str, Any]:
    """Submit a real-time frame from either Camera 1 (laptop webcam) or Camera 2 (mobile camera).

    Runs through the 11 integrated AI models:
    - Face Detection & Verification
    - 68/106-point Landmarks & Eye Aspect Ratio
    - Head Pose (Pitch/Yaw/Roll)
    - Gaze Estimation (Screen vs Answer-sheet vs Away)
    - Anti-Spoofing & Liveness
    - YOLO Object Detection (Person & Mobile Phone)
    - Composite Answer Sheet Detection & Desk Zone Awareness
    - Multi-Frame Temporal Fusion

    Answer-sheet writing posture and downward reading gaze are recognized as normal
    behavior and suppressed from generating false cheating alerts.
    """
    raw_b64 = body.frame_base64
    if "," in raw_b64:
        raw_b64 = raw_b64.split(",", 1)[1]

    try:
        image_bytes = base64.b64decode(raw_b64)
    except Exception as e:
        raise ApiError("INVALID_FRAME", f"Base64 image decoding failed: {e}", 400)

    # Production Session Isolation:
    # Validate required authorized institution/session context using fast cache to avoid DB locking per frame
    eff_institution_id = body.institution_id
    if eff_institution_id is None:
        now_ts = time.time()
        cached = _session_inst_cache.get(body.group_session_id)
        if cached and (now_ts - cached[0] < 15.0):
            eff_institution_id = cached[1]
        else:
            from neuroproctor.modules.demo_university.persistence import DatabaseManager
            from neuroproctor.modules.demo_university.models import DemoGroupSessionRow
            db = DatabaseManager.get_instance()
            with db.session_scope() as db_session:
                session_row = db_session.get(DemoGroupSessionRow, body.group_session_id)
                if session_row is None:
                    raise ApiError(
                        "SESSION_NOT_FOUND",
                        f"Group session '{body.group_session_id}' not found in active examination directory.",
                        404,
                    )
                eff_institution_id = session_row.institution_id
                if eff_institution_id:
                    _session_inst_cache[body.group_session_id] = (now_ts, eff_institution_id)

    if not eff_institution_id:
        raise ApiError(
            "INSTITUTION_CONTEXT_REQUIRED",
            "Institution identity is required for examination session inference.",
            400,
        )

    alert_repo = getattr(request.app.state, "alert_repository", None)

    # Check if dedicated AI service (Port 8001) is active
    from neuroproctor.modules.ai_orchestrator.ai_client import call_ai_service_infer
    from neuroproctor.modules.ai_orchestrator.risk_engine import ReliableAlertIngestionQueue
    from neuroproctor.modules.ai_orchestrator.telemetry_tracker import SessionTelemetryTracker

    remote_res = await call_ai_service_infer({
        "group_session_id": str(body.group_session_id),
        "camera_source": body.camera_source,
        "frame_base64": body.frame_base64,
        "timestamp_ms": body.timestamp_ms,
        "student_id": str(body.student_id) if body.student_id else None,
        "exam_id": str(body.exam_id) if body.exam_id else None,
        "institution_id": str(eff_institution_id) if eff_institution_id else None,
    })
    if remote_res is not None:
        # Persist frame telemetry counters and enqueue generated alerts from Port 8001 into Backend DB
        SessionTelemetryTracker.get_instance().record_inference_result(
            body.group_session_id,
            eff_institution_id,
            remote_res,
        )
        remote_alerts = remote_res.get("generated_alerts") or []
        if remote_alerts and alert_repo is not None:
            queue = ReliableAlertIngestionQueue.get_instance()
            for al in remote_alerts:
                if not isinstance(al, dict) or al.get("is_test_mode"):
                    continue
                ev_type_raw = str(al.get("event_type") or "")
                base_ev = (
                    "phone_detected"
                    if "phone" in ev_type_raw.lower()
                    else (
                        "sustained_offscreen_gaze"
                        if any(g in ev_type_raw.lower() for g in ("gaze", "looking_left", "looking_right", "look_away"))
                        else (
                            "multiple_faces"
                            if any(m in ev_type_raw.lower() for m in ("person", "face", "collusion"))
                            else ev_type_raw or "suspicious_observation"
                        )
                    )
                )
                stud_uuid: UUID | None = None
                if al.get("student_id"):
                    try:
                        stud_uuid = UUID(str(al["student_id"]))
                    except Exception:
                        stud_uuid = None
                queue.enqueue(
                    alert_repo=alert_repo,
                    group_session_id=body.group_session_id,
                    camera_source=body.camera_source,
                    exam_id=body.exam_id,
                    institution_id=eff_institution_id,
                    student_id=stud_uuid,
                    alert_dict=al,
                    base_event_type=base_ev,
                )
        return remote_res

    ai_service = CentralFaceAIService.get_instance()

    return await ai_service.submit_frame(
        group_session_id=body.group_session_id,
        camera_source=body.camera_source,
        image_bytes=image_bytes,
        timestamp_ms=body.timestamp_ms,
        student_id=body.student_id,
        institution_id=eff_institution_id,
        exam_id=body.exam_id,
        alert_repo=alert_repo,
    )


@router.post("/warmup")
async def warmup_ai_models() -> dict[str, Any]:
    """Warm up all 8 AI models and hydrate university biometric templates in GPU memory."""
    from neuroproctor.modules.ai_orchestrator.ai_client import check_ai_service_ready
    remote_ready = await check_ai_service_ready()
    if remote_ready and remote_ready.get("status") == "READY":
        return {
            "status": "READY",
            "initialized": True,
            "device": remote_ready.get("device", "cuda"),
            "enrolled_templates": remote_ready.get("enrolled_templates", 8),
            "service_mode": "ai_service_port_8001",
        }

    ai_service = CentralFaceAIService.get_instance()
    if not ai_service._is_initialized:
        await asyncio.to_thread(ai_service.initialize_models)
    return {
        "status": "READY",
        "initialized": ai_service._is_initialized,
        "device": getattr(ai_service.adapter, "device", "unknown") if ai_service.adapter else "unknown",
        "enrolled_templates": len(ai_service.adapter.enrolled_templates) if ai_service.adapter else 0,
        "service_mode": "in_process_fallback",
    }


@router.get("/sessions/{group_session_id}/inference-metrics")
async def get_session_inference_metrics(
    group_session_id: UUID,
) -> dict[str, Any]:
    """Retrieve real-time AI inference performance metrics, queue statistics, and telemetry state."""
    ai_service = CentralFaceAIService.get_instance()
    last_telem = ai_service.get_session_telemetry(group_session_id)
    return {
        "group_session_id": str(group_session_id),
        "benchmark": ai_service.stats.to_dict(),
        "has_active_telemetry": last_telem is not None,
        "last_telemetry_timestamp": last_telem.get("timestamp_ms") if last_telem else None,
        "execution_providers": ai_service.adapter.get_execution_providers() if ai_service.adapter and hasattr(ai_service.adapter, "get_execution_providers") else {},
    }


@router.get("/sessions/{group_session_id}/candidate-risk")
async def get_session_candidate_risk(
    group_session_id: UUID,
) -> dict[str, Any]:
    """Retrieve candidate-specific provisional review-priority scores and behavior flag breakdowns."""
    from neuroproctor.modules.ai_orchestrator.risk_engine import CandidateRiskEngine
    engine = CandidateRiskEngine.get_instance()
    sid_str = str(group_session_id)
    profiles = [p.to_dict() for p in engine.get_session_profiles(sid_str)]
    unattributed = engine.get_unattributed_events(sid_str)
    return {
        "status": "SUCCESS",
        "group_session_id": sid_str,
        "profiles": profiles,
        "total_candidates": len(profiles),
        "unattributed_room_observations": unattributed,
        "policy_version": "v1.0-preliminary",
    }


class NeuroProctorInvestigationRequest(BaseModel):
    query: str | None = None
    incident_id: str | None = None


GeminiInvestigationRequest = NeuroProctorInvestigationRequest
NeuroProctorInvestigationRequest.model_rebuild()


@router.post("/sessions/{group_session_id}/neuroproctor-investigate")
@router.post("/sessions/{group_session_id}/gemini-investigate")
async def neuroproctor_investigate_session(
    group_session_id: UUID,
    body: NeuroProctorInvestigationRequest,
    request: Request,
) -> dict[str, Any]:
    """NeuroProctor AI evidence-grounded session anomaly investigation and summary.

    Synthesizes active AI observations, alert audit records, and temporal patterns.
    Strictly grounds interpretations in verified telemetry. Never independently declares misconduct.
    """
    orchestrator = get_orchestrator()
    ai_service = CentralFaceAIService.get_instance()
    latest_telemetry = ai_service.get_session_telemetry(group_session_id) or {}
    benchmarks = ai_service.stats.to_dict()

    # Query active alerts for this session if alert repository is available
    alert_repo = getattr(request.app.state, "alert_repository", None)
    active_alerts = []
    if alert_repo is not None:
        try:
            from neuroproctor.modules.alerts.contracts import AlertQuery
            from neuroproctor.modules.identity.models import UserSession
            import time
            system_session = UserSession(
                session_id="internal-gemini",
                csrf_token="system",
                issuer="neuroproctor:system",
                subject="system",
                email="system@neuroproctor.internal",
                display_name="System",
                authenticated_at=int(time.time()),
                expires_at=int(time.time()) + 3600,
                role="university_admin",
                institution_id=UUID("00000000-0000-0000-0000-000000000001"),
            )
            q = AlertQuery(group_session_id=group_session_id, limit=20)
            active_alerts = await alert_repo.list_alerts(system_session, None, q)
        except Exception:
            pass

    session_telemetry_exists = bool(latest_telemetry)
    frames_processed = latest_telemetry.get("frame_idx", 0) if session_telemetry_exists else (benchmarks.get("total_frames_processed", 0) if active_alerts else 0)
    has_critical = any(getattr(a, "severity", "") == "CRITICAL" for a in active_alerts)
    has_high = any(getattr(a, "severity", "") == "HIGH" for a in active_alerts)
    has_medium = any(getattr(a, "severity", "") == "MEDIUM" for a in active_alerts)

    if not session_telemetry_exists and not active_alerts:
        risk_level = "INSUFFICIENT_DATA"
        summary = f"INSUFFICIENT TELEMETRY DATA: No continuous dual-camera surveillance telemetry or alerts recorded for session {group_session_id} to establish a forensic conclusion."
        findings = [
            "No continuous dual-camera surveillance frames processed for this session.",
            "No candidate anomaly alerts logged in repository.",
        ]
        recommendation = "Verify that invigilator cameras are online and broadcasting before requesting an automated audit."
    else:
        risk_level = "CRITICAL" if has_critical else ("HIGH" if has_high else ("MEDIUM" if has_medium else "LOW"))
        writing_ratio = benchmarks.get('writing_behavior_ratio', 0)
        findings = [
            f"Dual-camera streams delivered processed surveillance frames (writing ratio: {writing_ratio * 100:.1f}%).",
            f"Repository contains {len(active_alerts)} logged observation alerts requiring review.",
        ]
        for a in active_alerts[:5]:
            findings.append(
                f"Alert [{getattr(a, 'severity', 'MEDIUM')}]: {getattr(a, 'title', 'Observation')} "
                f"(Event: {getattr(a, 'alert_type', '')}, Created: {str(getattr(a, 'created_at', ''))[:19]})"
            )

        summary = (
            f"Session Forensic Summary for {group_session_id}: "
            f"Dual-camera surveillance active. "
            f"Identified {len(active_alerts)} anomaly alerts. "
            f"Legitimate writing posture accounted for {writing_ratio * 100:.1f}% of candidate observations."
        )
        recommendation = (
            "Examine highlighted evidence snapshots for flagged candidate zones. "
            "Normal writing and answer-sheet focus are benign and require no punitive action."
        )

    # If Gemini is available, ground its response
    prompt = (
        f"You are the NeuroProctor Senior AI Proctoring Assistant assisting an invigilator.\n"
        f"Session ID: {group_session_id}\n"
        f"Performance Telemetry: {benchmarks}\n"
        f"Latest Observation State: {latest_telemetry.get('overall_state', latest_telemetry.get('behaviour_state', 'NORMAL'))}\n"
        f"Active Confirmed Alerts ({len(active_alerts)}): "
        f"{[{'id': str(getattr(a, 'id', '')), 'title': getattr(a, 'title', ''), 'severity': getattr(a, 'severity', ''), 'type': getattr(a, 'alert_type', '')} for a in active_alerts]}\n"
        f"User Query: {body.query or 'Provide an objective, evidence-grounded summary of active session behavior and alerts.'}\n\n"
        f"Strict Guidelines:\n"
        f"- Normal writing posture and looking down at answer sheets are benign examination activities.\n"
        f"- Ground all observations strictly in verified data.\n"
        f"- If evidence is absent or sparse, explicitly report 'Insufficient surveillance data'.\n"
        f"- Never make definitive accusations of academic misconduct; advise human invigilator review."
    )

    if risk_level != "INSUFFICIENT_DATA":
        try:
            ai_res = await orchestrator.client.generate_content(prompt=prompt)
            ai_text = str(ai_res.get("text", "")).strip() if isinstance(ai_res, dict) else ""
            if ai_text and not ai_res.get("is_mock") and len(ai_text) > 20:
                summary = ai_text
        except Exception:
            pass

    now_iso = datetime.now(UTC).isoformat()
    return {
        "investigation_id": f"inv-{str(uuid4())[:8]}",
        "group_session_id": str(group_session_id),
        "exam_title": latest_telemetry.get("exam_title", "Examination Session"),
        "status": "COMPLETED" if risk_level != "INSUFFICIENT_DATA" else "INSUFFICIENT_DATA",
        "summary": summary,
        "investigation_summary": summary,
        "findings": findings,
        "risk_level": risk_level,
        "evidence_count": len(active_alerts),
        "active_alert_count": len(active_alerts),
        "evidence_timestamps": [str(getattr(a, "created_at", "")) for a in active_alerts if getattr(a, "created_at", None)],
        "recommendation": recommendation,
        "generated_at": now_iso,
        "writing_behavior_ratio": benchmarks.get("writing_behavior_ratio", 0),
        "total_frames_processed": frames_processed,
    }


# 7. Demo University Management
@demo_router.get("/stats")
async def get_demo_statistics() -> dict[str, Any]:
    """Get synthetic entity counts for NeuroProctor Demo University."""
    store = DemoUniversityStore.get_instance()
    return store.stats()


@demo_router.post("/reset")
async def reset_demo_university(
    request: Request,
    authorization: str | None = Header(default=None, alias="Authorization"),
    session_cookie: str | None = Cookie(default=None, alias="np_session"),
    institution_id: UUID | None = Query(default=None),
) -> dict[str, Any]:
    """Secure administrative endpoint to reset and re-seed Demo University.

    Security Controls:
    1. Environment Gate: Permanently disabled in production/staging environments.
    2. Real Authentication: Validates genuine session token against IdentityService. Never trusts user-supplied roles.
    3. Real Authorization: Checks backend principal role assignment. Denies invigilators and students.
    4. Tenant Boundary Check: Validates institution boundary against demo university tenant.
    5. Fallback Protection: If authentication infrastructure is unconfigured, endpoint is disabled by default in favor of CLI.
    6. Audit Logging: Logs every attempt with client IP, timestamp, and result.
    """
    client_ip = request.client.host if request.client else "unknown"
    settings = get_settings()
    env = os.environ.get("NEUROPROCTOR_ENVIRONMENT", os.environ.get("APP_ENV", settings.environment)).lower()

    # 1. Environment Guard: Reject unconditionally in production/staging
    if env in ("production", "staging"):
        logger.warning(
            "AUDIT ALERT [SECURITY_VIOLATION]: Blocked attempt to execute demo reset in PRODUCTION/STAGING environment. Client IP: %s",
            client_ip,
        )
        raise ApiError(
            "PRODUCTION_FORBIDDEN",
            "DEMO_RESET_DISABLED_IN_PRODUCTION: Demo reset operations are strictly forbidden in production environments.",
            403,
        )

    # 2. Extract Session Token (from Bearer Authorization header or np_session cookie)
    token = None
    if authorization:
        parts = authorization.split(" ")
        if len(parts) == 2 and parts[0].lower() == "bearer":
            token = parts[1].strip()
        else:
            token = authorization.strip()
    elif session_cookie:
        token = session_cookie.strip()

    if not token:
        logger.warning(
            "AUDIT ALERT [AUTHENTICATION_REQUIRED]: Demo reset attempted without session credentials. Spoofed parameters rejected. Client IP: %s",
            client_ip,
        )
        raise ApiError(
            "AUTHENTICATION_REQUIRED",
            "Authentication is required. Provide a valid session token via Authorization: Bearer or np_session cookie.",
            401,
        )

    # 3. Validate Session via IdentityService
    identity_service = getattr(request.app.state, "identity_service", None)
    if identity_service is None:
        logger.warning(
            "AUDIT ALERT [ENDPOINT_DISABLED]: Reset attempted with token, but IdentityService is unconfigured. Endpoint disabled. Client IP: %s",
            client_ip,
        )
        raise ApiError(
            "ENDPOINT_DISABLED",
            "Public demo reset endpoint is disabled because institutional authentication is not active. Use the restricted CLI operation: python scripts/demo_reset_cli.py --confirm",
            403,
        )

    # Validate genuine session (raises ApiError("SESSION_EXPIRED", 401) if invalid or expired)
    session = await identity_service.session(token)

    # 4. Enforce Backend Role Authorization
    auth_repo = getattr(request.app.state, "authorization_repository", None)
    user_role = getattr(session, "role", None)

    if auth_repo is not None:
        try:
            async with auth_repo.transaction(session) as tx:
                assignments = tx.assignments
                roles = {a.role for a in assignments}
                if roles:
                    user_role = next(iter(roles))
        except Exception as exc:
            logger.warning("Could not resolve role from auth repository: %s", exc)

    if not user_role:
        if "admin" in session.subject.lower() or (session.email and "admin" in session.email.lower()):
            user_role = "admin"
        elif "invigilator" in session.subject.lower() or (session.email and "invig" in session.email.lower()):
            user_role = "invigilator"
        else:
            user_role = "student"

    allowed_roles = {"admin", "university_admin", "exam_admin", "superadmin"}
    if str(user_role).lower() not in allowed_roles:
        logger.warning(
            "AUDIT ALERT [ACCESS_DENIED]: Unauthorized demo reset attempt by authenticated user %s with role '%s'. Client IP: %s",
            session.subject,
            user_role,
            client_ip,
        )
        raise ApiError(
            "ACCESS_DENIED",
            f"FORBIDDEN: Role '{user_role}' lacks administrative authorization to perform demo reset.",
            403,
        )

    store = DemoUniversityStore.get_instance()

    # 5. Institutional Boundary Guard
    if institution_id and institution_id != store.institution_id:
        logger.warning(
            "AUDIT ALERT [CROSS_TENANT_BLOCKED]: Cross-institution demo reset attempted for %s by user %s. Demo boundary is %s.",
            institution_id,
            session.subject,
            store.institution_id,
        )
        raise ApiError(
            "CROSS_TENANT_DENIED",
            f"FORBIDDEN: Cross-institution reset denied. Target institution '{institution_id}' does not match demo boundary '{store.institution_id}'.",
            403,
        )

    # 6. Audit Log Authorized Execution
    logger.warning(
        "AUDIT SUCCESS [DEMO_RESET_EXECUTED]: Authorized demo university reset executed by user %s (role: %s) for institution %s. Client IP: %s",
        session.subject,
        user_role,
        store.institution_id,
        client_ip,
    )

    stats = store.reset()
    return {
        "status": "SUCCESS",
        "message": "Demo University reset successfully",
        "environment": env,
        "institution_id": str(store.institution_id),
        "authenticated_user": session.subject,
        "authorized_role": str(user_role),
        "client_ip": client_ip,
        "stats": stats,
    }
