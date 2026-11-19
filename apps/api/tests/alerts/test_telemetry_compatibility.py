"""Comprehensive engineering audit tests for NeuroProctor Phase 3 Active AI Alerts.

Verifies:
1. Face AI telemetry compatibility with Phase 2 ProctoringUnifiedTelemetry.
2. Normal writing protection (looking down, paper, alternating gaze, writing occlusion, unknown gaze).
3. Phone and multiple-person alert calibration (passive desk phone vs active interaction).
4. Face absence timing (4s, 12s, 25s thresholds, low FPS timestamp_ms handling).
5. Evidence storage, HMAC tokens, expiry, and retrieval endpoint.
6. API security: student ingestion tampering rejection, cross-institution rejection, SSE session RBAC.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.alerts.contracts import (
    AlertEvidence,
    AlertQuery,
    InvigilatorAlert,
    UnifiedTelemetryEvent,
)
from neuroproctor.modules.alerts.engine import (
    AlertDecision,
    AlertEngine,
    AlertRulesConfig,
)
from neuroproctor.modules.alerts.evidence import AlertEvidenceManager
from neuroproctor.modules.alerts.models import (
    AlertEvidenceRow,
    InvigilatorAlertRow,
)
from neuroproctor.modules.alerts.ports import (
    ExamInvigilatorAdmission,
    SessionAlertAdmission,
)
from neuroproctor.modules.alerts.repository import AlertRepository
from neuroproctor.modules.identity.models import UserSession


# =============================================================================
# Test Fixtures & Helpers
# =============================================================================

@pytest.fixture
def engine() -> AlertEngine:
    return AlertEngine()


@pytest.fixture
def evidence_mgr() -> AlertEvidenceManager:
    return AlertEvidenceManager(signing_secret="test-secret-audit-key")


def make_session(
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
# 1. Face AI Telemetry Compatibility (Audit Item 1)
# =============================================================================

class TestFaceAITelemetryCompatibility:
    """Verifies seamless ingestion and normalization of Phase 2 telemetry payloads."""

    def test_phase2_proctoring_unified_telemetry_dict_mapping(self, engine: AlertEngine):
        """Test representative Phase 2 ProctoringUnifiedTelemetry dictionary conversion."""
        student_id = uuid4()
        inst_id = uuid4()
        timestamp_ms = 1700000000000.0

        # Representative Phase 2 telemetry dict (from ProctoringUnifiedTelemetry.to_dict())
        phase2_dict = {
            "frame_idx": 42,
            "timestamp_ms": timestamp_ms,
            "face_detected": True,
            "face_count": 1,
            "is_absent": False,
            "multiple_faces": False,
            "primary_bbox": (100.0, 100.0, 200.0, 200.0),
            "student_id": str(student_id),
            "verification_status": "MATCH",
            "similarity_score": 0.88,
            "is_verified": True,
            "head_yaw": 1.5,
            "head_pitch": -2.0,
            "head_roll": 0.5,
            "head_direction": "FORWARD",
            "gaze_yaw": 0.0,
            "gaze_pitch": 0.0,
            "gaze_direction": "SCREEN",
            "is_gaze_on_screen": True,
            "liveness_score": 0.98,
            "spoof_probability": 0.02,
            "is_bona_fide": True,
            "person_count": 1,
            "candidate_present": True,
            "additional_person_visible": False,
            "phone_detected": False,
            "phone_count": 0,
            "phone_boxes": [],
            "events": [],
            "suspicion_score": 2.5,
            "latencies_ms": {"face": 12.0},
            "total_latency_ms": 25.0,
        }

        event = UnifiedTelemetryEvent.from_phase2_dict(
            data=phase2_dict,
            institution_id=inst_id,
        )

        assert event.student_id == student_id
        assert event.institution_id == inst_id
        assert event.event_type == "NORMAL"
        assert event.signals["face_detected"] is True
        assert event.signals["timestamp_ms"] == timestamp_ms

        decision = engine.evaluate_event(event)
        assert decision.should_alert is False

    def test_phase2_event_names_normalization(self, engine: AlertEngine):
        """Verify Phase 2 event codes are normalized properly: STUDENT_ABSENT, MOBILE_PHONE_DETECTED_1, MULTIPLE_FACES_DETECTED_2, SPOOF_ATTACK_DETECTED."""
        student_id = uuid4()
        inst_id = uuid4()

        # Phase 2 event: MOBILE_PHONE_DETECTED_1
        phone_event = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="MOBILE_PHONE_DETECTED_1",
            confidence=0.85,
            signals={"phone_detected": True, "phone_count": 1, "phone_confidence": 0.85},
        )
        dec_phone = engine.evaluate_event(phone_event, current_time_monotonic=100.0)
        # Second frame to corroborate persistence
        dec_phone2 = engine.evaluate_event(phone_event, current_time_monotonic=101.0)
        assert dec_phone2.should_alert is True
        assert dec_phone2.alert_type == "PHONE_DETECTED"
        assert dec_phone2.severity in ("MEDIUM", "HIGH")

        # Phase 2 event: MULTIPLE_FACES_DETECTED_2
        engine.reset_student_state(student_id)
        multi_event = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="MULTIPLE_FACES_DETECTED_2",
            confidence=0.82,
            signals={"face_count": 2, "person_count": 2, "multiple_faces": True},
        )
        dec_multi = engine.evaluate_event(multi_event, current_time_monotonic=100.0)
        assert dec_multi.should_alert is True
        assert dec_multi.alert_type == "MULTIPLE_FACES"

        # Phase 2 event: SPOOF_ATTACK_DETECTED
        engine.reset_student_state(student_id)
        spoof_event = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="SPOOF_ATTACK_DETECTED",
            confidence=0.92,
            signals={"spoof_probability": 0.92, "liveness_score": 0.08},
        )
        dec_spoof = engine.evaluate_event(spoof_event, current_time_monotonic=100.0)
        assert dec_spoof.should_alert is True
        assert dec_spoof.alert_type == "SPOOF_ATTEMPT"

    def test_case_insensitivity_support(self, engine: AlertEngine):
        """Verify lowercase and mixed-case event types evaluate identically."""
        student_id = uuid4()
        inst_id = uuid4()

        event_lower = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="phone_detected",
            confidence=0.88,
            signals={"phone_detected": True, "phone_confidence": 0.88},
        )
        engine.evaluate_event(event_lower, current_time_monotonic=10.0)
        dec = engine.evaluate_event(event_lower, current_time_monotonic=11.0)
        assert dec.should_alert is True
        assert dec.alert_type == "PHONE_DETECTED"

    def test_malformed_event_validation(self):
        """Verify malformed telemetry without required fields raises safe validation error."""
        with pytest.raises(ValidationError):
            # Missing required student_id and institution_id
            UnifiedTelemetryEvent.model_validate({"event_type": "PHONE_DETECTED"})


# =============================================================================
# 2. Normal Writing Protection (Audit Item 2)
# =============================================================================

class TestNormalWritingProtection:
    """Verifies strict protection of normal examination behavior against false alarms."""

    def test_looking_down_alone_suppressed(self, engine: AlertEngine):
        """Looking downward alone (pitch < -12 or gaze LOOKING_DOWN) must not alert."""
        student_id = uuid4()
        inst_id = uuid4()

        event = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="UNUSUAL_GAZE",
            confidence=0.80,
            signals={"gaze_direction": "LOOKING_DOWN", "head_pitch": -16.0, "is_gaze_on_screen": False},
        )
        dec = engine.evaluate_event(event, current_time_monotonic=50.0)
        assert dec.should_alert is False
        assert dec.is_suppressed is True
        assert "Normal exam behavior" in dec.suppression_reason

    def test_writing_on_answer_sheets_suppressed(self, engine: AlertEngine):
        """Desk writing detection must never trigger misconduct alert."""
        student_id = uuid4()
        inst_id = uuid4()

        event = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="WRITING_SURFACE_DETECTED",
            confidence=0.90,
            signals={"paper_detected": True, "is_writing": True, "writing_surface_detected": True},
        )
        dec = engine.evaluate_event(event, current_time_monotonic=55.0)
        assert dec.should_alert is False
        assert dec.is_suppressed is True

    def test_phase2_gaze_away_looking_down_suppressed(self, engine: AlertEngine):
        """Phase 2 event GAZE_AWAY_LOOKING_DOWN must be classified as benign writing gaze."""
        student_id = uuid4()
        inst_id = uuid4()

        event = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="GAZE_AWAY_LOOKING_DOWN",
            confidence=0.75,
            signals={"gaze_direction": "LOOKING_DOWN", "face_detected": True},
        )
        dec = engine.evaluate_event(event, current_time_monotonic=60.0)
        assert dec.should_alert is False
        assert dec.is_suppressed is True

    def test_unknown_gaze_and_eye_blink_suppressed(self, engine: AlertEngine):
        """Unknown gaze, glances, or eye blinks must not alert."""
        student_id = uuid4()
        inst_id = uuid4()

        blink_event = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="EYE_BLINK",
            confidence=0.50,
            signals={"gaze_direction": "UNKNOWN", "face_detected": True},
        )
        dec = engine.evaluate_event(blink_event, current_time_monotonic=70.0)
        assert dec.should_alert is False
        assert dec.is_suppressed is True
        assert "Uncertain/transient" in dec.suppression_reason

    def test_alternating_screen_to_desk_gaze_suppressed(self, engine: AlertEngine):
        """Alternating gaze between screen and desk paper must be recognized as natural."""
        student_id = uuid4()
        inst_id = uuid4()

        # Step 1: Student looks at desk to write
        down_event = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="UNUSUAL_GAZE",
            signals={"gaze_direction": "LOOKING_DOWN", "head_pitch": -15.0},
        )
        engine.evaluate_event(down_event, current_time_monotonic=80.0)

        # Step 2: Student looks back at screen 4 seconds later
        screen_event = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="GAZE_DEVIATION",
            signals={"is_gaze_on_screen": True, "gaze_direction": "SCREEN"},
        )
        dec = engine.evaluate_event(screen_event, current_time_monotonic=84.0)
        assert dec.should_alert is False
        assert dec.is_suppressed is True
        assert "Natural alternating gaze" in dec.suppression_reason


# =============================================================================
# 3. Phone and Multiple-Person Calibration (Audit Item 3)
# =============================================================================

class TestPhoneAndMultiPersonCalibration:
    """Verifies calibration of phone observations (passive vs active) and multiple-person alerts."""

    def test_phone_lying_on_desk_while_looking_at_screen_is_medium(self, engine: AlertEngine):
        """Phone resting on desk while candidate looks at screen is MEDIUM severity (observation requiring review, not cheating)."""
        student_id = uuid4()
        inst_id = uuid4()

        event = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="PHONE_DETECTED",
            confidence=0.72,
            signals={
                "phone_detected": True,
                "phone_confidence": 0.72,
                "is_gaze_on_screen": True,
                "gaze_direction": "SCREEN",
                "head_pitch": 0.0,
            },
        )
        dec = engine.evaluate_event(event, current_time_monotonic=100.0)
        assert dec.should_alert is True
        assert dec.severity == "MEDIUM"
        assert dec.title == "Potential unauthorized device on desk"
        assert "passive presence" in dec.message

    def test_phone_corroborated_with_downward_gaze_is_high(self, engine: AlertEngine):
        """Phone detected with candidate actively looking downward towards device is corroborated HIGH."""
        student_id = uuid4()
        inst_id = uuid4()

        event = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="PHONE_DETECTED",
            confidence=0.85,
            signals={
                "phone_detected": True,
                "phone_confidence": 0.85,
                "gaze_direction": "LOOKING_DOWN",
                "head_pitch": -18.0,
                "is_gaze_on_screen": False,
            },
        )
        dec = engine.evaluate_event(event, current_time_monotonic=110.0)
        assert dec.should_alert is True
        assert dec.severity == "HIGH"
        assert dec.is_corroborated is True
        assert dec.title == "Corroborated device interaction observed"

    def test_low_confidence_single_frame_multiple_faces_filtered(self, engine: AlertEngine):
        """Transient low-confidence multiple face detection (< 0.60 single frame) is filtered out."""
        student_id = uuid4()
        inst_id = uuid4()

        event = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="MULTIPLE_FACES",
            confidence=0.45,
            signals={"multiple_faces": True, "face_count": 2, "person_count": 1},
        )
        dec = engine.evaluate_event(event, current_time_monotonic=120.0)
        assert dec.should_alert is False
        assert dec.is_suppressed is True
        assert "Filtered low-confidence" in dec.suppression_reason

    def test_corroborated_multiple_persons_high_or_critical(self, engine: AlertEngine):
        """Multiple individuals confirmed across 2+ frames or high confidence produce corroborated alerts."""
        student_id = uuid4()
        inst_id = uuid4()

        event = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="MULTIPLE_FACES",
            confidence=0.88,
            signals={"multiple_faces": True, "face_count": 2, "person_count": 2},
        )
        engine.evaluate_event(event, current_time_monotonic=130.0)
        dec2 = engine.evaluate_event(event, current_time_monotonic=131.0)
        assert dec2.should_alert is True
        assert dec2.severity in ("HIGH", "CRITICAL")
        assert dec2.is_corroborated is True


# =============================================================================
# 4. Face Absence Timing & Low FPS Support (Audit Item 4)
# =============================================================================

class TestFaceAbsenceTiming:
    """Verifies 4s, 12s, and 25s thresholds, low FPS timestamp handling, and writing occlusion protection."""

    def test_brief_absence_under_4s_suppressed(self, engine: AlertEngine):
        """Face absence under 4 seconds must be suppressed as transient candidate movement."""
        student_id = uuid4()
        inst_id = uuid4()

        event = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="FACE_ABSENT",
            confidence=0.90,
            signals={"face_detected": False, "is_absent": True, "person_count": 0},
        )
        dec1 = engine.evaluate_event(event, current_time_monotonic=200.0)
        assert dec1.should_alert is False
        assert dec1.is_suppressed is True

        dec2 = engine.evaluate_event(event, current_time_monotonic=203.5)
        assert dec2.should_alert is False
        assert dec2.is_suppressed is True
        assert "Transient candidate absence" in dec2.suppression_reason

    def test_medium_and_high_absence_thresholds(self, engine: AlertEngine):
        """Absence reaches LOW at 4s, MEDIUM at 12s, and HIGH at 25s."""
        student_id = uuid4()
        inst_id = uuid4()

        event = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="FACE_ABSENT",
            confidence=0.95,
            signals={"face_detected": False, "is_absent": True, "person_count": 0},
        )
        # Start at 300.0
        engine.evaluate_event(event, current_time_monotonic=300.0)

        # 4.5s elapsed -> LOW
        dec_low = engine.evaluate_event(event, current_time_monotonic=304.5)
        assert dec_low.should_alert is True
        assert dec_low.severity == "LOW"

        # 14.0s elapsed -> MEDIUM
        dec_med = engine.evaluate_event(event, current_time_monotonic=314.0)
        assert dec_med.should_alert is True
        assert dec_med.severity == "MEDIUM"

        # 26.0s elapsed -> HIGH
        dec_high = engine.evaluate_event(event, current_time_monotonic=326.0)
        assert dec_high.should_alert is True
        assert dec_high.severity == "HIGH"

    def test_low_fps_timestamp_ms_handling(self, engine: AlertEngine):
        """When camera operates at low FPS (e.g. 2 FPS), timestamp_ms from telemetry is used correctly."""
        student_id = uuid4()
        inst_id = uuid4()

        # Telemetry frame 1 at 1000.0s (1,000,000 ms)
        event1 = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="STUDENT_ABSENT",
            confidence=0.90,
            signals={"timestamp_ms": 1_000_000.0, "face_detected": False, "person_count": 0},
        )
        dec1 = engine.evaluate_event(event1)
        assert dec1.should_alert is False

        # Telemetry frame 2 at 1005.0s (1,005,000 ms) -> 5 seconds elapsed at low FPS
        event2 = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="STUDENT_ABSENT",
            confidence=0.90,
            signals={"timestamp_ms": 1_005_000.0, "face_detected": False, "person_count": 0},
        )
        dec2 = engine.evaluate_event(event2)
        assert dec2.should_alert is True
        assert dec2.severity == "LOW"

    def test_face_absence_suppressed_when_torso_visible_writing(self, engine: AlertEngine):
        """If candidate torso is visible at desk (person_count > 0) while bent over writing, face absence is suppressed."""
        student_id = uuid4()
        inst_id = uuid4()

        event = UnifiedTelemetryEvent(
            institution_id=inst_id,
            student_id=student_id,
            event_type="FACE_ABSENT",
            confidence=0.90,
            signals={
                "face_detected": False,
                "person_count": 1,
                "candidate_present": True,
                "is_writing": True,
                "paper_detected": True,
            },
        )
        dec = engine.evaluate_event(event, current_time_monotonic=400.0)
        assert dec.should_alert is False
        assert dec.is_suppressed is True
        assert ("face temporarily occluded while writing" in dec.suppression_reason or "Normal exam behavior" in dec.suppression_reason)


# =============================================================================
# 5. Evidence Storage, Retrieval & Expiry (Audit Item 5)
# =============================================================================

class TestEvidenceStorageAndRetrieval:
    """Verifies evidence storage, HMAC signing, token verification, and retention expiry."""

    def test_evidence_strips_raw_base64_and_stores_hash(self, evidence_mgr: AlertEvidenceManager):
        """Raw base64 data must be stripped from SQL metadata; integrity SHA-256 hash stored."""
        alert_id = uuid4()
        inst_id = uuid4()

        raw_base64 = "data:image/jpeg;base64," + "A" * 5000
        row = evidence_mgr.create_evidence_record(
            alert_id=alert_id,
            institution_id=inst_id,
            evidence_type="FRAME",
            source_ref=None,
            confidence=0.92,
            metadata={"base64_data": raw_base64, "camera": "front"},
        )

        assert "base64_data" not in row.metadata_json
        assert "frame_sha256" in row.metadata_json
        assert len(row.metadata_json["frame_sha256"]) == 64
        assert row.metadata_json["size_bytes"] == len(raw_base64)
        assert "?token=" in row.media_url

    def test_hmac_token_expiry_and_signature_verification(self, evidence_mgr: AlertEvidenceManager):
        """Valid HMAC token verifies successfully; expired or tampered token fails."""
        alert_id = uuid4()
        inst_id = uuid4()
        evidence_id = uuid4()

        # Valid token
        token = evidence_mgr.generate_signed_token(inst_id, alert_id, evidence_id, expires_in_seconds=300)
        assert evidence_mgr.verify_signed_token(inst_id, alert_id, evidence_id, token) is True

        # Tampered alert_id
        other_alert = uuid4()
        assert evidence_mgr.verify_signed_token(inst_id, other_alert, evidence_id, token) is False

        # Expired token (expires_in_seconds = -10)
        expired_token = evidence_mgr.generate_signed_token(inst_id, alert_id, evidence_id, expires_in_seconds=-10)
        assert evidence_mgr.verify_signed_token(inst_id, alert_id, evidence_id, expired_token) is False

    def test_retention_policy_expiration(self, evidence_mgr: AlertEvidenceManager):
        """Evidence past retention policy expires correctly."""
        alert_id = uuid4()
        inst_id = uuid4()

        row = evidence_mgr.create_evidence_record(
            alert_id=alert_id,
            institution_id=inst_id,
            evidence_type="FRAME",
            source_ref=None,
        )
        assert evidence_mgr.is_retention_expired(row) is False

        # Simulate expired retention
        row.metadata_json["retention_expires_at"] = time.time() - 1000
        assert evidence_mgr.is_retention_expired(row) is True


# =============================================================================
# 6. API Security & Role-Based Access Control (Audit Item 6)
# =============================================================================

class TestAPISecurityAndRBAC:
    """Verifies student tampering rejection, cross-institution isolation, and SSE session authorization."""

    @pytest.mark.anyio
    async def test_student_cannot_forge_ai_telemetry(self):
        """Ordinary student calling ingest_telemetry is rejected with 403 FORBIDDEN."""
        student_session = make_session(role="student")
        repo = AlertRepository(access=None)

        event = UnifiedTelemetryEvent(
            institution_id=student_session.institution_id,
            student_id=UUID(student_session.subject),
            event_type="PHONE_DETECTED",
        )

        with pytest.raises(ApiError) as exc_info:
            await repo.ingest_telemetry(student_session, event)
        assert exc_info.value.code == "FORBIDDEN"
        assert exc_info.value.status_code == 403

    @pytest.mark.anyio
    async def test_cross_institution_telemetry_rejected(self):
        """Telemetry submitted with mismatched institution_id is rejected with 403 CROSS_INSTITUTION_FORBIDDEN."""
        admin_session = make_session(role="university_admin")
        repo = AlertRepository(access=MagicMock())

        # Mock transaction returning principal institution
        tx_mock = AsyncMock()
        tx_mock.principal.institution_id = admin_session.institution_id
        repo.access.transaction.return_value.__aenter__.return_value = tx_mock

        # Event with different institution
        other_inst = uuid4()
        event = UnifiedTelemetryEvent(
            institution_id=other_inst,
            student_id=uuid4(),
            event_type="PHONE_DETECTED",
        )

        with pytest.raises(ApiError) as exc_info:
            await repo.ingest_telemetry(admin_session, event)
        assert exc_info.value.code == "CROSS_INSTITUTION_FORBIDDEN"
        assert exc_info.value.status_code == 403

    @pytest.mark.anyio
    async def test_invigilator_unassigned_sse_subscription_rejected(self):
        """Invigilator subscribing without an assigned exam or session is rejected with 403."""
        invig_session = make_session(role="invigilator")
        repo = AlertRepository(access=MagicMock())

        tx_mock = AsyncMock()
        tx_mock.principal.institution_id = invig_session.institution_id
        repo.access.transaction.return_value.__aenter__.return_value = tx_mock

        # Non-admin attempting to subscribe to entire institution
        stream = repo.stream_alerts(invig_session, exam_id=None, group_session_id=None)
        with pytest.raises(ApiError) as exc_info:
            async for _ in stream:
                pass
        assert exc_info.value.code == "AUTHORIZATION_DENIED"
        assert exc_info.value.status_code == 403

    @pytest.mark.anyio
    async def test_evidence_retrieval_with_valid_hmac_token(self):
        """Evidence item retrieved using valid signed HMAC token."""
        invig_session = make_session(role="invigilator")
        alert_id = uuid4()
        evidence_id = uuid4()

        repo = AlertRepository(access=MagicMock())
        evidence_mgr = repo.evidence_mgr

        row = evidence_mgr.create_evidence_record(
            alert_id=alert_id,
            institution_id=invig_session.institution_id,
            evidence_type="FRAME",
            source_ref="evidence/test.bin",
        )
        row.id = evidence_id
        valid_token = evidence_mgr.generate_signed_token(invig_session.institution_id, alert_id, evidence_id, expires_in_seconds=300)

        tx_mock = AsyncMock()
        tx_mock.session.get.return_value = row
        repo.access.transaction.return_value.__aenter__.return_value = tx_mock

        res = await repo.get_evidence_item(alert_id, evidence_id, current=invig_session, token=valid_token)
        assert res["status"] == "AUTHORIZED"
        assert res["evidence"]["id"] == evidence_id
        assert res["storage_ref"] == "evidence/test.bin"

    @pytest.mark.anyio
    async def test_evidence_retrieval_with_invalid_or_expired_token(self):
        """Evidence retrieval with expired HMAC token is rejected with 401."""
        invig_session = make_session(role="invigilator")
        alert_id = uuid4()
        evidence_id = uuid4()

        repo = AlertRepository(access=MagicMock())
        evidence_mgr = repo.evidence_mgr

        row = evidence_mgr.create_evidence_record(
            alert_id=alert_id,
            institution_id=invig_session.institution_id,
            evidence_type="FRAME",
            source_ref="evidence/test.bin",
        )
        row.id = evidence_id
        expired_token = evidence_mgr.generate_signed_token(invig_session.institution_id, alert_id, evidence_id, expires_in_seconds=-50)

        tx_mock = AsyncMock()
        tx_mock.session.get.return_value = row
        repo.access.transaction.return_value.__aenter__.return_value = tx_mock

        with pytest.raises(ApiError) as exc_info:
            await repo.get_evidence_item(alert_id, evidence_id, current=invig_session, token=expired_token)
        assert exc_info.value.code == "AUTHENTICATION_FAILED"
        assert exc_info.value.status_code == 401
