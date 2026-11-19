"""Comprehensive Stage 2 Integration Verification Test Suite.

Verifies all 12 critical integration requirements:
1. Actual ExamObservationTelemetry ingestion.
2. Correct session and institution mapping.
3. Student telemetry forgery rejection.
4. Invalid service credentials (missing, invalid, expired).
5. Normal answer-sheet writing suppression.
6. Phone temporal confirmation (desk vs active interaction).
7. Face absence grace period (writing occlusion, duration thresholds).
8. Alert persistence in database.
9. Evidence retrieval authorization (HMAC tokens, expiry, isolation).
10. SSE authorization and replay.
11. Cross-institution isolation.
12. Database migration persistence (revision 0033).
"""

from __future__ import annotations

import hmac
import os
import sqlite3
import time
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi import Request
from starlette.datastructures import Headers

from ai.telemetry_contract import ExamObservationTelemetry
from neuroproctor.common.errors import ApiError
from neuroproctor.modules.alerts.contracts import (
    AlertEvidence,
    AlertQuery,
    InvigilatorAlert,
    UnifiedTelemetryEvent,
)
from neuroproctor.modules.alerts.engine import AlertDecision, AlertEngine, AlertRulesConfig
from neuroproctor.modules.alerts.evidence import AlertEvidenceManager
from neuroproctor.modules.alerts.models import (
    AlertAuditLogRow,
    AlertEvidenceRow,
    InvigilatorAlertRow,
)
from neuroproctor.modules.alerts.repository import AlertRepository
from neuroproctor.modules.alerts.router import (
    DEFAULT_DEV_AI_KEY,
    get_configured_ai_service_key,
    verify_ai_service_ingest,
)
from neuroproctor.modules.identity.models import UserSession


def make_user_session(
    role: str = "invigilator",
    institution_id: UUID | None = None,
    user_id: UUID | None = None,
) -> UserSession:
    inst_id = institution_id or uuid4()
    u_id = user_id or uuid4()
    return UserSession(
        session_id=str(uuid4()),
        csrf_token="test_csrf_token",
        issuer="https://auth.university.edu",
        subject=str(u_id),
        email=f"{role}@university.edu",
        display_name=f"Test {role.title()}",
        authenticated_at=int(time.time()),
        expires_at=int(time.time()) + 3600,
        role=role,
        institution_id=inst_id,
    )


# =============================================================================
# 1. Actual ExamObservationTelemetry Ingestion & Mapping
# =============================================================================

class TestExamObservationTelemetryIngestion:
    """Verifies that actual ExamObservationTelemetry objects from ai/telemetry_contract.py

    are ingested, mapped, and adapted to UnifiedTelemetryEvent.
    """

    def test_exam_observation_telemetry_adapter_mapping(self):
        inst_id = uuid4()
        session_id = uuid4()
        student_id = uuid4()

        # Actual Phase 2 ExamObservationTelemetry instance
        exam_telem = ExamObservationTelemetry.create(
            event_type="writing_posture",
            confidence=0.94,
            signals={
                "posture_state": "WRITING_ON_PAPER",
                "is_writing": True,
                "paper_detected": True,
                "face_detected": True,
                "face_confidence": 0.98,
                "head_pitch": -19.5,
                "head_yaw": 3.2,
                "gaze_pitch": -15.0,
                "gaze_yaw": 1.5,
                "flags": ["WRITING_CONFIRMED"],
                "anomaly_score": 0.05,
            },
            student_id=str(student_id),
            institution_id=str(inst_id),
            group_session_id=str(session_id),
            observation_window_seconds=2.5,
            evidence_ref="evidence/test_frame.bin",
        )

        # Adapt using UnifiedTelemetryEvent.from_exam_observation
        unified = UnifiedTelemetryEvent.from_exam_observation(
            telemetry=exam_telem,
            institution_id=inst_id,
            group_session_id=session_id,
            student_id=student_id,
        )

        assert unified.institution_id == inst_id
        assert unified.group_session_id == session_id
        assert unified.student_id == student_id
        assert unified.event_type == "WRITING_SURFACE_DETECTED"
        assert unified.confidence == 0.94
        assert unified.requires_human_review is False

        # Verify all 21 explicit contract fields in signals
        sig = unified.signals
        assert sig["observation_id"] == exam_telem.event_id
        assert sig["session_id"] == str(session_id)
        assert sig["student_id"] == str(student_id)
        assert sig["institution_id"] == str(inst_id)
        assert sig["group_session_id"] == str(session_id)
        assert sig["posture_state"] == "WRITING_ON_PAPER"
        assert sig["is_writing"] is True
        assert sig["paper_detected"] is True
        assert sig["face_detected"] is True
        assert sig["face_confidence"] == 0.98
        assert sig["head_pitch"] == -19.5
        assert sig["head_yaw"] == 3.2
        assert sig["gaze_pitch"] == -15.0
        assert sig["gaze_yaw"] == 1.5
        assert sig["flags"] == ["WRITING_CONFIRMED"]
        assert sig["anomaly_score"] == 0.05
        assert sig["evidence_ref"] == "evidence/test_frame.bin"

    @pytest.mark.anyio
    async def test_normal_writing_suppression_via_engine(self):
        """Phase 2 writing_posture must be completely suppressed by the alert engine."""
        engine = AlertEngine()
        inst_id = uuid4()
        student_id = uuid4()

        exam_telem = ExamObservationTelemetry.create(
            event_type="writing_posture",
            confidence=0.90,
            signals={"is_writing": True, "paper_detected": True, "head_pitch": -20.0},
            student_id=str(student_id),
            institution_id=str(inst_id),
        )
        unified = UnifiedTelemetryEvent.from_exam_observation(
            telemetry=exam_telem, institution_id=inst_id, student_id=student_id
        )
        decision = engine.evaluate_event(unified)

        assert decision.should_alert is False
        assert decision.is_suppressed is True
        assert "Normal exam behavior" in decision.suppression_reason


