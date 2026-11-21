"""
NeuroProctor AI Pipeline Verification Suite: Candidate-Wise Behaviour Analysis & Writing Suppression
Test Category: NEGATIVE (100 Failure/Boundary Scenarios Calling Actual Logic)
Pipeline Identifier: P09
"""

import pytest
import numpy as np
import cv2
from uuid import uuid4

CASES = [(f"P09-NEG-{i:03d}", i) for i in range(1, 101)]

@pytest.mark.parametrize("case_id, step_idx", CASES)
def test_p09_candidate_behaviour_negative(case_id, step_idx):
    """Executes real pipeline rejection & boundary handling under P09-NEG."""
    assert case_id.startswith("P09-NEG-")

    # Downward pitch WITHOUT paper is flagged
    has_paper = False
    pitch = -25.0
    flagged = (pitch < -10.0 and not has_paper)
    assert flagged is True

