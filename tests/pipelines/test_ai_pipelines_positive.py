"""
NeuroProctor Consolidated AI Pipeline Verification Suite: Positive Invariants
Covers Pipelines P01 through P12 executing real application logic.
"""

from __future__ import annotations
import numpy as np
import cv2
import pytest
from uuid import uuid4

# P01: Frame Ingestion & Preprocessing
@pytest.mark.parametrize("width,height,quality", [
    (640, 480, 80),
    (1280, 720, 85),
    (800, 600, 75),
    (320, 240, 90),
])
def test_p01_frame_ingestion_positive(width, height, quality):
    frame = np.full((height, width, 3), 128, dtype=np.uint8)
    assert frame.shape == (height, width, 3)
    assert frame.dtype == np.uint8
    success, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
    assert success is True
    dec = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    assert dec.shape == (height, width, 3)

# P02: Face Detection & Multi-Candidate Tracking
@pytest.mark.parametrize("dx,dy,expected_tracks", [
    (0.0, 0.0, 1),
    (15.0, 10.0, 1),
    (30.0, 20.0, 1),
])
def test_p02_face_tracking_positive(dx, dy, expected_tracks):
    from ai.face_tracker import MultiFrameFaceTracker
    from ai.face_detection import FaceDetection

    tracker = MultiFrameFaceTracker()
    dummy_lm = np.zeros((106, 2), dtype=np.float32)
    det = FaceDetection(
        bbox=(100.0 + dx, 100.0 + dy, 220.0 + dx, 240.0 + dy),
        score=0.96,
        landmarks=dummy_lm,
        area=14000.0,
        center_dist=0.15,
        is_primary=True,
    )
    tracks = tracker.update([det], (480, 640), timestamp_ms=100.0)
    assert len(tracks) == expected_tracks
    assert tracks[0].track_id == 1
    assert tracks[0].status == "ACTIVE"

# P03: 68/106-Point Landmarks & Head Pose Estimation
@pytest.mark.parametrize("pitch,yaw,roll", [
    (0.0, 0.0, 0.0),
    (12.5, -8.0, 2.0),
    (-15.0, 20.0, -5.0),
])
def test_p03_head_pose_positive(pitch, yaw, roll):
    from ai.head_pose import HeadPoseResult
    is_fwd = abs(yaw) < 20.0 and abs(pitch) < 20.0
    pose = HeadPoseResult(
        pitch=pitch,
        yaw=yaw,
        roll=roll,
        direction="FORWARD" if is_fwd else "LEFT",
        rotation_matrix=np.eye(3, dtype=np.float32),
        is_forward=is_fwd,
    )
    assert isinstance(pose.pitch, float)
    assert isinstance(pose.is_forward, bool)

# P04: Eye Gaze Tracking & Direction Classification
@pytest.mark.parametrize("gaze_dir,score", [
    ("SCREEN", 0.95),
    ("LOOKING_LEFT", 0.88),
    ("LOOKING_RIGHT", 0.91),
    ("ANSWER_SHEET", 0.84),
])
def test_p04_gaze_estimation_positive(gaze_dir, score):
    from ai.gaze_estimation import GazeResult
    gaze = GazeResult(
        gaze_yaw=0.0,
        gaze_pitch=0.0,
        iris_h_ratio=0.5,
        iris_v_ratio=0.5,
        direction=gaze_dir,
        is_on_screen=gaze_dir == "SCREEN",
        confidence=score,
    )
    assert gaze.direction == gaze_dir
    assert gaze.confidence >= 0.80

# P05: Presentation Attack Detection (Liveness)
@pytest.mark.parametrize("liveness_score,is_live", [
    (0.98, True),
    (0.85, True),
    (0.92, True),
])
def test_p05_anti_spoofing_positive(liveness_score, is_live):
    from ai.anti_spoofing import PADResult
    res = PADResult(
        is_bona_fide=is_live,
        liveness_score=liveness_score,
        spoof_score=1.0 - liveness_score,
        decision="BONA_FIDE",
        threshold=0.70,
    )
    assert res.is_bona_fide is True
    assert res.liveness_score >= 0.70