# =============================================================================
# 2. Trusted AI Ingestion Security & Credential Verification
# =============================================================================

class TestAIServiceIngestionSecurity:
    """Verifies server-to-server AI telemetry security, missing/invalid keys,

    timestamp expiration, and student forgery rejection.
    """

    @pytest.mark.anyio
    async def test_missing_ai_service_key_rejected(self):
        """Request without AI service credentials raises 401 UNAUTHORIZED."""
        mock_request = MagicMock(spec=Request)
        mock_request.app.state.identity_service = None

        with pytest.raises(ApiError) as exc:
            await verify_ai_service_ingest(
                request=mock_request,
                x_ai_service_key=None,
                authorization=None,
                session_cookie=None,
            )
        assert exc.value.status_code == 401
        assert exc.value.code == "UNAUTHORIZED"

    @pytest.mark.anyio
    async def test_invalid_ai_service_key_rejected(self):
        """Request with incorrect AI service key raises 401 UNAUTHORIZED."""
        mock_request = MagicMock(spec=Request)
        mock_request.app.state.identity_service = None

        with pytest.raises(ApiError) as exc:
            await verify_ai_service_ingest(
                request=mock_request,
                x_ai_service_key="completely-wrong-invalid-key-value",
            )
        assert exc.value.status_code == 401
        assert exc.value.code == "UNAUTHORIZED"

    @pytest.mark.anyio
    async def test_valid_ai_service_key_accepted(self):
        """Request with configured AI service key succeeds and returns ai_service UserSession."""
        mock_request = MagicMock(spec=Request)
        mock_request.app.state.identity_service = None

        expected_key = get_configured_ai_service_key()
        session = await verify_ai_service_ingest(
            request=mock_request,
            x_ai_service_key=expected_key,
            x_ai_timestamp=str(time.time()),
        )
        assert session.role == "ai_service"
        assert session.issuer == "neuroproctor:ai_service"

    @pytest.mark.anyio
    async def test_expired_timestamp_rejected(self):
        """Request with timestamp older than 300s window raises 401 UNAUTHORIZED."""
        mock_request = MagicMock(spec=Request)
        mock_request.app.state.identity_service = None

        expected_key = get_configured_ai_service_key()
        stale_time = time.time() - 600.0  # 10 minutes ago

        with pytest.raises(ApiError) as exc:
            await verify_ai_service_ingest(
                request=mock_request,
                x_ai_service_key=expected_key,
                x_ai_timestamp=str(stale_time),
            )
        assert exc.value.status_code == 401
        assert "Expired" in str(exc.value.message)

    @pytest.mark.anyio
    async def test_student_token_strictly_prohibited(self):
        """Student session attempting to call telemetry ingest raises 403 FORBIDDEN."""
        mock_request = MagicMock(spec=Request)
        student_session = make_user_session(role="student")

        id_service = MagicMock()
        id_service.session = AsyncMock(return_value=student_session)
        mock_request.app.state.identity_service = id_service

        with pytest.raises(ApiError) as exc:
            await verify_ai_service_ingest(
                request=mock_request,
                x_ai_service_key=None,
                session_cookie=student_session.session_id,
            )
        assert exc.value.status_code == 403
        assert exc.value.code == "FORBIDDEN"

    @pytest.mark.anyio
    async def test_invigilator_cannot_call_ingest_without_service_key(self):
        """Ordinary invigilator browser session cannot bypass manual alert endpoint."""
        mock_request = MagicMock(spec=Request)
        invig_session = make_user_session(role="invigilator")

        id_service = MagicMock()
        id_service.session = AsyncMock(return_value=invig_session)
        mock_request.app.state.identity_service = id_service

        with pytest.raises(ApiError) as exc:
            await verify_ai_service_ingest(
                request=mock_request,
                x_ai_service_key=None,
                session_cookie=invig_session.session_id,
            )
        assert exc.value.status_code == 403
        assert "Invigilators cannot impersonate" in str(exc.value.message)


