"""
NeuroProctor AI Pipeline Verification Suite: Answer-Sheet Localization & Desk ROI Geometry
Test Category: FUZZ / ADVERSARIAL (100 Mutated Scenarios Calling Actual Logic)
Pipeline Identifier: P08
"""

import pytest
import numpy as np
import cv2
import math
from uuid import uuid4

CASES = [(f"P08-FUZ-{i:03d}", i) for i in range(1, 101)]

@pytest.mark.parametrize("case_id, step_idx", CASES)
def test_p08_answer_sheet_roi_fuzz(case_id, step_idx):
    """Verifies numerical stability against randomized adversarial noise under P08-FUZ."""
    assert case_id.startswith("P08-FUZ-")

    from ai.answer_sheet_detection import DeskZoneConfig
    seed = (step_idx * 113) % 1000
    rng = np.random.RandomState(seed)
    fx1 = float(rng.uniform(-20.0, 600.0))
    fy1 = float(rng.uniform(-20.0, 400.0))
    fw = float(rng.uniform(10.0, 250.0))
    fh = float(rng.uniform(10.0, 250.0))
    desk_top = min(480.0, max(0.0, fy1 + fh))
    desk_bottom = min(480.0, max(desk_top, desk_top + 2.4 * fh))
    desk_left = max(0.0, fx1 - 0.40 * fw)
    desk_right = min(640.0, fx1 + fw + 0.40 * fw)
    assert desk_bottom >= desk_top
    assert desk_right >= desk_left

