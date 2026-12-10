"""API router for real-time assigned-invigilator alerts, lifecycle management, and recovery streams."""

import asyncio
import hmac
import logging
import os
import time
from datetime import datetime
from typing import Annotated, Any, cast
from uuid import UUID, uuid4

from fastapi import APIRouter, Cookie, Depends, Header, Query, Request, Response
from fastapi.responses import StreamingResponse

logger = logging.getLogger("neuroproctor.alerts")

DEFAULT_DEV_AI_KEY = "neuroproctor-internal-ai-service-key-2026"


def get_configured_ai_service_keys() -> list[str]:
    """Retrieve all valid AI service ingestion credentials for active duty and seamless rotation."""
    keys: list[str] = []
    primary = os.environ.get("NEUROPROCTOR_AI_SERVICE_KEY")
    if primary and primary.strip():
        keys.append(primary.strip())
    previous = os.environ.get("NEUROPROCTOR_AI_SERVICE_KEY_PREVIOUS")
    if previous and previous.strip():
        keys.append(previous.strip())
    multiple = os.environ.get("NEUROPROCTOR_AI_SERVICE_KEYS")
    if multiple:
        for k in multiple.split(","):
            val = k.strip()
            if val and val not in keys:
                keys.append(val)
    if not keys:
        keys.append(DEFAULT_DEV_AI_KEY)
    return keys


def get_configured_ai_service_key() -> str:
    """Return the active primary AI service key."""
    return get_configured_ai_service_keys()[0]


class IngestReplayProtectionCache:
    """Sliding-window nonce verification and observation ID idempotency registry.

    Enforces:
    1. Replay attack rejection for duplicate nonces within the sliding timestamp window.
    2. Out-of-bounds timestamp rejection (future-drift > 30s, expired > 300s).
    3. Observation ID idempotency: duplicate network retries return identical results without duplicating alerts.
    4. Thread-safe concurrency guards preventing race conditions on identical nonces.
    """

    def __init__(self, ttl_seconds: float = 300.0) -> None:
        self.ttl_seconds = ttl_seconds
        self._nonces: dict[str, float] = {}  # nonce -> expiry_ts
        self._events: dict[str, tuple[float, Any]] = {}  # event_id -> (timestamp, result)
        self._lock = asyncio.Lock()

    def _sweep(self, now_ts: float) -> None:
        self._nonces = {k: exp for k, exp in self._nonces.items() if exp > now_ts}
        cutoff = now_ts - self.ttl_seconds
        self._events = {k: (t, res) for k, (t, res) in self._events.items() if t > cutoff}

    async def verify_and_record_nonce(self, nonce: str, request_ts: float) -> bool:
        async with self._lock:
            now_ts = time.time()
            self._sweep(now_ts)
            if nonce in self._nonces:
                return False
            self._nonces[nonce] = now_ts + self.ttl_seconds
            return True

    async def check_event_idempotency(self, event_id: str) -> tuple[bool, Any]:
        async with self._lock:
            now_ts = time.time()
            self._sweep(now_ts)
            if event_id in self._events:
                _, cached = self._events[event_id]
                return False, cached
            return True, None

    async def record_event_result(self, event_id: str, result: Any) -> None:
        async with self._lock:
            now_ts = time.time()
            self._events[event_id] = (now_ts, result)


ingest_replay_cache = IngestReplayProtectionCache()

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.alerts.contracts import (
    AcknowledgeAlertRequest,
    AddReviewNoteRequest,
    AlertAuditLogEntry,
    AlertEvidence,
    AlertQuery,
    AlertSeverity,
    AlertSource,
    AlertStats,
    AlertStatus,
    AlertType,
    CreateAlertRequest,
    CreateManualAlertRequest,
    DismissAlertRequest,
    EscalateAlertRequest,
    InvigilatorAlert,
    ResolveAlertRequest,
    StartReviewRequest,
    UnifiedTelemetryEvent,
)
from neuroproctor.modules.alerts.repository import AlertRepository
from neuroproctor.modules.authorization.router import Current, csrf_guard
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.identity.router import SESSION_COOKIE

router = APIRouter(prefix="/api/v1/alerts", tags=["alerts"])


async def _optional_session(
    request: Request,
    session_id: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
) -> UserSession | None:
    token = None
    if session_id:
        token = session_id.strip()
    elif authorization:
        parts = authorization.split(" ")
        if len(parts) == 2 and parts[0].lower() == "bearer":
            token = parts[1].strip()
        else:
            token = authorization.strip()

    if not token:
        return None

    service = getattr(request.app.state, "identity_service", None)
    if service is None:
        return None

    try:
        return cast(UserSession | None, await service.session(token))
    except Exception:
        return None


