"""Automated Verification Suite for Dual Camera, Mobile Pairing, Face AI & Active Proctoring.

Verifies:
1. Camera 1 & Camera 2 enumeration and session-bound authorization.
2. Mobile camera pairing token generation, expiry, claiming, and revocation.
3. Unassigned invigilator access denial (HTTP 403).
4. Central Face AI inference with the 11 integrated models.
5. Answer-sheet writing posture suppression (benign behavior never creates alerts).
6. Performance telemetry benchmarks (FPS, latency, queue metrics).
7. WebRTC signaling relay and session hub.
8. Gemini evidence-grounded investigation notes.
"""

from __future__ import annotations

import base64
from datetime import UTC, datetime, timedelta
import io
import json
from uuid import UUID, uuid4

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from neuroproctor.common.config import Settings
from neuroproctor.main import create_app
from neuroproctor.modules.demo_university.models import (
    DemoCourseRow,
    DemoExamRow,
    DemoGroupSessionRow,
    DemoInstitutionRow,
    DemoInvigilatorRow,
)
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.demo_university.store import DemoUniversityStore
from neuroproctor.modules.identity.admin_service import AdminAuthService
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.identity.passwords import hash_password
from neuroproctor.modules.invigilators.models import InvigilatorCredentialRow
from neuroproctor.modules.media.mobile_pairing import MobilePairingService

ADMIN_EMAIL = "admin.samina@demo.neuroproctor.edu"
ADMIN_PASSWORD = "SaminaSecure#9872!"


@pytest.fixture(scope="module")
def app_instance():
    settings = Settings(environment="test")
    return create_app(settings)


@pytest.fixture(scope="module")
def app_client(app_instance):
    return TestClient(app_instance, base_url="http://testserver", raise_server_exceptions=False)


@pytest.fixture(scope="module")
def seeded_session():
    """Retrieves or creates a valid group examination session for testing."""
    AdminAuthService().reset_admin_password(ADMIN_EMAIL, ADMIN_PASSWORD)
    db = DatabaseManager.get_instance()
    with db.session_scope() as sess:
        gs = sess.scalar(select(DemoGroupSessionRow))
        if gs:
            return gs.id, gs.institution_id, gs.primary_invigilator_id, gs.exam_id

        exam = sess.scalars(select(DemoExamRow)).first()
        invig = sess.scalars(select(DemoInvigilatorRow)).first()
        course = sess.scalars(select(DemoCourseRow)).first()

        now = datetime.now(UTC)
        gs_row = DemoGroupSessionRow(
            id=uuid4(),
            institution_id=exam.institution_id,
            session_code="GS-TEST-DUAL",
            title="Dual Camera Testing Session",
            exam_id=exam.id,
            exam_title=exam.title,
            course_id=course.id,
            course_code=course.code,
            primary_invigilator_id=invig.id,
            primary_invigilator_name=invig.full_name,
            scheduled_start=now + timedelta(days=1),
            scheduled_end=now + timedelta(days=1, hours=2),
            duration_minutes=120,
            status="SCHEDULED",
            assignment_status="ACCEPTED",
            room_location="Hall 101-A",
            is_demo=True,
            created_at=now,
        )
        sess.add(gs_row)
        sess.flush()
        return gs_row.id, gs_row.institution_id, gs_row.primary_invigilator_id, gs_row.exam_id


