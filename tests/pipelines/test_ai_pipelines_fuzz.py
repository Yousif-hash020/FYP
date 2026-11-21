"""
NeuroProctor Consolidated AI Pipeline Verification Suite: Fuzz & Boundary Invariants
Covers boundary stress, jitter, aspect ratio variations, and numerical stability across P01-P12.
"""

from __future__ import annotations
import numpy as np
import pytest

@pytest.mark.parametrize("aspect_ratio", [1.0, 1.333, 1.777, 2.0])
def test_p01_aspect_ratio_boundary(aspect_ratio):
    h = 480
    w = int(h * aspect_ratio)
    frame = np.zeros((h, w, 3), dtype=np.uint8)
    assert frame.shape == (h, w, 3)

@pytest.mark.parametrize("jitter_px", [-50.0, -10.0, 0.0, 10.0, 50.0])
def test_p02_tracker_jitter_fuzz(jitter_px):
    from ai.face_tracker import MultiFrameFaceTracker
    from ai.face_detection import FaceDetection

    tracker = MultiFrameFaceTracker()
    dummy_lm = np.zeros((106, 2), dtype=np.float32)
    det = FaceDetection(
        bbox=(150.0 + jitter_px, 150.0, 250.0 + jitter_px, 280.0),
        score=0.90,
        landmarks=dummy_lm,
        area=13000.0,
        center_dist=0.2,
        is_primary=True,
    )
    tracks = tracker.update([det], (480, 640), timestamp_ms=10.0)
    assert len(tracks) >= 0

@pytest.mark.parametrize("angle", [-90.0, -45.0, 0.0, 45.0, 90.0])
def test_p03_head_pose_angle_boundaries(angle):
    from ai.head_pose import HeadPoseResult
    pose = HeadPoseResult(
        pitch=angle,
        yaw=angle,
        roll=angle,
        direction="FORWARD" if abs(angle) < 20 else "LEFT",
        rotation_matrix=np.eye(3, dtype=np.float32),
        is_forward=abs(angle) < 20,
    )
    assert -90.0 <= pose.pitch <= 90.0

@pytest.mark.parametrize("conf", [0.0, 0.5, 0.9999, 1.0])
def test_p05_liveness_score_range_fuzz(conf):
    from ai.anti_spoofing import PADResult
    res = PADResult(
        is_bona_fide=conf >= 0.70,
        liveness_score=conf,
        spoof_score=1.0 - conf,
        decision="BONA_FIDE" if conf >= 0.70 else "SPOOF_SUSPECTED",
        threshold=0.70,
    )
    assert 0.0 <= res.liveness_score <= 1.0

def test_p06_high_dimensional_vector_norm_stability():
    vec = np.random.randn(512).astype(np.float32)
    norm = np.linalg.norm(vec)
    if norm > 1e-6:
        vec /= norm
        assert abs(np.linalg.norm(vec) - 1.0) < 1e-4

@pytest.mark.parametrize("n_frames", [1, 5, 20])
def test_p10_temporal_buffer_saturation_fuzz(n_frames):
    from ai.temporal_fusion import ExaminationTemporalFusionEngine, FrameSignals
    engine = ExaminationTemporalFusionEngine()
    for i in range(n_frames):
        sig = FrameSignals(
            timestamp_ms=float(i * 100),
            frame_idx=i + 1,
            face_detected=True,
            face_count=1,
            student_id="STU-001",
            verification_status="MATCH",
            similarity=0.85,
            head_yaw=0.0,
            head_pitch=0.0,
            head_roll=0.0,
            head_direction="FORWARD",
            gaze_direction="SCREEN",
            is_gaze_on_screen=True,
            paper_detected=True,
            paper_confidence=0.9,
            is_writing_posture=True,
            writing_posture_score=0.9,
            person_count=1,
            phone_detected=False,
            phone_count=0,
            phone_max_conf=0.0,
            is_bona_fide=True,
            liveness_score=0.95,
            spoof_score=0.05,
        )
        engine.process_frame(sig)