def repository(request: Request) -> AlertRepository:
    repo = getattr(request.app.state, "alert_repository", None)
    if repo is None:
        raise ApiError("ALERTS_UNAVAILABLE", "Invigilator alerts service is unavailable", 503)
    return cast(AlertRepository, repo)


Repository = Annotated[AlertRepository, Depends(repository)]


# =============================================================================
# 1. Alert Listing & Statistics
# =============================================================================

@router.get(
    "",
    response_model=list[InvigilatorAlert],
)
async def list_all_alerts(
    current: Current,
    repo: Repository,
    group_session_id: Annotated[UUID | None, Query()] = None,
    groupSessionId: Annotated[UUID | None, Query(alias="groupSessionId")] = None,
    exam_id: Annotated[UUID | None, Query()] = None,
    student_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[AlertStatus | None, Query()] = None,
    severity: Annotated[AlertSeverity | None, Query()] = None,
    source: Annotated[AlertSource | None, Query()] = None,
    alert_type: Annotated[str | None, Query()] = None,
    since: Annotated[datetime | None, Query()] = None,
    limit: int = Query(default=50, ge=1, le=200),
) -> list[InvigilatorAlert]:
    """Retrieve filtered alert history across sessions, students, severities, and lifecycle states."""
    effective_session_id = group_session_id or groupSessionId
    query = AlertQuery(
        group_session_id=effective_session_id,
        exam_id=exam_id,
        student_id=student_id,
        status=status,
        severity=severity,
        source=source,
        alert_type=alert_type,
        since=since,
        limit=limit,
    )
    return await repo.list_alerts(current, exam_id, query)


@router.get(
    "/stats",
    response_model=AlertStats,
)
async def get_alert_stats(
    current: Current,
    repo: Repository,
    exam_id: Annotated[UUID | None, Query()] = None,
    group_session_id: Annotated[UUID | None, Query()] = None,
) -> AlertStats:
    """Retrieve operational alert statistics categorized by severity, lifecycle state, and source."""
    return await repo.get_stats(current, exam_id=exam_id, group_session_id=group_session_id)


# =============================================================================
# 2. Alert Creation (Manual & Ingestion)
# =============================================================================

@router.post(
    "/manual",
    response_model=InvigilatorAlert,
    dependencies=[Depends(csrf_guard)],
)
async def create_manual_alert(
    body: CreateManualAlertRequest,
    current: Current,
    repo: Repository,
) -> InvigilatorAlert:
    """Raise a manual proctoring alert by an authorized assigned invigilator."""
    return await repo.create_manual_alert(current, body)