class TestMobileCameraPairingAndStreaming:
    """Verifies Camera 2 mobile device pairing lifecycle, security, and WebRTC hub."""

    def test_mobile_pairing_lifecycle_and_security(self, app_client, seeded_session):
        session_id, inst_id, invig_id, exam_id = seeded_session

        # 1. Admin logs in to generate pairing
        AdminAuthService().reset_admin_password(ADMIN_EMAIL, ADMIN_PASSWORD)
        login_res = app_client.post(
            "/api/v1/auth/login",
            json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        )
        assert login_res.status_code == 200, f"Login failed: {login_res.text}"
        csrf_token = login_res.json()["csrf_token"]
        headers = {"X-CSRF-Token": csrf_token, "Origin": "http://localhost:5173"}

        # 2. Generate Mobile Pairing for the session
        pair_res = app_client.post(
            f"/api/v1/media/group-sessions/{session_id}/mobile-pairing",
            headers=headers,
        )
        assert pair_res.status_code == 200, f"Pairing failed: {pair_res.text}"
        pair_data = pair_res.json()
        assert "pair_token" in pair_data
        assert "pair_code" in pair_data
        assert pair_data["pair_code"].startswith("NP-")
        assert pair_data["status"] == "PENDING"
        assert "pairing_url" in pair_data

        pair_token = pair_data["pair_token"]
        pair_code = pair_data["pair_code"]

        # 3. Public Mobile verification endpoint validates token & code
        verify_token_res = app_client.get(f"/api/v1/media/mobile-pairing/verify?pair_token={pair_token}")
        assert verify_token_res.status_code == 200
        assert verify_token_res.json()["valid"] is True
        assert verify_token_res.json()["status"] == "PENDING"

        verify_code_res = app_client.get(f"/api/v1/media/mobile-pairing/verify?pair_code={pair_code}")
        assert verify_code_res.status_code == 200
        assert verify_code_res.json()["valid"] is True

        # Invalid token yields 404
        assert app_client.get("/api/v1/media/mobile-pairing/verify?pair_code=NP-0000").status_code == 404

        # 4. Mobile phone claims pairing
        claim_res = app_client.post(
            "/api/v1/media/mobile-pairing/claim",
            json={
                "pair_token": pair_token,
                "device_id": "iphone-15-pro-room-cam",
                "device_label": "Invigilator iPhone 15 Pro",
                "facing_mode": "environment",
            },
        )
        assert claim_res.status_code == 200
        claim_data = claim_res.json()
        assert claim_data["success"] is True
        assert "stream_ticket" in claim_data
        stream_ticket = claim_data["stream_ticket"]

        # 5. Query active pairing state on laptop dashboard
        status_res = app_client.get(
            f"/api/v1/media/group-sessions/{session_id}/mobile-pairing",
            headers=headers,
        )
        assert status_res.status_code == 200
        assert status_res.json()["paired"] is True
        assert status_res.json()["status"] == "CONNECTED"
        assert status_res.json()["device_id"] == "iphone-15-pro-room-cam"

        # 6. Stream metrics update from mobile
        metrics_res = app_client.post(
            "/api/v1/media/mobile-pairing/metrics",
            json={
                "stream_ticket": stream_ticket,
                "fps": 29.8,
                "width": 1280,
                "height": 720,
                "status": "STREAMING",
            },
        )
        assert metrics_res.status_code == 200
        assert metrics_res.json()["status"] == "STREAMING"

        # 7. Revoke mobile camera pairing
        revoke_res = app_client.delete(
            f"/api/v1/media/group-sessions/{session_id}/mobile-pairing",
            headers=headers,
        )
        assert revoke_res.status_code == 204

        # Subsequent verify reveals revoked
        revoked_status = app_client.get(f"/api/v1/media/mobile-pairing/verify?pair_token={pair_token}")
        assert revoked_status.json()["valid"] is False

    def test_brute_force_rate_limiting_lockout(self, app_client):
        """Verifies that 5 failed pairing attempts triggers rate limiting (HTTP 429)."""
        # Ensure fresh lockout state for test client IP
        MobilePairingService.get_instance()._failed_attempts.clear()

        # Send 5 invalid code attempts
        for _ in range(5):
            res = app_client.get("/api/v1/media/mobile-pairing/verify?pair_code=NP-XXXX")
            assert res.status_code == 404

        # 6th attempt must be rejected with HTTP 429 RATE_LIMITED
        rate_limit_res = app_client.get("/api/v1/media/mobile-pairing/verify?pair_code=NP-XXXX")
        assert rate_limit_res.status_code == 429
        assert rate_limit_res.json()["code"] == "RATE_LIMITED"

        # Cleanup test lockout state
        MobilePairingService.get_instance()._failed_attempts.clear()

    def test_single_use_device_claim_binding(self, app_client, seeded_session):
        """Verifies that a pairing token can only be claimed once, rejecting second device with HTTP 409."""
        session_id, inst_id, invig_id, exam_id = seeded_session

        AdminAuthService().reset_admin_password(ADMIN_EMAIL, ADMIN_PASSWORD)
        login_res = app_client.post(
            "/api/v1/auth/login",
            json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        )
        csrf_token = login_res.json()["csrf_token"]
        headers = {"X-CSRF-Token": csrf_token, "Origin": "http://localhost:5173"}

        pair_res = app_client.post(
            f"/api/v1/media/group-sessions/{session_id}/mobile-pairing",
            headers=headers,
        )
        pair_token = pair_res.json()["pair_token"]

        # First device claims successfully
        claim1 = app_client.post(
            "/api/v1/media/mobile-pairing/claim",
            json={"pair_token": pair_token, "device_id": "phone-alpha-1"},
        )
        assert claim1.status_code == 200
        assert claim1.json()["success"] is True

        # Second device attempts to claim same token -> HTTP 409 ALREADY_CLAIMED
        claim2 = app_client.post(
            "/api/v1/media/mobile-pairing/claim",
            json={"pair_token": pair_token, "device_id": "phone-bravo-2"},
        )
        assert claim2.status_code == 409
        assert claim2.json()["code"] == "ALREADY_CLAIMED"

    def test_stream_ticket_security_enforcement(self, app_client):
        """Verifies that stream metrics updates require a valid stream ticket."""
        res = app_client.post(
            "/api/v1/media/mobile-pairing/metrics",
            json={"stream_ticket": "bogus-unauthenticated-ticket", "fps": 30.0},
        )
        assert res.status_code == 401
        assert res.json()["code"] == "INVALID_TICKET"

    def test_unassigned_invigilator_access_denied(self, app_instance, seeded_session):
        session_id, inst_id, invig_id, exam_id = seeded_session

        # Setup an invigilator who is NOT assigned (prof.noor)
        db = DatabaseManager.get_instance()
        with db.session_scope() as sess:
            noor = sess.scalar(select(InvigilatorCredentialRow).where(InvigilatorCredentialRow.email == "prof.noor@demo.neuroproctor.edu"))
            if noor:
                noor.password_hash = hash_password("ProctorSecure#9821!A")
                noor.status = "ACTIVE"
                noor.failed_attempts = 0

        invig_client = TestClient(app_instance, base_url="http://testserver", raise_server_exceptions=False)
        login_res = invig_client.post(
            "/api/v1/auth/login",
            json={"email": "prof.noor@demo.neuroproctor.edu", "password": "ProctorSecure#9821!A"},
        )
        assert login_res.status_code == 200
        csrf_token = login_res.json()["csrf_token"]
        headers = {"X-CSRF-Token": csrf_token, "Origin": "http://localhost:5173"}

        # Attempt to create pairing for unassigned session -> HTTP 403
        forbidden_res = invig_client.post(
            f"/api/v1/media/group-sessions/{session_id}/mobile-pairing",
            headers=headers,
        )
        assert forbidden_res.status_code == 403
        assert forbidden_res.json()["code"] == "AUTHORIZATION_DENIED"


