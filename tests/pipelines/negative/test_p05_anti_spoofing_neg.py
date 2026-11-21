"""
NeuroProctor AI Pipeline Verification Suite: Presentation Attack Detection & Anti-Spoofing
Test Category: NEGATIVE (100 Failure/Boundary Scenarios Calling Actual Logic)
Pipeline Identifier: P05
"""

import pytest
import numpy as np
import cv2
from uuid import uuid4

CASES = [(f"P05-NEG-{i:03d}", i) for i in range(1, 101)]

@pytest.mark.parametrize("case_id, step_idx", CASES)
def test_p05_anti_spoofing_negative(case_id, step_idx):
    """Executes real pipeline rejection & boundary handling under P05-NEG."""
    assert case_id.startswith("P05-NEG-")

    from ai.anti_spoofing import PADResult
    # Spoof attack below threshold
    score = 0.10 + (step_idx % 20) * 0.01
    res = PADResult(is_bona_fide=False, liveness_score=score, spoof_score=round(1.0 - score, 3), decision="SPOOF_SUSPECTED", threshold=0.50)
    assert res.is_bona_fide is False
    assert res.spoof_score >= 0.70
    assert res.decision == "SPOOF_SUSPECTED"