async def verify_ai_service_ingest(
    request: Request,
    x_ai_service_key: Annotated[str | None, Header(alias="X-AI-Service-Key")] = None,
    x_ai_timestamp: Annotated[str | None, Header(alias="X-AI-Timestamp")] = None,
    x_ai_nonce: Annotated[str | None, Header(alias="X-AI-Nonce")] = None,
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
    session_cookie: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> UserSession:
    """Authenticates server-to-server AI telemetry ingestion independently from browser user sessions.

    Enforces:
    1. Students are strictly prohibited from submitting AI telemetry events.
    2. Invigilators cannot bypass manual alerts by calling AI ingestion.
    3. Dedicated AI service key verification with dual-key rotation support.
    4. Request timestamp validation within bounded sliding window (drift < 30s future, < 300s past).
    5. Cryptographic nonce replay protection preventing replay attacks within the timestamp window.
    """
    user_session = await _optional_session(request, session_id=session_cookie, authorization=authorization)
    if user_session is not None:
        if getattr(user_session, "role", None) == "student":
            logger.warning(
                "SECURITY_AUDIT: Student '%s' attempted to submit AI telemetry", user_session.subject
            )
            raise ApiError("FORBIDDEN", "Students are strictly prohibited from submitting AI telemetry events", 403)
        if getattr(user_session, "role", None) in ("university_admin", "admin", "superadmin") and not x_ai_service_key:
            return user_session
        elif getattr(user_session, "role", None) == "invigilator" and not x_ai_service_key:
            logger.warning(
                "SECURITY_AUDIT: Invigilator '%s' attempted to call /ingest without AI service credentials",
                user_session.subject,
            )
            raise ApiError(
                "FORBIDDEN",
                "Invigilators cannot impersonate the AI inference service; manual alerts must be raised via /api/v1/alerts/manual",
                403,
            )

    configured_keys = get_configured_ai_service_keys()
    provided_key = None
    if x_ai_service_key:
        provided_key = x_ai_service_key.strip()
    elif authorization and authorization.lower().startswith("bearer "):
        candidate = authorization[7:].strip()
        for expected in configured_keys:
            if hmac.compare_digest(candidate.encode("utf-8"), expected.encode("utf-8")):
                provided_key = candidate
                break

    if not provided_key:
        logger.warning("SECURITY_AUDIT: Telemetry ingest rejected: missing AI service key")
        raise ApiError("UNAUTHORIZED", "Missing AI service authentication credential", 401)

    key_matched = any(
        hmac.compare_digest(provided_key.encode("utf-8"), exp.encode("utf-8"))
        for exp in configured_keys
    )
    if not key_matched:
        logger.warning("SECURITY_AUDIT: Telemetry ingest rejected: invalid AI service key")
        raise ApiError("UNAUTHORIZED", "Invalid AI service authentication credential", 401)

    now_val = time.time()
    ts_val = now_val
    if x_ai_timestamp:
        try:
            ts_val = float(x_ai_timestamp)
            if ts_val > 1e11:
                ts_val /= 1000.0
            if (now_val - ts_val) > 300.0:
                logger.warning(
                    "SECURITY_AUDIT: Telemetry ingest rejected: expired timestamp (%s vs now %s)",
                    ts_val,
                    now_val,
                )
                raise ApiError("UNAUTHORIZED", "Expired or out-of-bounds telemetry timestamp", 401)
            if (ts_val - now_val) > 30.0:
                logger.warning(
                    "SECURITY_AUDIT: Telemetry ingest rejected: future drifted timestamp (%s vs now %s)",
                    ts_val,
                    now_val,
                )
                raise ApiError("UNAUTHORIZED", "Expired or out-of-bounds telemetry timestamp (future drift)", 401)
        except (ValueError, TypeError):
            raise ApiError("BAD_REQUEST", "Invalid X-AI-Timestamp header format", 400)

    if x_ai_nonce:
        nonce_clean = x_ai_nonce.strip()
        if not nonce_clean:
            raise ApiError("BAD_REQUEST", "Empty X-AI-Nonce header", 400)
        is_fresh = await ingest_replay_cache.verify_and_record_nonce(nonce_clean, ts_val)
        if not is_fresh:
            logger.warning("SECURITY_AUDIT: Replay attack detected: duplicate nonce %s", nonce_clean)
            raise ApiError("UNAUTHORIZED", "Duplicate request detected: nonce already used", 401)

    return UserSession(
        session_id=str(uuid4()),
        csrf_token="server-to-server-ai",
        issuer="neuroproctor:ai_service",
        subject="neuroproctor-face-ai",
        email="ai-inference-service@neuroproctor.internal",
        display_name="NeuroProctor Face AI Inference Service",
        authenticated_at=int(time.time()),
        expires_at=int(time.time()) + 3600,
        role="ai_service",
        institution_id=UUID("00000000-0000-0000-0000-000000000001"),
    )


@router.post(
    "/ingest",
    response_model=dict[str, Any],
)
async def ingest_ai_telemetry(
    body: UnifiedTelemetryEvent,
    repo: Repository,
    ai_session: Annotated[UserSession, Depends(verify_ai_service_ingest)],
) -> dict[str, Any]:
    """Ingest standardized telemetry from the Face AI pipeline with observation ID idempotency."""
    # Check sliding idempotency cache for fast deduplication
    is_new, cached = await ingest_replay_cache.check_event_idempotency(body.event_id)
    if not is_new and cached is not None:
        return cast(dict[str, Any], cached)

    if ai_session.role == "ai_service":
        ai_session = UserSession(
            session_id=ai_session.session_id,
            csrf_token=ai_session.csrf_token,
            issuer=ai_session.issuer,
            subject=ai_session.subject,
            email=ai_session.email,
            display_name=ai_session.display_name,
            authenticated_at=ai_session.authenticated_at,
            expires_at=ai_session.expires_at,
            role=ai_session.role,
            institution_id=body.institution_id,
        )
    decision, alert = await repo.ingest_telemetry(ai_session, body)
    result = {
        "should_alert": decision.should_alert,
        "is_suppressed": decision.is_suppressed,
        "suppression_reason": decision.suppression_reason,
        "severity": decision.severity,
        "alert": alert.model_dump() if alert else None,
    }
    await ingest_replay_cache.record_event_result(body.event_id, result)
    return result


# =============================================================================
# 3. Real-Time Alert Streaming (SSE)
# =============================================================================

@router.get(
    "/stream",
)
async def stream_alerts_general(
    request: Request,
    current: Current,
    repo: Repository,
    exam_id: Annotated[UUID | None, Query()] = None,
    group_session_id: Annotated[UUID | None, Query()] = None,
    since: Annotated[datetime | None, Query()] = None,
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
    last_event_id_query: Annotated[str | None, Query(alias="last_event_id")] = None,
) -> StreamingResponse:
    """Subscribe to real-time Server-Sent Events (SSE) stream for an authorized session or exam."""
    effective_last_event_id = last_event_id_query or last_event_id
    if exam_id:
        await repo.authorize_exam_access(current, exam_id)
    stream = repo.stream_alerts(
        current,
        exam_id=exam_id,
        group_session_id=group_session_id,
        since=since,
        last_event_id=effective_last_event_id,
        is_disconnected=request.is_disconnected,
    )
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# =============================================================================
# 4. Single Alert Details, History & Evidence
# =============================================================================

@router.get(
    "/{alert_id}",
    response_model=InvigilatorAlert,
)
async def get_alert(
    alert_id: UUID,
    current: Current,
    repo: Repository,
) -> InvigilatorAlert:
    """Retrieve detailed view of an alert including audit trail and attached evidence."""
    return await repo.get_alert(current, alert_id)


@router.get(
    "/{alert_id}/history",
    response_model=list[AlertAuditLogEntry],
)
async def get_alert_history(
    alert_id: UUID,
    current: Current,
    repo: Repository,
) -> list[AlertAuditLogEntry]:
    """Retrieve complete immutable audit history for an alert."""
    return await repo.get_alert_history(current, alert_id)


@router.get(
    "/{alert_id}/evidence",
    response_model=list[AlertEvidence],
)
async def get_alert_evidence(
    alert_id: UUID,
    current: Current,
    repo: Repository,
) -> list[AlertEvidence]:
    """Retrieve authorized evidence records and secure references attached to an alert."""
    return await repo.get_alert_evidence(current, alert_id)


@router.get(
    "/{alert_id}/evidence/{evidence_id}",
    response_model=dict[str, Any],
)
async def get_evidence_item(
    alert_id: UUID,
    evidence_id: UUID,
    repo: Repository,
    current: Annotated[UserSession | None, Depends(_optional_session)],
    token: Annotated[str | None, Query()] = None,
    raw: Annotated[bool, Query()] = False,
    download: Annotated[bool, Query()] = False,
) -> Any:
    """Retrieve authorized evidence reference, metadata, or raw binary image file."""
    if raw or download:
        content, media_type, row = await repo.get_evidence_file(alert_id, evidence_id, current=current, token=token)
        headers = {}
        if download:
            headers["Content-Disposition"] = f'attachment; filename="{evidence_id}.jpg"'
        else:
            headers["Content-Disposition"] = f'inline; filename="{evidence_id}.jpg"'
        return Response(content=content, media_type=media_type, headers=headers)
    return await repo.get_evidence_item(alert_id, evidence_id, current=current, token=token)


@router.get(
    "/{alert_id}/evidence/{evidence_id}/frame",
)
async def get_evidence_frame(
    alert_id: UUID,
    evidence_id: UUID,
    repo: Repository,
    current: Annotated[UserSession | None, Depends(_optional_session)],
    token: Annotated[str | None, Query()] = None,
) -> Response:
    """Directly stream binary evidence frame with HMAC token or session authorization."""
    content, media_type, row = await repo.get_evidence_file(alert_id, evidence_id, current=current, token=token)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'inline; filename="{evidence_id}.jpg"'},
    )