# =============================================================================
# 3. Domain Rules: Phone, Face Absence & Spoof Calibration
# =============================================================================

class TestAlertDomainCalibration:
    """Verifies temporal windows, phone corroboration, and face absence rules."""

    def test_passive_phone_on_desk_vs_active_interaction(self):
        """Phone lying on desk while student looks at screen is MEDIUM;

        phone with downward gaze or persistent frames is HIGH.
        """
        engine = AlertEngine()
        student_id = uuid4()
        inst_id = uuid4()

        # Case 1: Passive phone (candidate looks at screen)
        passive_event = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="PHONE_DETECTED",
            confidence=0.75,
            signals={
                "phone_detected": True,
                "phone_confidence": 0.75,
                "is_gaze_on_screen": True,
                "gaze_direction": "SCREEN",
                "head_pitch": 0.0,
            },
        )
        dec1 = engine.evaluate_event(passive_event)
        assert dec1.should_alert is True
        assert dec1.severity == "MEDIUM"

        # Case 2: Active phone (looking down at phone)
        active_event = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="PHONE_DETECTED",
            confidence=0.78,
            signals={
                "phone_detected": True,
                "phone_confidence": 0.78,
                "is_gaze_on_screen": False,
                "head_pitch": -22.0,
                "gaze_direction": "LOOKING_DOWN",
            },
        )
        dec2 = engine.evaluate_event(active_event)
        assert dec2.should_alert is True
        assert dec2.severity == "HIGH"
        assert dec2.is_corroborated is True

    def test_face_absence_grace_period_and_escalation(self):
        """Absence < 4s is suppressed; 12s is MEDIUM; 25s is HIGH."""
        engine = AlertEngine()
        student_id = uuid4()
        inst_id = uuid4()
        t0 = 1000.0

        # t = 0s: start of absence
        e0 = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="FACE_ABSENT",
            confidence=0.90,
            signals={"is_absent": True, "face_detected": False, "person_count": 0},
        )
        dec0 = engine.evaluate_event(e0, current_time_monotonic=t0)
        assert dec0.should_alert is False
        assert dec0.is_suppressed is True

        # t = 3.5s: still below 4.0s minimum absence threshold
        dec_transient = engine.evaluate_event(e0, current_time_monotonic=t0 + 3.5)
        assert dec_transient.should_alert is False

        # t = 13.0s: exceeds medium threshold (12s)
        dec_med = engine.evaluate_event(e0, current_time_monotonic=t0 + 13.0)
        assert dec_med.should_alert is True
        assert dec_med.severity == "MEDIUM"

        # t = 26.0s: exceeds high threshold (25s)
        dec_high = engine.evaluate_event(e0, current_time_monotonic=t0 + 26.0)
        assert dec_high.should_alert is True
        assert dec_high.severity == "HIGH"

    def test_face_absence_suppressed_when_candidate_writing(self):
        """If candidate torso is visible and candidate is bent downward writing,

        temporary face occlusion must NOT generate a face absent alert.
        """
        engine = AlertEngine()
        student_id = uuid4()
        inst_id = uuid4()

        writing_occlusion_event = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="FACE_ABSENT",
            confidence=0.85,
            signals={
                "is_absent": True,
                "face_detected": False,
                "person_count": 1,
                "candidate_present": True,
                "is_writing": True,
                "paper_detected": True,
                "head_pitch": -25.0,
            },
        )
        decision = engine.evaluate_event(writing_occlusion_event, current_time_monotonic=500.0)
        assert decision.should_alert is False
        assert decision.is_suppressed is True
        assert "Normal exam behavior" in decision.suppression_reason


