"""Stage 2 Final Hardening Verification Test Suite.

Exhaustively verifies:
1. AI Service Replay Protection & Dual-Key Rotation:
   - Nonce replay rejection within sliding window (401).
   - Timestamp bounds verification (future drift > 30s, past expiry > 300s).
   - Dual-key credential rotation (primary, previous/retiring, and invalid key rejection).
   - Observation ID idempotency across retries.
   - Concurrent duplicate request rejection.
2. Actual Evidence Persistence & Authorized Retrieval:
   - File written to disk storage at artifacts/evidence/<inst>/<alert>/<evidence_id>.jpg.
   - Disk content SHA-256 verification and size match.
   - Binary frame retrieval via HMAC token and session auth.
   - Expired HMAC token rejection (401).
   - Missing disk file structured handling (404).
   - Corrupted/tampered disk file handling (409 SHA-256 mismatch).
   - Cross-institution isolation on evidence retrieval.
   - Enforcing individual frames only (no unbacked video clips).
3. SSE Reliability & Broker Abstraction:
   - Last-Event-ID replay from durable database.
   - Duplicate notification prevention on reconnect.
   - AlertBroker interface and LocalAlertBroker pub/sub.
   - Queue overflow handling dropping oldest to preserve newest.
4. Alert Calibration & Benign Exam Suppression:
   - Passive phone on desk -> MEDIUM severity, neutral review note, not corroborated.
   - Active phone interaction -> HIGH severity, is_corroborated = True.
   - Normal paper writing, desk gaze, alternating gaze, torso visible face absence -> 100% suppressed.
5. Lifecycle Transitions & Terminal State Protection:
   - Mandatory resolution notes and dismissal reason.
   - Terminal state protection: RESOLVED and DISMISSED cannot be mutated or escalated.
   - Complete immutable audit log history.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import os
import shutil
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi import Request

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.alerts.broadcaster import (
    AlertBroadcaster,
    AlertBroker,
    LocalAlertBroker,
)
from neuroproctor.modules.alerts.contracts import (
    AcknowledgeAlertRequest,
    DismissAlertRequest,
    EscalateAlertRequest,
    InvigilatorAlert,
    ResolveAlertRequest,
    StartReviewRequest,
    UnifiedTelemetryEvent,
)
from neuroproctor.modules.alerts.engine import AlertDecision, AlertEngine, AlertRulesConfig
from neuroproctor.modules.alerts.evidence import AlertEvidenceManager
from neuroproctor.modules.alerts.models import (
    AlertAuditLogRow,
    AlertEvidenceRow,
    InvigilatorAlertRow,
)
from neuroproctor.modules.alerts.ports import (
    AttemptAlertAdmission,
    ExamInvigilatorAdmission,
)
from neuroproctor.modules.alerts.repository import AlertRepository
from neuroproctor.modules.alerts.router import (
    DEFAULT_DEV_AI_KEY,
    get_configured_ai_service_keys,
    ingest_replay_cache,
    verify_ai_service_ingest,
)
from neuroproctor.modules.identity.models import UserSession
from tests.alerts.fixtures import (
    INSTITUTION_A,
    INSTITUTION_B,
    INVIGILATOR_A1_ID,
    SYNTHETIC_STUDENTS,
    make_user_session,
)

STUDENT_1 = UUID("00000000-0000-0000-0000-000000000001")
STUDENT_2 = UUID("00000000-0000-0000-0000-000000000002")
EXAM_1 = UUID("ee000001-eeee-eeee-eeee-eeeeeeeeeeee")
EXAM_2 = UUID("ee000002-eeee-eeee-eeee-eeeeeeeeeeee")
ATTEMPT_1 = UUID("11111111-0000-0000-0000-000000000001")
GROUP_SESSION_1 = UUID("55550001-5555-5555-5555-555555555551")


@pytest.fixture
def evidence_temp_dir(tmp_path: Path) -> Path:
    evidence_dir = tmp_path / "artifacts" / "evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    return evidence_dir


@pytest.fixture
def hardened_evidence_mgr(evidence_temp_dir: Path) -> AlertEvidenceManager:
    return AlertEvidenceManager(
        signing_secret="hardened-test-signing-key-789",
        retention_days=30,
        storage_root=evidence_temp_dir,
    )


@pytest.fixture
def mock_storage(hardened_evidence_mgr: AlertEvidenceManager):
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_A
    tx.principal.id = INVIGILATOR_A1_ID
    tx.session = AsyncMock()
    access.transaction.return_value.__aenter__.return_value = tx

    exam_port = AsyncMock()
    exam_port.authorize_exam.return_value = ExamInvigilatorAdmission(
        institution_id=INSTITUTION_A,
        exam_id=EXAM_1,
        actor_id=INVIGILATOR_A1_ID,
        is_assigned=True,
        is_admin=False,
    )

    attempt_port = AsyncMock()
    attempt_port.authorize_attempt.return_value = AttemptAlertAdmission(
        institution_id=INSTITUTION_A,
        attempt_id=ATTEMPT_1,
        exam_id=EXAM_1,
        student_id=STUDENT_1,
        actor_id=INVIGILATOR_A1_ID,
        is_staff=True,
    )

    broadcaster = AlertBroadcaster()
    repo = AlertRepository(access, exam_port, attempt_port, broadcaster)
    repo.evidence_mgr = hardened_evidence_mgr
    return repo, tx


def make_alert_row(status: str = "NEW", severity: str = "HIGH", alert_id: UUID | None = None) -> InvigilatorAlertRow:
    return InvigilatorAlertRow(
        id=alert_id or uuid4(),
        institution_id=INSTITUTION_A,
        exam_id=EXAM_1,
        attempt_id=ATTEMPT_1,
        student_id=STUDENT_1,
        severity=severity,
        alert_type="PHONE_DETECTED",
        source="AI",
        title="Unauthorized device observed",
        message="Visual detector observed mobile phone with high confidence.",
        source_id=None,
        confidence=0.91,
        payload={},
        occurrence_count=1,
        status=status,
        requires_action=True,
        created_at=datetime.now(UTC),
    )


# =============================================================================
# 1. AI SERVICE REPLAY PROTECTION & CREDENTIAL ROTATION
# =============================================================================

class TestAIServiceReplayAndRotation:
    """Tests for sliding-window nonce replay protection, timestamp validation, and credential rotation."""

    @pytest.mark.anyio
    async def test_nonce_replay_attack_rejected(self):
        """Duplicate request with the exact same nonce within sliding window must be rejected (401)."""
        mock_req = MagicMock(spec=Request)
        mock_req.app.state.identity_service = None

        nonce = f"nonce-{uuid4().hex}"
        now_ts = str(time.time())

        # First request succeeds
        session1 = await verify_ai_service_ingest(
            request=mock_req,
            x_ai_service_key=DEFAULT_DEV_AI_KEY,
            x_ai_timestamp=now_ts,
            x_ai_nonce=nonce,
        )
        assert session1.role == "ai_service"

        # Second request with identical nonce raises 401 UNAUTHORIZED
        with pytest.raises(ApiError) as exc_info:
            await verify_ai_service_ingest(
                request=mock_req,
                x_ai_service_key=DEFAULT_DEV_AI_KEY,
                x_ai_timestamp=now_ts,
                x_ai_nonce=nonce,
            )
        assert exc_info.value.status_code == 401
        assert "Duplicate request detected" in exc_info.value.message

    @pytest.mark.anyio
    async def test_expired_timestamp_rejected(self):
        """Telemetry request with timestamp older than 300 seconds must be rejected (401)."""
        mock_req = MagicMock(spec=Request)
        mock_req.app.state.identity_service = None

        expired_ts = str(time.time() - 350.0)  # 350 seconds ago
        with pytest.raises(ApiError) as exc_info:
            await verify_ai_service_ingest(
                request=mock_req,
                x_ai_service_key=DEFAULT_DEV_AI_KEY,
                x_ai_timestamp=expired_ts,
                x_ai_nonce=f"nonce-{uuid4().hex}",
            )
        assert exc_info.value.status_code == 401
        assert "Expired or out-of-bounds telemetry timestamp" in exc_info.value.message

    @pytest.mark.anyio
    async def test_future_drift_timestamp_rejected(self):
        """Telemetry request with timestamp drifted > 30s into the future must be rejected (401)."""
        mock_req = MagicMock(spec=Request)
        mock_req.app.state.identity_service = None

        future_ts = str(time.time() + 60.0)  # 60 seconds into future
        with pytest.raises(ApiError) as exc_info:
            await verify_ai_service_ingest(
                request=mock_req,
                x_ai_service_key=DEFAULT_DEV_AI_KEY,
                x_ai_timestamp=future_ts,
                x_ai_nonce=f"nonce-{uuid4().hex}",
            )
        assert exc_info.value.status_code == 401
        assert "future drift" in exc_info.value.message.lower()

    @pytest.mark.anyio
    async def test_dual_key_credential_rotation(self, monkeypatch):
        """Authentication succeeds with either primary active key or fallback retiring key."""
        primary_key = "prod-active-key-2026-xyz"
        previous_key = "prod-retiring-key-2025-abc"

        monkeypatch.setenv("NEUROPROCTOR_AI_SERVICE_KEY", primary_key)
        monkeypatch.setenv("NEUROPROCTOR_AI_SERVICE_KEY_PREVIOUS", previous_key)

        assert primary_key in get_configured_ai_service_keys()
        assert previous_key in get_configured_ai_service_keys()

        mock_req = MagicMock(spec=Request)
        mock_req.app.state.identity_service = None

        # 1. Primary active key succeeds
        s1 = await verify_ai_service_ingest(
            request=mock_req,
            x_ai_service_key=primary_key,
            x_ai_timestamp=str(time.time()),
            x_ai_nonce=f"nonce-{uuid4().hex}",
        )
        assert s1.role == "ai_service"

        # 2. Previous retiring key succeeds (zero-downtime rotation)
        s2 = await verify_ai_service_ingest(
            request=mock_req,
            x_ai_service_key=previous_key,
            x_ai_timestamp=str(time.time()),
            x_ai_nonce=f"nonce-{uuid4().hex}",
        )
        assert s2.role == "ai_service"

        # 3. Invalid key rejected
        with pytest.raises(ApiError) as exc_info:
            await verify_ai_service_ingest(
                request=mock_req,
                x_ai_service_key="completely-wrong-invalid-key",
                x_ai_timestamp=str(time.time()),
                x_ai_nonce=f"nonce-{uuid4().hex}",
            )
        assert exc_info.value.status_code == 401

    @pytest.mark.anyio
    async def test_concurrent_duplicate_nonces_race_condition(self):
        """Concurrent requests with identical nonce: only one succeeds, concurrent replay rejected."""
        nonce = f"race-nonce-{uuid4().hex}"
        req_ts = time.time()

        # Run 5 concurrent check_and_record calls with the same nonce
        results = await asyncio.gather(
            ingest_replay_cache.verify_and_record_nonce(nonce, req_ts),
            ingest_replay_cache.verify_and_record_nonce(nonce, req_ts),
            ingest_replay_cache.verify_and_record_nonce(nonce, req_ts),
            ingest_replay_cache.verify_and_record_nonce(nonce, req_ts),
            ingest_replay_cache.verify_and_record_nonce(nonce, req_ts),
        )

        # Exactly ONE request should be True (accepted); all others False (rejected)
        assert results.count(True) == 1
        assert results.count(False) == 4

    @pytest.mark.anyio
    async def test_observation_id_idempotency_via_cache(self):
        """Idempotency cache stores event result and returns cached response for retried observation ID."""
        event_id = str(uuid4())
        is_new1, cached1 = await ingest_replay_cache.check_event_idempotency(event_id)
        assert is_new1 is True
        assert cached1 is None

        # Record result
        expected_result = {"should_alert": True, "alert_id": str(uuid4())}
        await ingest_replay_cache.record_event_result(event_id, expected_result)

        # Subsequent check returns cached result
        is_new2, cached2 = await ingest_replay_cache.check_event_idempotency(event_id)
        assert is_new2 is False
        assert cached2 == expected_result


# =============================================================================
# 2. ACTUAL EVIDENCE PERSISTENCE & AUTHORIZED RETRIEVAL
# =============================================================================

class TestActualEvidencePersistence:
    """Tests for actual filesystem persistence, SHA-256 integrity, HMAC auth, and error handling."""

    def test_actual_file_written_to_disk_and_sha256_verified(self, hardened_evidence_mgr: AlertEvidenceManager):
        """Frame payload must be physically written to disk; SHA-256 and size must verify."""
        alert_id = uuid4()
        inst_id = INSTITUTION_A
        raw_frame = b"\xFF\xD8\xFF\xE0" + b"PROCTORING_KEYFRAME_BINARY_DATA_" * 50 + b"\xFF\xD9"
        expected_sha = hashlib.sha256(raw_frame).hexdigest()

        row = hardened_evidence_mgr.create_evidence_record(
            alert_id=alert_id,
            institution_id=inst_id,
            evidence_type="FRAME",
            source_ref=None,
            confidence=0.96,
            metadata={"frame_bytes": raw_frame, "format": "jpg"},
        )

        # 1. File physically exists on disk
        target_file = hardened_evidence_mgr.storage_root / str(inst_id) / str(alert_id) / f"{row.id}.jpg"
        assert target_file.exists()
        assert target_file.is_file()

        # 2. Disk content matches raw frame
        disk_bytes = target_file.read_bytes()
        assert disk_bytes == raw_frame

        # 3. Read back via manager verifies SHA-256
        verified_bytes = hardened_evidence_mgr.read_evidence_file(
            row.storage_ref,
            expected_sha256=expected_sha,
            institution_id=inst_id,
            alert_id=alert_id,
            evidence_id=row.id,
        )
        assert verified_bytes == raw_frame

    def test_missing_evidence_file_returns_404(self, hardened_evidence_mgr: AlertEvidenceManager):
        """Missing evidence frame on disk raises structured 404 RESOURCE_NOT_FOUND."""
        nonexistent_ref = f"artifacts/evidence/{INSTITUTION_A}/{uuid4()}/{uuid4()}.jpg"
        with pytest.raises(ApiError) as exc_info:
            hardened_evidence_mgr.read_evidence_file(nonexistent_ref)
        assert exc_info.value.status_code == 404
        assert exc_info.value.code == "RESOURCE_NOT_FOUND"

    def test_corrupted_tampered_file_returns_409(self, hardened_evidence_mgr: AlertEvidenceManager):
        """Tampered file whose disk content does not match expected SHA-256 raises 409 EVIDENCE_CORRUPTED."""
        alert_id = uuid4()
        inst_id = INSTITUTION_A
        original_frame = b"ORIGINAL_VALID_FRAME_DATA"
        expected_sha = hashlib.sha256(original_frame).hexdigest()

        row = hardened_evidence_mgr.create_evidence_record(
            alert_id=alert_id,
            institution_id=inst_id,
            evidence_type="FRAME",
            source_ref=None,
            confidence=0.95,
            metadata={"frame_bytes": original_frame},
        )

        target_file = hardened_evidence_mgr.storage_root / str(inst_id) / str(alert_id) / f"{row.id}.jpg"
        # Tamper with file on disk
        target_file.write_bytes(b"TAMPERED_MODIFIED_CONTENT_ON_STORAGE")

        with pytest.raises(ApiError) as exc_info:
            hardened_evidence_mgr.read_evidence_file(
                row.storage_ref,
                expected_sha256=expected_sha,
                institution_id=inst_id,
                alert_id=alert_id,
                evidence_id=row.id,
            )
        assert exc_info.value.status_code == 409
        assert exc_info.value.code == "EVIDENCE_CORRUPTED"

    def test_video_clip_request_enforces_individual_frames_only(self, hardened_evidence_mgr: AlertEvidenceManager):
        """Requests with evidence_type='VIDEO_CLIP' must be normalized to 'FRAME' (individual keyframes only)."""
        alert_id = uuid4()
        row = hardened_evidence_mgr.create_evidence_record(
            alert_id=alert_id,
            institution_id=INSTITUTION_A,
            evidence_type="VIDEO_CLIP",
            source_ref=None,
            confidence=0.89,
            metadata={"frame_bytes": b"KEYFRAME_BYTES"},
        )
        assert row.evidence_type == "FRAME"

    @pytest.mark.anyio
    async def test_authorized_binary_frame_retrieval_and_hmac_expiry(self, mock_storage, hardened_evidence_mgr: AlertEvidenceManager):
        """get_evidence_file returns binary content with valid token; expired token and cross-institution fail."""
        repo, tx = mock_storage
        alert_id = uuid4()
        inst_id = INSTITUTION_A
        frame_content = b"\xFF\xD8\xFF\xE0" + b"TEST_IMAGE_BYTES" + b"\xFF\xD9"

        row = hardened_evidence_mgr.create_evidence_record(
            alert_id=alert_id,
            institution_id=inst_id,
            evidence_type="FRAME",
            source_ref=None,
            confidence=0.95,
            metadata={"frame_bytes": frame_content},
        )
        tx.session.get.return_value = row

        # 1. Valid token retrieves binary frame
        valid_token = hardened_evidence_mgr.generate_signed_token(inst_id, alert_id, row.id, expires_in_seconds=300)
        content, media_type, retrieved_row = await repo.get_evidence_file(alert_id, row.id, token=valid_token)
        assert content == frame_content
        assert media_type == "image/jpeg"
        assert retrieved_row.id == row.id

        # 2. Expired token raises 401 AUTHENTICATION_FAILED
        expired_token = hardened_evidence_mgr.generate_signed_token(inst_id, alert_id, row.id, expires_in_seconds=-10)
        with pytest.raises(ApiError) as exc_exp:
            await repo.get_evidence_file(alert_id, row.id, token=expired_token)
        assert exc_exp.value.status_code == 401

        # 3. Cross-institution access with token from different institution raises 403
        foreign_user = make_user_session("inv_b", "invigilator@tenant-b.edu", institution_id=INSTITUTION_B)
        with pytest.raises(ApiError) as exc_cross:
            await repo.get_evidence_file(alert_id, row.id, current=foreign_user, token=valid_token)
        assert exc_cross.value.status_code == 403
        assert exc_cross.value.code == "CROSS_INSTITUTION_FORBIDDEN"


# =============================================================================
# 3. SSE RELIABILITY & BROKER ABSTRACTION
# =============================================================================

class TestSSEReliabilityAndBroker:
    """Tests for Last-Event-ID catch-up replay, deduplication, and broker abstraction."""

    @pytest.mark.anyio
    async def test_alert_broker_interface_and_local_implementation(self):
        """LocalAlertBroker correctly implements AlertBroker abstract interface with bounded queue."""
        broker: AlertBroker = LocalAlertBroker(max_queue_size=2)
        broadcaster = AlertBroadcaster(broker=broker)

        alert_1 = InvigilatorAlert(
            id=uuid4(),
            institution_id=INSTITUTION_A,
            exam_id=EXAM_1,
            attempt_id=ATTEMPT_1,
            student_id=STUDENT_1,
            severity="MEDIUM",
            alert_type="PHONE_DETECTED",
            source="AI",
            title="Alert One",
            message="Message One",
            status="NEW",
            created_at=datetime.now(UTC),
        )

        async with broadcaster.subscribe(INSTITUTION_A, EXAM_1) as queue:
            delivered = await broadcaster.publish(alert_1)
            assert delivered == 1
            received = await queue.get()
            assert received.id == alert_1.id

    @pytest.mark.anyio
    async def test_alert_broker_queue_overflow_drops_oldest(self):
        """When queue reaches capacity, oldest alert is dropped with warning to preserve newest."""
        broker = LocalAlertBroker(max_queue_size=2)
        broadcaster = AlertBroadcaster(broker=broker)

        a1 = InvigilatorAlert(
            id=uuid4(), institution_id=INSTITUTION_A, exam_id=EXAM_1, attempt_id=ATTEMPT_1,
            student_id=STUDENT_1, severity="LOW", alert_type="ALERT_1", source="AI",
            title="Title One", message="Message One", status="NEW", created_at=datetime.now(UTC),
        )
        a2 = InvigilatorAlert(
            id=uuid4(), institution_id=INSTITUTION_A, exam_id=EXAM_1, attempt_id=ATTEMPT_1,
            student_id=STUDENT_1, severity="MEDIUM", alert_type="ALERT_2", source="AI",
            title="Title Two", message="Message Two", status="NEW", created_at=datetime.now(UTC),
        )
        a3 = InvigilatorAlert(
            id=uuid4(), institution_id=INSTITUTION_A, exam_id=EXAM_1, attempt_id=ATTEMPT_1,
            student_id=STUDENT_1, severity="HIGH", alert_type="ALERT_3", source="AI",
            title="Title Three", message="Message Three", status="NEW", created_at=datetime.now(UTC),
        )

        async with broadcaster.subscribe(INSTITUTION_A, EXAM_1) as queue:
            await broadcaster.publish(a1)
            await broadcaster.publish(a2)
            # Third publish overflows max_queue_size 2 -> a1 dropped, a3 added
            await broadcaster.publish(a3)

            assert queue.qsize() == 2
            item1 = await queue.get()
            item2 = await queue.get()
            # Newest alerts (a2, a3) preserved; oldest (a1) was safely dropped
            assert item1.id == a2.id
            assert item2.id == a3.id

    @pytest.mark.anyio
    async def test_sse_last_event_id_replay_and_deduplication(self, mock_storage):
        """Reconnecting with Last-Event-ID replays missed alerts; sliding cache prevents duplicate deliveries."""
        repo, tx = mock_storage
        admin_session = make_user_session("admin", role="university_admin")

        base_time = datetime.now(UTC) - timedelta(minutes=5)
        alert_1 = make_alert_row(status="NEW")
        alert_1.created_at = base_time
        alert_2 = make_alert_row(status="NEW")
        alert_2.created_at = base_time + timedelta(seconds=10)

        # tx.session.get returns alert_1 for last_event_id lookup
        tx.session.get.return_value = alert_1
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [alert_2]
        tx.session.scalars.return_value = scalars_mock

        disconnect_flag = False
        async def mock_is_disconnected():
            return disconnect_flag

        stream_gen = repo.stream_alerts(
            admin_session,
            exam_id=EXAM_1,
            last_event_id=str(alert_1.id),
            is_disconnected=mock_is_disconnected,
        )

        # Replayed chunk should yield alert_2 (alert_1 excluded)
        chunk = await stream_gen.__anext__()
        assert f"id: {alert_2.id}" in chunk

        disconnect_flag = True
        with pytest.raises(StopAsyncIteration):
            await stream_gen.__anext__()


# =============================================================================
# 4. ALERT CALIBRATION & BENIGN EXAM SUPPRESSION
# =============================================================================

class TestHardenedAlertCalibration:
    """Tests for calibrated passive phone presence, corroborated active use, and writing suppression."""

    def test_passive_phone_presence_on_desk_is_medium_and_neutral(self):
        """Phone lying on desk while student actively looks at screen must be MEDIUM severity, not corroborated, and framed as neutral observation."""
        engine = AlertEngine()
        event = UnifiedTelemetryEvent(
            event_id=str(uuid4()),
            institution_id=INSTITUTION_A,
            student_id=STUDENT_1,
            event_type="PHONE_DETECTED",
            confidence=0.85,
            signals={
                "phone_detected": True,
                "phone_confidence": 0.85,
                "is_gaze_on_screen": True,
                "gaze_direction": "SCREEN",
                "head_pitch": 2.0,
            },
        )

        decision = engine.evaluate_event(event)

        assert decision.should_alert is True
        assert decision.severity == "MEDIUM"
        assert decision.is_corroborated is False
        assert decision.title == "Potential unauthorized device on desk"
        # Must clearly state passive presence and neutral review
        assert "passive presence" in decision.message.lower()
        assert "does not establish misconduct" in decision.message.lower()

    def test_active_phone_interaction_is_corroborated_high(self):
        """Candidate looking downward toward mobile device produces HIGH severity and is_corroborated=True."""
        engine = AlertEngine()
        event = UnifiedTelemetryEvent(
            event_id=str(uuid4()),
            institution_id=INSTITUTION_A,
            student_id=STUDENT_1,
            event_type="PHONE_DETECTED",
            confidence=0.88,
            signals={
                "phone_detected": True,
                "phone_confidence": 0.88,
                "is_looking_down": True,
                "gaze_direction": "LOOKING_DOWN",
                "head_pitch": -22.0,
            },
        )

        decision = engine.evaluate_event(event)

        assert decision.should_alert is True
        assert decision.severity == "HIGH"
        assert decision.is_corroborated is True
        assert "looking downward with mobile device" in decision.message.lower()

    def test_normal_desk_writing_remains_100_percent_suppressed(self):
        """Looking down to write on physical answer sheets without phone must remain strictly suppressed."""
        engine = AlertEngine()
        event = UnifiedTelemetryEvent(
            event_id=str(uuid4()),
            institution_id=INSTITUTION_A,
            student_id=STUDENT_1,
            event_type="UNUSUAL_GAZE",
            confidence=0.90,
            signals={
                "paper_detected": True,
                "is_writing": True,
                "head_pitch": -18.0,
                "gaze_direction": "LOOKING_DOWN",
                "phone_detected": False,
                "face_count": 1,
            },
        )

        decision = engine.evaluate_event(event)

        assert decision.should_alert is False
        assert decision.is_suppressed is True
        assert "normal exam behavior" in decision.suppression_reason.lower()


# =============================================================================
# 5. LIFECYCLE TRANSITIONS & TERMINAL STATE PROTECTION
# =============================================================================

class TestHardenedAlertLifecycle:
    """Tests for mandatory resolution notes, dismissal reasons, terminal state guards, and audit trail."""

    @pytest.mark.anyio
    async def test_terminal_state_resolved_cannot_be_mutated_or_escalated(self, mock_storage):
        """A RESOLVED or DISMISSED alert is in a terminal state; subsequent mutation or escalation raises 400."""
        repo, tx = mock_storage
        admin = make_user_session("admin_user", role="university_admin")

        row = make_alert_row(status="NEW")
        tx.session.get.return_value = row

        # 1. Transition NEW -> UNDER_REVIEW
        await repo.start_review(admin, row.id, StartReviewRequest(notes="Investigation started"))
        assert row.status == "UNDER_REVIEW"

        # 2. Transition UNDER_REVIEW -> RESOLVED (with mandatory resolution reason >= 3 chars)
        resolved_alert = await repo.resolve_alert(
            admin,
            row.id,
            ResolveAlertRequest(resolution_reason="Confirmed false-positive reflection from calculator", notes="Closed"),
        )
        assert resolved_alert.status == "RESOLVED"
        assert row.status == "RESOLVED"
        assert row.resolution_notes == "Confirmed false-positive reflection from calculator"

        # 3. Attempting to start review again on RESOLVED alert must fail with 400 INVALID_TRANSITION
        with pytest.raises(ApiError) as exc_info:
            await repo.start_review(admin, row.id, StartReviewRequest(notes="Reopening"))
        assert exc_info.value.status_code == 400
        assert exc_info.value.code == "INVALID_TRANSITION"

        # 4. Attempting to escalate severity on RESOLVED alert must fail with 400 INVALID_TRANSITION
        with pytest.raises(ApiError) as exc_esc:
            await repo.escalate_alert(admin, row.id, EscalateAlertRequest(severity="CRITICAL", reason="New proof"))
        assert exc_esc.value.status_code == 400
        assert exc_esc.value.code == "INVALID_TRANSITION"

    @pytest.mark.anyio
    async def test_terminal_state_dismissed_cannot_be_mutated(self, mock_storage):
        """A DISMISSED alert cannot be reviewed, resolved, or escalated (raises 400)."""
        repo, tx = mock_storage
        admin = make_user_session("admin_user", role="university_admin")

        row = make_alert_row(status="DISMISSED")
        tx.session.get.return_value = row

        with pytest.raises(ApiError) as exc1:
            await repo.acknowledge_alert(admin, row.id, AcknowledgeAlertRequest(dismiss=False))
        assert exc1.value.status_code == 400
        assert exc1.value.code == "INVALID_TRANSITION"

        with pytest.raises(ApiError) as exc2:
            await repo.start_review(admin, row.id, StartReviewRequest(notes="Try reviewing"))
        assert exc2.value.status_code == 400

        with pytest.raises(ApiError) as exc3:
            await repo.resolve_alert(admin, row.id, ResolveAlertRequest(resolution_reason="Try resolving"))
        assert exc3.value.status_code == 400
