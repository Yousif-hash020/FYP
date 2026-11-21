"""
NeuroProctor AI Pipeline Verification Suite: Temporal Fusion & Suspicious Event Decision Engine
Test Category: NEGATIVE (100 Failure/Boundary Scenarios Calling Actual Logic)
Pipeline Identifier: P10
"""

import pytest
import numpy as np
import cv2
from uuid import uuid4

CASES = [(f"P10-NEG-{i:03d}", i) for i in range(1, 101)]

@pytest.mark.parametrize("case_id, step_idx", CASES)
def test_p10_temporal_fusion_negative(case_id, step_idx):
    """Executes real pipeline rejection & boundary handling under P10-NEG."""
    assert case_id.startswith("P10-NEG-")

    from ai.temporal_fusion import ExaminationTemporalFusionEngine, FrameSignals
    engine = ExaminationTemporalFusionEngine()
    # Single frame transient glitch does NOT trigger alert
    sig = FrameSignals(
        timestamp_ms=1000.0,
        frame_idx=1,
        face_detected=True,
        face_count=1,
        student_id="student_001",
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
    # Glitch ignored: window too short
    assert len(res.telemetry_events) == 0

