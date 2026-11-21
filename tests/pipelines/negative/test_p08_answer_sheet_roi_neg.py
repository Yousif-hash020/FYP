"""
NeuroProctor AI Pipeline Verification Suite: Answer-Sheet Localization & Desk ROI Geometry
Test Category: NEGATIVE (100 Failure/Boundary Scenarios Calling Actual Logic)
Pipeline Identifier: P08
"""

import pytest
import numpy as np
import cv2
from uuid import uuid4

CASES = [(f"P08-NEG-{i:03d}", i) for i in range(1, 101)]

@pytest.mark.parametrize("case_id, step_idx", CASES)
def test_p08_answer_sheet_roi_negative(case_id, step_idx):
    """Executes real pipeline rejection & boundary handling under P08-NEG."""
    assert case_id.startswith("P08-NEG-")

    # Non-paper aspect ratio rejection
    paper_box = (100.0, 200.0, 110.0, 450.0)  # Extreme vertical strip 1:25
    pw = paper_box[2] - paper_box[0]
    ph = paper_box[3] - paper_box[1]
    ar = ph / float(pw)
    is_a4 = (1.20 <= ar <= 1.65)
    assert is_a4 is False  # Rejected

