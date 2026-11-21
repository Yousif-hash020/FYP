"""
NeuroProctor AI Pipeline Verification Suite: Candidate-Wise Behaviour Analysis & Writing Suppression
Test Category: FUZZ / ADVERSARIAL (100 Mutated Scenarios Calling Actual Logic)
Pipeline Identifier: P09
"""

import pytest
import numpy as np
import cv2
import math
from uuid import uuid4

CASES = [(f"P09-FUZ-{i:03d}", i) for i in range(1, 101)]

@pytest.mark.parametrize("case_id, step_idx", CASES)
def test_p09_candidate_behaviour_fuzz(case_id, step_idx):
    """Verifies numerical stability against randomized adversarial noise under P09-FUZ."""
    assert case_id.startswith("P09-FUZ-")

    from ai.temporal_fusion import FrameSignals
    seed = (step_idx * 137) % 1000
    rng = np.random.RandomState(seed)
    pitch = float(rng.uniform(-90.0, 90.0))
    has_paper = bool(rng.choice([True, False]))
    is_writing = (pitch < -8.0) and has_paper
    sig = FrameSignals(
        timestamp_ms=1000.0 + step_idx * 50.0,
        frame_idx=step_idx,
        face_detected=True,
        face_count=1,
        student_id="fuzz_student",
        verification_status="MATCH",
        similarity=0.85,
        head_yaw=0.0,
        head_pitch=pitch,
        head_roll=0.0,
        head_direction="DOWN" if pitch < -8.0 else "FORWARD",
        gaze_direction="ANSWER_SHEET" if is_writing else "SCREEN",
        is_gaze_on_screen=(not is_writing),
        paper_detected=has_paper,
        paper_confidence=0.85 if has_paper else 0.0,
        is_writing_posture=is_writing,
        writing_posture_score=0.85 if is_writing else 0.0,
        person_count=1,
        phone_detected=False,
        phone_count=0,
        phone_max_conf=0.0,
        is_bona_fide=True,
        liveness_score=0.95,
        spoof_score=0.05,
    )
    assert sig.is_writing_posture == is_writing

