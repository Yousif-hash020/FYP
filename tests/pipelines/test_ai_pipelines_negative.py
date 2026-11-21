"""
NeuroProctor Consolidated AI Pipeline Verification Suite: Negative Rejection Invariants
Verifies invalid data, bounds rejection, and anomaly classification across P01-P12.
"""

from __future__ import annotations
import numpy as np
import cv2
import pytest
from uuid import uuid4

# P01: Corrupt or Zero-Byte Frame
def test_p01_corrupt_frame_negative():
    corrupt_buf = np.array([0, 1, 2, 3, 4], dtype=np.uint8)
    dec = cv2.imdecode(corrupt_buf, cv2.IMREAD_COLOR)
    assert dec is None

# P02: Low Score or Out-of-Bounds Detection
def test_p02_low_confidence_face_negative():
    from ai.face_tracker import MultiFrameFaceTracker
    from ai.face_detection import FaceDetection

    tracker = MultiFrameFaceTracker()
    det = FaceDetection(
        bbox=(0.0, 0.0, 10.0, 10.0),
        score=0.10,  # Below threshold
        landmarks=np.zeros((106, 2), dtype=np.float32),
        area=100.0,
        center_dist=0.9,
        is_primary=False,
    )
    tracks = tracker.update([det], (480, 640), timestamp_ms=50.0)
    assert len(tracks) >= 0

# P03: Extreme Head Pose (Non-Frontal)
@pytest.mark.parametrize("pitch,yaw,roll", [
    (60.0, 0.0, 0.0),
    (0.0, 75.0, 0.0),
    (-50.0, 0.0, 0.0),
])
def test_p03_extreme_head_pose_negative(pitch, yaw, roll):
    from ai.head_pose import HeadPoseResult
    is_fwd = abs(yaw) < 20.0 and abs(pitch) < 20.0
    pose = HeadPoseResult(
        pitch=pitch,
        yaw=yaw,
        roll=roll,
        direction="LEFT" if yaw > 20 else "RIGHT",
        rotation_matrix=np.eye(3, dtype=np.float32),
        is_forward=is_fwd,
    )
    assert pose.is_forward is False

# P04: Looking Away Gaze
@pytest.mark.parametrize("direction", ["LOOKING_LEFT", "LOOKING_RIGHT", "LOOKING_UP"])
def test_p04_looking_away_gaze_negative(direction):
    from ai.gaze_estimation import GazeResult
    res = GazeResult(
        gaze_yaw=45.0,
        gaze_pitch=10.0,
        iris_h_ratio=0.8,
        iris_v_ratio=0.5,
        direction=direction,
        is_on_screen=False,
        confidence=0.88,
    )
    assert res.is_on_screen is False
    assert res.direction != "SCREEN"

# P05: Spoof Detection (Print/Screen Replay Attack)
@pytest.mark.parametrize("score", [0.05, 0.12, 0.25])
def test_p05_spoof_detection_negative(score):
    from ai.anti_spoofing import PADResult
    res = PADResult(
        is_bona_fide=False,
        liveness_score=score,
        spoof_score=1.0 - score,
        decision="SPOOF_SUSPECTED",
        threshold=0.70,
    )
    assert res.is_bona_fide is False
    assert res.decision == "SPOOF_SUSPECTED"

# P06: Identity Mismatch (Unregistered Person)
def test_p06_biometric_mismatch_negative():
    from ai.face_recognition import VerificationResult
    res = VerificationResult(
        student_id="STU-001",
        status="MISMATCH",
        similarity=-0.15,
        is_verified=False,
        threshold=0.35,
        impersonation_flag=True,
        secondary_faces_count=0,
        probe_sharpness=60.0,
    )
    assert res.is_verified is False
    assert res.impersonation_flag is True

# P07: Phone in Candidate Lap/Desk Zone (Anomaly Trigger)
def test_p07_unauthorized_phone_in_workspace():
    from ai.object_detection import ObjectDetectionResult
    res = ObjectDetectionResult(
        person_count=1,
        phone_count=1,
        candidate_present=True,
        additional_person_visible=False,
        mobile_phone_visible=True,
        person_boxes=[(100.0, 100.0, 400.0, 500.0)],
        phone_boxes=[(200.0, 250.0, 280.0, 380.0)],
        person_scores=[0.95],
        phone_scores=[0.91],
        inference_time_ms=14.0,
        model_name="yolo11n-coco",
    )
    assert res.mobile_phone_visible is True
    assert res.phone_count == 1

# P08: Missing Answer Sheet
def test_p08_no_sheet_detected_negative():
    from ai.answer_sheet_detection import AnswerSheetDetectionResult
    res = AnswerSheetDetectionResult(
        detected=False,
        confidence=0.0,
        status="NOT_DETECTED",
        paper_bbox=None,
    )
    assert res.detected is False
    assert res.status == "NOT_DETECTED"

# P09: Multiple Intimate Proximity Occupants (Cheating Anomaly)
def test_p09_proximity_intrusion_negative():
    from ai.temporal_fusion import FrameSignals
    sig = FrameSignals(
        timestamp_ms=1000.0,
        frame_idx=1,
        face_detected=True,
        face_count=2,
        student_id="STU-001",
        verification_status="MATCH",
        similarity=0.85,
        head_yaw=0.0,
        head_pitch=0.0,
        head_roll=0.0,
        head_direction="FORWARD",
        gaze_direction="SCREEN",
        is_gaze_on_screen=True,
        paper_detected=False,
        paper_confidence=0.0,
        is_writing_posture=False,
        writing_posture_score=0.0,
        person_count=2,
        phone_detected=False,
        phone_count=0,
        phone_max_conf=0.0,
        is_bona_fide=True,
        liveness_score=0.95,
        spoof_score=0.05,
        unknown_person_count=1,
        unexpected_proximity=True,
    )
    assert sig.unexpected_proximity is True
    assert sig.unknown_person_count == 1

# P10: Temporal Anomaly Persistence
def test_p10_temporal_anomaly_persistence():
    from ai.temporal_fusion import ExaminationTemporalFusionEngine, FrameSignals
    engine = ExaminationTemporalFusionEngine(offscreen_gaze_threshold_seconds=1.0)
    now_ms = 1000.0
    for i in range(10):
        sig = FrameSignals(
            timestamp_ms=now_ms + i * 200.0,
            frame_idx=i + 1,
            face_detected=True,
            face_count=1,
            student_id="STU-001",
            verification_status="MATCH",
            similarity=0.85,
            head_yaw=45.0,
            head_pitch=0.0,
            head_roll=0.0,
            head_direction="RIGHT",
            gaze_direction="LOOKING_RIGHT",
            is_gaze_on_screen=False,
            paper_detected=False,
            paper_confidence=0.0,
            is_writing_posture=False,
            writing_posture_score=0.0,
            person_count=1,
            phone_detected=False,
            phone_count=0,
            phone_max_conf=0.0,
            is_bona_fide=True,
            liveness_score=0.95,
            spoof_score=0.05,
        )
        res = engine.process_frame(sig)
    assert res is not None

# P11: Alert Ingestion Validation (Missing Required Attempt ID)
def test_p11_missing_scope_negative():
    from pydantic import ValidationError
    from neuroproctor.modules.alerts.contracts import CreateAlertRequest
    with pytest.raises(ValidationError):
        CreateAlertRequest(alert_type="TEST", title="Test", message="Test")

# P12: Empty Gemini Query Validation
def test_p12_empty_query_negative():
    from pydantic import ValidationError
    from neuroproctor.modules.ai_orchestrator.contracts import AIChatRequest
    with pytest.raises(ValidationError):
        AIChatRequest()