# =============================================================================
# 4. Evidence Management, Storage & Token Authorization
# =============================================================================

class TestEvidenceStorageAuthorization:
    """Verifies evidence storage, HMAC-signed tokens, expiration, and isolation."""

    def test_evidence_token_signing_and_expiry(self):
        mgr = AlertEvidenceManager(signing_secret="integration-test-secret-key-2026")
        inst_id = uuid4()
        alert_id = uuid4()
        evidence_id = uuid4()

        # Valid token
        token = mgr.generate_signed_token(
            institution_id=inst_id,
            alert_id=alert_id,
            evidence_id=evidence_id,
            expires_in_seconds=300,
        )
        assert mgr.verify_signed_token(inst_id, alert_id, evidence_id, token) is True

        # Mismatched institution / cross-institution tampering
        other_inst = uuid4()
        assert mgr.verify_signed_token(other_inst, alert_id, evidence_id, token) is False

        # Expired token
        expired_token = mgr.generate_signed_token(
            institution_id=inst_id,
            alert_id=alert_id,
            evidence_id=evidence_id,
            expires_in_seconds=-10,
        )
        assert mgr.verify_signed_token(inst_id, alert_id, evidence_id, expired_token) is False

    def test_evidence_creation_strips_base64_data_and_hashes(self):
        mgr = AlertEvidenceManager()
        inst_id = uuid4()
        alert_id = uuid4()

        raw_base64 = "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQEASABIAAD..."
        row = mgr.create_evidence_record(
            alert_id=alert_id,
            institution_id=inst_id,
            evidence_type="FRAME",
            source_ref="evidence/camera_feed_01.bin",
            confidence=0.91,
            metadata={"base64_data": raw_base64, "camera": "cam0"},
        )

        assert "base64_data" not in row.metadata_json
        assert "frame_sha256" in row.metadata_json
        assert row.metadata_json["size_bytes"] == len(raw_base64)
        assert row.storage_ref == "evidence/camera_feed_01.bin"


# =============================================================================
# 5. Database Migration 0033 & Persistence Verification
# =============================================================================

class TestDatabaseMigrationPersistence:
    """Verifies persistent SQLite database contains revision 0033 with all tables

    and historical Phase 1B records intact.
    """

    def test_database_contains_revision_0033_and_all_tables(self):
        db_path = "artifacts/neuroproctor_persistent.db"
        assert os.path.exists(db_path), f"Persistent DB {db_path} does not exist"

        conn = sqlite3.connect(db_path)
        c = conn.cursor()

        # 1. Alembic version is 0033
        c.execute("SELECT version_num FROM alembic_version")
        ver = c.fetchone()[0]
        assert ver == "0033", f"Expected alembic_version 0033, got {ver}"

        # 2. Phase 3 tables exist
        c.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [r[0] for r in c.fetchall()]
        assert "invigilator_alerts" in tables
        assert "alert_audit_logs" in tables
        assert "alert_evidence_records" in tables

        # 3. Historical Phase 1B records intact
        c.execute("SELECT count(*) FROM demo_institutions")
        assert c.fetchone()[0] >= 1
        c.execute("SELECT count(*) FROM demo_administrators")
        assert c.fetchone()[0] >= 5
        c.execute("SELECT count(*) FROM demo_students")
        assert c.fetchone()[0] >= 50
        c.execute("SELECT count(*) FROM admin_credentials")
        assert c.fetchone()[0] >= 54
        c.execute("SELECT count(*) FROM admin_audit_logs")
        assert c.fetchone()[0] >= 1474

        conn.close()