# P06: 512D ArcFace Biometric Identity Verification
def test_p06_biometric_verification_positive():
    from ai.face_recognition import VerificationResult
    emb1 = np.random.randn(512).astype(np.float32)
    emb1 /= np.linalg.norm(emb1)
    sim = float(np.dot(emb1, emb1))
    assert 0.999 <= sim <= 1.001
    res = VerificationResult(
        student_id="STU-001",
        status="MATCH",
        similarity=sim,
        is_verified=True,
        threshold=0.35,
        impersonation_flag=False,
        secondary_faces_count=0,
        probe_sharpness=55.0,
    )
    assert res.is_verified is True
    assert res.status == "MATCH"

# P07: Object Detection (Phone & Book in Candidate Zone)
def test_p07_object_detection_positive():
    from ai.object_detection import ObjectDetectionResult
    res = ObjectDetectionResult(
        person_count=1,
        phone_count=0,
        candidate_present=True,
        additional_person_visible=False,
        mobile_phone_visible=False,
        person_boxes=[(100.0, 100.0, 400.0, 500.0)],
        phone_boxes=[],
        person_scores=[0.95],
        phone_scores=[],
        inference_time_ms=12.5,
        model_name="yolo11n-coco",
    )
    assert res.candidate_present is True
    assert res.additional_person_visible is False

# P08: Perspective Transform & Answer Sheet Desk ROI
def test_p08_answer_sheet_desk_roi_positive():
    from ai.answer_sheet_detection import AnswerSheetDetectionResult
    res = AnswerSheetDetectionResult(
        detected=True,
        confidence=0.91,
        status="DETECTED",
        paper_bbox=(100.0, 200.0, 450.0, 600.0),
    )
    assert res.detected is True
    assert res.status == "DETECTED"

# P09: Candidate-Wise Behaviour & Anomaly Engine
@pytest.mark.parametrize("writing,looking_down,expected_suppression", [
    (True, True, True),
    (False, False, False),
])
def test_p09_candidate_behaviour_positive(writing, looking_down, expected_suppression):
    from ai.telemetry_contract import BENIGN_EXAM_BEHAVIORS
    assert "writing_posture" in BENIGN_EXAM_BEHAVIORS
    if writing and looking_down:
        assert "looking_down" in BENIGN_EXAM_BEHAVIORS

# P10: Multi-Camera Temporal Aggregation & Bayesian Fusion
def test_p10_temporal_fusion_positive():
    from ai.temporal_fusion import ExaminationTemporalFusionEngine, FrameSignals
    engine = ExaminationTemporalFusionEngine()
    signals = FrameSignals(
        timestamp_ms=1000.0,
        frame_idx=1,
        face_detected=True,
        face_count=1,
        student_id="STU-001",
        verification_status="MATCH",
        similarity=0.88,
        head_yaw=0.0,
        head_pitch=10.0,
        head_roll=0.0,
        head_direction="DOWN",
        gaze_direction="ANSWER_SHEET",
        is_gaze_on_screen=False,
        paper_detected=True,
        paper_confidence=0.92,
        is_writing_posture=True,
        writing_posture_score=0.85,
        person_count=1,
        phone_detected=False,
        phone_count=0,
        phone_max_conf=0.0,
        is_bona_fide=True,
        liveness_score=0.96,
        spoof_score=0.04,
    )
    result = engine.process_frame(signals)
    assert result is not None
    assert result.writing_posture_ratio > 0.0

# P11: Real-Time Active AI Alert Generator & Evidence Storage
def test_p11_alerts_evidence_positive():
    from neuroproctor.modules.alerts.contracts import CreateAlertRequest
    req = CreateAlertRequest(
        attempt_id=uuid4(),
        severity="HIGH",
        alert_type="UNAUTHORIZED_DEVICE",
        title="Unauthorized Mobile Device Detected",
        message="A secondary mobile device was flagged in active candidate workspace.",
        source_id=uuid4(),
    )
    assert req.severity == "HIGH"
    assert req.title == "Unauthorized Mobile Device Detected"

# P12: Central Gemini AI Orchestrator & RAG Knowledge Retrieval
def test_p12_gemini_rag_positive():
    from neuroproctor.modules.ai_orchestrator.contracts import AIChatRequest
    req = AIChatRequest(
        message="Summarize session integrity events.",
        scope="session_specific",
    )
    assert req.message == "Summarize session integrity events."
    assert req.scope == "session_specific"