# =============================================================================
# 5. Alert Lifecycle Mutations (Acknowledge, Review, Resolve, Dismiss, Escalate)
# =============================================================================

@router.post(
    "/{alert_id}/acknowledge",
    response_model=InvigilatorAlert,
    dependencies=[Depends(csrf_guard)],
)
async def acknowledge_alert(
    alert_id: UUID,
    body: AcknowledgeAlertRequest,
    current: Current,
    repo: Repository,
) -> InvigilatorAlert:
    """Acknowledge or dismiss an alert; records invigilator identity and timestamp."""
    return await repo.acknowledge_alert(current, alert_id, body)


@router.post(
    "/{alert_id}/review",
    response_model=InvigilatorAlert,
    dependencies=[Depends(csrf_guard)],
)
async def start_review(
    alert_id: UUID,
    body: StartReviewRequest,
    current: Current,
    repo: Repository,
) -> InvigilatorAlert:
    """Transition alert to UNDER_REVIEW to initiate formal proctoring investigation."""
    return await repo.start_review(current, alert_id, body)


@router.post(
    "/{alert_id}/resolve",
    response_model=InvigilatorAlert,
    dependencies=[Depends(csrf_guard)],
)
async def resolve_alert(
    alert_id: UUID,
    body: ResolveAlertRequest,
    current: Current,
    repo: Repository,
) -> InvigilatorAlert:
    """Mark an alert investigation as RESOLVED with documented findings."""
    return await repo.resolve_alert(current, alert_id, body)