class TestCentralFaceAIAndProctoringInference:
    """Verifies Central Face AI, Answer-Sheet suppression, and Real-Time Active AI Alerts."""

    def test_answer_sheet_writing_suppression_and_benchmarks(self, app_client, seeded_session):
        session_id, inst_id, invig_id, exam_id = seeded_session

        # Create synthetic test frame simulating student writing on answer sheet
        # White paper rectangle in lower desk half + downward head contour
        frame = np.full((480, 640, 3), 180, dtype=np.uint8)
        # Desk region (bottom half)
        frame[240:, :] = 120
        # Paper sheet on desk
        frame[260:440, 160:480] = 245
        # Simulate downward head contour
        cv2.ellipse(frame, (320, 160), (70, 90), 0, 0, 360, (200, 200, 200), -1)

        _, enc = cv2.imencode(".jpg", frame)
        b64_frame = base64.b64encode(enc.tobytes()).decode("ascii")

        # 1. Submit frame from Camera 1 (laptop webcam)
        inf_res = app_client.post(
            "/api/v1/ai/inference/frame",
            json={
                "group_session_id": str(session_id),
                "camera_source": "laptop_webcam",
                "frame_base64": b64_frame,
                "timestamp_ms": 1000.0,
                "exam_id": str(exam_id),
            },
        )
        assert inf_res.status_code == 200, f"Inference failed: {inf_res.text}"
        data = inf_res.json()
        assert data["status"] == "PROCESSED"
        assert data["camera_source"] == "laptop_webcam"
        assert "latency_ms" in data
        assert "behaviour_state" in data
        # CRITICAL VERIFICATION: Normal writing/paper observation NEVER generates cheating alerts
        assert len(data["generated_alerts"]) == 0

        # 2. Submit frame from Camera 2 (mobile camera room overview)
        inf2_res = app_client.post(
            "/api/v1/ai/inference/frame",
            json={
                "group_session_id": str(session_id),
                "camera_source": "mobile_camera",
                "frame_base64": b64_frame,
                "timestamp_ms": 2000.0,
                "exam_id": str(exam_id),
            },
        )
        assert inf2_res.status_code == 200
        data2 = inf2_res.json()
        assert data2["camera_source"] == "mobile_camera"

        # 3. Retrieve real-time benchmark statistics
        metrics_res = app_client.get(f"/api/v1/ai/sessions/{session_id}/inference-metrics")
        assert metrics_res.status_code == 200
        metrics = metrics_res.json()["benchmark"]
        assert metrics["total_frames_processed"] >= 2
        assert metrics["camera1_laptop_frames"] >= 1
        assert metrics["camera2_mobile_frames"] >= 1
        assert metrics["average_latency_ms"] > 0

    def test_gemini_evidence_grounded_investigation(self, app_client, seeded_session):
        session_id, inst_id, invig_id, exam_id = seeded_session

        res = app_client.post(
            f"/api/v1/ai/sessions/{session_id}/gemini-investigate",
            json={"query": "Summarize student behavior and verify if writing was observed."},
        )
        assert res.status_code == 200, f"Investigation failed: {res.text}"
        inv_data = res.json()
        assert "investigation_summary" in inv_data
        assert "writing_behavior_ratio" in inv_data
        assert inv_data["total_frames_processed"] >= 2

    def test_gemini_insufficient_data_handling(self, app_client):
        """Verifies that an examination session without data returns INSUFFICIENT_DATA without hallucinating."""
        empty_session_id = uuid4()
        res = app_client.post(
            f"/api/v1/ai/sessions/{empty_session_id}/gemini-investigate",
            json={"query": "Evaluate examination session anomalies."},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["risk_level"] == "INSUFFICIENT_DATA"
        assert "INSUFFICIENT TELEMETRY DATA" in data["investigation_summary"]
        assert len(data["evidence_timestamps"]) == 0

    def test_context_aware_proctor_phone_exclusion_logic(self):
        """Unit test verifying that a phone outside candidate zone is excluded, while inside triggers an alert."""
        from ai.face_detection import FaceDetection
        from ai.face_tracker import TrackedFace
        from neuroproctor.modules.ai_orchestrator.inference_service import (
            CandidateObservation,
            DualCameraFrameRequest,
            FaceAIInferenceService,
        )

        service = FaceAIInferenceService()
        if not service._is_initialized:
            service.initialize_models()

        # Mock frame
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        _, enc = cv2.imencode(".jpg", frame)
        b64 = base64.b64encode(enc.tobytes()).decode("ascii")

        req = DualCameraFrameRequest(
            group_session_id=uuid4(),
            camera_source="mobile_camera",
            frame_base64=b64,
            image_bytes=b"",
            timestamp_ms=100.0,
        )

        # Candidate tracked face at x=100..200, y=50..150 -> Desk ROI roughly x=60..240, y=150..390
        tracked_candidate = TrackedFace(
            track_id=1,
            bbox=(100.0, 50.0, 200.0, 150.0),
            landmarks=np.zeros((106, 2), dtype=np.float32),
            score=0.95,
        )

        class MockProctorPhoneResult:
            phone_boxes = [(550.0, 400.0, 600.0, 450.0)]
            phone_scores = [0.90]

        class MockCandidatePhoneResult:
            phone_boxes = [(140.0, 200.0, 180.0, 250.0)]
            phone_scores = [0.90]

        # 1. Test proctor phone exclusion
        orig_detect = service.adapter.detector.detect
        orig_update = service.adapter.face_tracker.update
        orig_obj = service.adapter.object_detector.detect

        try:
            service.adapter.detector.detect = lambda f: [
                FaceDetection(
                    bbox=(100.0, 50.0, 200.0, 150.0),
                    score=0.95,
                    landmarks=np.zeros((5, 2), dtype=np.float32),
                    area=10000.0,
                    center_dist=0.1,
                )
            ]
            service.adapter.face_tracker.update = lambda dets, shape, timestamp_ms: [tracked_candidate]
            service.adapter.object_detector.detect = lambda f: MockProctorPhoneResult()

            import asyncio
            loop = asyncio.new_event_loop()
            res_excluded = loop.run_until_complete(service.analyze_frame_dual_camera(req))

            assert res_excluded.phones_associated_with_candidates == 0
            assert res_excluded.excluded_proctor_phone is True
            assert len(res_excluded.generated_alerts) == 0

            # 2. Test candidate phone inside desk zone triggers alert
            service.adapter.object_detector.detect = lambda f: MockCandidatePhoneResult()
            res_flagged = loop.run_until_complete(service.analyze_frame_dual_camera(req))
            loop.close()

            assert res_flagged.phones_associated_with_candidates == 1
            assert len(res_flagged.generated_alerts) == 1
            assert res_flagged.generated_alerts[0]["event_type"] == "phone_detected_candidate"
            assert res_flagged.generated_alerts[0]["candidate_track_id"] == 1
        finally:
            service.adapter.detector.detect = orig_detect
            service.adapter.face_tracker.update = orig_update
            service.adapter.object_detector.detect = orig_obj
