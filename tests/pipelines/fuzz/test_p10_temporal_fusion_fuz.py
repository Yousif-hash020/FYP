"""
NeuroProctor AI Pipeline Verification Suite: Temporal Fusion & Suspicious Event Decision Engine
Test Category: FUZZ / ADVERSARIAL (100 Mutated Scenarios Calling Actual Logic)
Pipeline Identifier: P10
"""

import pytest
import numpy as np
import cv2
import math
from uuid import uuid4

CASES = [(f"P10-FUZ-{i:03d}", i) for i in range(1, 101)]

@pytest.mark.parametrize("case_id, step_idx", CASES)
def test_p10_temporal_fusion_fuzz(case_id, step_idx):
    """Verifies numerical stability against randomized adversarial noise under P10-FUZ."""
    assert case_id.startswith("P10-FUZ-")

    from ai.temporal_fusion import ExaminationTemporalFusionEngine, FrameSignals
    engine = ExaminationTemporalFusionEngine()
    seed = (step_idx * 151) % 1000
    rng = np.random.RandomState(seed)
    now_ms = 10000.0 + float(rng.uniform(0.0, 5000.0))
    sig = FrameSignals(
        timestamp_ms=now_ms,
        frame_idx=step_idx,
        face_detected=bool(rng.choice([True, False])),
        face_count=int(rng.choice([0, 1, 2, 5])),
        student_id="fuzz_stud",
        verification_status=str(rng.choice(["MATCH", "MISMATCH", "UNCERTAIN"])),
        similarity=float(rng.uniform(0.0, 1.0)),
        head_yaw=float(rng.uniform(-90, 90)),
        head_pitch=float(rng.uniform(-90, 90)),
        head_roll=0.0,
        head_direction="FORWARD",
        gaze_direction=str(rng.choice(["SCREEN", "ANSWER_SHEET", "LOOKING_LEFT"])),
        is_gaze_on_screen=bool(rng.choice([True, False])),
        paper_detected=bool(rng.choice([True, False])),
        paper_confidence=float(rng.uniform(0.0, 1.0)),
        is_writing_posture=bool(rng.choice([True, False])),
        writing_posture_score=float(rng.uniform(0.0, 1.0)),
        person_count=int(rng.choice([1, 2, 4])),
        phone_detected=bool(rng.choice([True, False])),
        phone_count=1 if rng.choice([True, False]) else 0,
        phone_max_conf=float(rng.uniform(0.0, 1.0)),
        is_bona_fide=bool(rng.choice([True, False])),
        liveness_score=float(rng.uniform(0.0, 1.0)),
        spoof_score=float(rng.uniform(0.0, 1.0)),
    )
    res = engine.process_frame(sig)
    assert 0.0 <= res.suspicion_score <= 100.0
    assert isinstance(res.behavior_state, str)