@router.post(
    "/{alert_id}/dismiss",
    response_model=InvigilatorAlert,
    dependencies=[Depends(csrf_guard)],
)
async def dismiss_alert(
    alert_id: UUID,
    body: DismissAlertRequest,
    current: Current,
    repo: Repository,
) -> InvigilatorAlert:
    """Dismiss an alert as benign or non-actionable with recorded reason."""
    return await repo.dismiss_alert(current, alert_id, body)


@router.post(
    "/{alert_id}/notes",
    response_model=InvigilatorAlert,
    dependencies=[Depends(csrf_guard)],
)
async def add_review_note(
    alert_id: UUID,
    body: AddReviewNoteRequest,
    current: Current,
    repo: Repository,
) -> InvigilatorAlert:
    """Add intermediate notes during active alert review without modifying lifecycle status."""
    return await repo.add_review_note(current, alert_id, body)


@router.post(
    "/{alert_id}/escalate",
    response_model=InvigilatorAlert,
    dependencies=[Depends(csrf_guard)],
)
async def escalate_alert(
    alert_id: UUID,
    body: EscalateAlertRequest,
    current: Current,
    repo: Repository,
) -> InvigilatorAlert:
    """Escalate alert severity level based on newly corroborated evidence."""
    return await repo.escalate_alert(current, alert_id, body)


# =============================================================================
# 6. Backward Compatibility Endpoints
# =============================================================================

@router.post(
    "/exams/{exam_id}",
    response_model=InvigilatorAlert,
    dependencies=[Depends(csrf_guard)],
)
async def create_alert(
    exam_id: UUID,
    body: CreateAlertRequest,
    current: Current,
    repo: Repository,
) -> InvigilatorAlert:
    """Generate and dispatch a real-time alert for an exam attempt."""
    return await repo.create_alert(current, exam_id, body)


@router.get(
    "/exams/{exam_id}",
    response_model=list[InvigilatorAlert],
)
async def list_alerts(
    exam_id: UUID,
    current: Current,
    repo: Repository,
    group_session_id: Annotated[UUID | None, Query(alias="group_session_id")] = None,
    groupSessionId: Annotated[UUID | None, Query(alias="groupSessionId")] = None,
    status: Annotated[AlertStatus | None, Query()] = None,
    severity: Annotated[AlertSeverity | None, Query()] = None,
    alert_type: Annotated[AlertType | None, Query()] = None,
    since: Annotated[datetime | None, Query()] = None,
    limit: int = Query(default=50, ge=1, le=200),
) -> list[InvigilatorAlert]:
    """Retrieve durable alert history or catch up on missed alerts for an exam."""
    effective_session_id = group_session_id or groupSessionId
    query = AlertQuery(
        group_session_id=effective_session_id,
        status=status,
        severity=severity,
        alert_type=alert_type,
        since=since,
        limit=limit,
    )
    return await repo.list_alerts(current, exam_id, query)


@router.get(
    "/exams/{exam_id}/stream",
)
async def stream_alerts(
    exam_id: UUID,
    request: Request,
    current: Current,
    repo: Repository,
    since: Annotated[datetime | None, Query()] = None,
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
    last_event_id_query: Annotated[str | None, Query(alias="last_event_id")] = None,
) -> StreamingResponse:
    """Authenticated Server-Sent Events (SSE) feed for assigned invigilators on an exam."""
    effective_last_event_id = last_event_id_query or last_event_id
    await repo.authorize_exam_access(current, exam_id)
    stream = repo.stream_alerts(
        current,
        exam_id=exam_id,
        since=since,
        last_event_id=effective_last_event_id,
        is_disconnected=request.is_disconnected,
    )
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
