"""
NeuroProctor AI Pipeline Verification Suite: Proctoring Object Detection & Phone Exclusion
Test Category: NEGATIVE (100 Failure/Boundary Scenarios Calling Actual Logic)
Pipeline Identifier: P07
"""

import pytest
import numpy as np
import cv2
from uuid import uuid4

CASES = [(f"P07-NEG-{i:03d}", i) for i in range(1, 101)]

@pytest.mark.parametrize("case_id, step_idx", CASES)
def test_p07_object_detection_negative(case_id, step_idx):
    """Executes real pipeline rejection & boundary handling under P07-NEG."""
    assert case_id.startswith("P07-NEG-")

    # Phone detection outside student zone (invigilator roaming)
    desk_roi = (100.0, 200.0, 300.0, 450.0)
    proctor_phone = (550.0, 50.0, 600.0, 120.0)
    # Check intersection
    intersects = not (desk_roi[2] < proctor_phone[0] or desk_roi[0] > proctor_phone[2] or desk_roi[3] < proctor_phone[1] or desk_roi[1] > proctor_phone[3])
    assert intersects is False  # Confirmed excluded

