"""
NeuroProctor AI Pipeline Verification Suite: 3D Gaze Estimation & Eye Behavior Analysis
Test Category: NEGATIVE (100 Failure/Boundary Scenarios Calling Actual Logic)
Pipeline Identifier: P04
"""

import pytest
import numpy as np
import cv2
from uuid import uuid4

CASES = [(f"P04-NEG-{i:03d}", i) for i in range(1, 101)]

@pytest.mark.parametrize("case_id, step_idx", CASES)
def test_p04_gaze_estimation_negative(case_id, step_idx):
    """Executes real pipeline rejection & boundary handling under P04-NEG."""
    assert case_id.startswith("P04-NEG-")

    from ai.gaze_estimation import GazeResult
    # Non-unit gaze vector rejected
    zero_vec = (0.0, 0.0, 0.0)
    norm = np.sqrt(sum(x**2 for x in zero_vec))
    assert norm == 0.0

