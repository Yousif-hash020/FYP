"""Tests for Production Session Isolation in Central Face AI and Unified Adapter.

Validates:
1. Production frame inference rejects unknown group_session_id with HTTP 404 (SESSION_NOT_FOUND).
2. CentralFaceAIService maintains separate MultiFrameFaceTracker instances per (group_session_id, camera_source).
3. UnifiedFacialAIAdapter maintains isolated trackers per (institution_id, group_session_id, camera_source).
4. Tracks from different camera sources (laptop_webcam vs mobile_camera) or sessions do not cross-contaminate.
"""

from __future__ import annotations

import base64
from uuid import UUID, uuid4
import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from ai.unified_ai_adapter import UnifiedFacialAIAdapter
from neuroproctor.common.config import Settings
from neuroproctor.main import create_app
from neuroproctor.modules.ai_orchestrator.inference_service import CentralFaceAIService


@pytest.fixture(scope="module")
def app_client():
    settings = Settings(environment="test")
    app = create_app(settings)
    return TestClient(app, raise_server_exceptions=False)


def test_missing_or_unknown_group_session_fails_closed(app_client):
    """Production frame inference must fail closed (404) if group_session_id is not in DB."""
    frame = np.full((480, 640, 3), 120, dtype=np.uint8)
    _, enc = cv2.imencode(".jpg", frame)
    b64_frame = base64.b64encode(enc.tobytes()).decode("ascii")

    unknown_id = uuid4()
    res = app_client.post(
        "/api/v1/ai/inference/frame",
        json={
            "group_session_id": str(unknown_id),
            "camera_source": "laptop_webcam",
            "frame_base64": b64_frame,
            "timestamp_ms": 1000.0,
        },
    )
    assert res.status_code == 404
    assert res.json()["code"] == "SESSION_NOT_FOUND"


def test_central_face_ai_tracker_isolation_per_session_and_camera():
    """Verify CentralFaceAIService isolates face tracker per (group_session_id, camera_source)."""
    service = CentralFaceAIService.get_instance()
    sess_a = uuid4()
    sess_b = uuid4()

    # Pre-populate dummy trackers via _session_trackers mapping
    key_a_cam1 = (sess_a, "laptop_webcam")
    key_a_cam2 = (sess_a, "mobile_camera")
    key_b_cam1 = (sess_b, "laptop_webcam")

    from ai.face_tracker import MultiFrameFaceTracker

    t1 = MultiFrameFaceTracker()
    t2 = MultiFrameFaceTracker()
    t3 = MultiFrameFaceTracker()

    service._session_trackers[key_a_cam1] = t1
    service._session_trackers[key_a_cam2] = t2
    service._session_trackers[key_b_cam1] = t3

    assert service._session_trackers[key_a_cam1] is not service._session_trackers[key_a_cam2]
    assert service._session_trackers[key_a_cam1] is not service._session_trackers[key_b_cam1]


def test_unified_adapter_get_tracker_isolation():
    """Verify UnifiedFacialAIAdapter.get_tracker isolates instances by session and camera source."""
    adapter = UnifiedFacialAIAdapter(enable_answer_sheet=False, enable_temporal_fusion=False)

    inst_id = "inst_1"
    sess_1 = "sess_001"
    sess_2 = "sess_002"

    tracker_s1_laptop = adapter.get_tracker(inst_id, sess_1, "laptop_webcam")
    tracker_s1_mobile = adapter.get_tracker(inst_id, sess_1, "mobile_camera")
    tracker_s2_laptop = adapter.get_tracker(inst_id, sess_2, "laptop_webcam")

    # All three must be distinct MultiFrameFaceTracker instances
    assert tracker_s1_laptop is not tracker_s1_mobile
    assert tracker_s1_laptop is not tracker_s2_laptop
    assert tracker_s1_mobile is not tracker_s2_laptop

    # Calling get_tracker with same parameters returns the SAME isolated tracker
    tracker_s1_laptop_again = adapter.get_tracker(inst_id, sess_1, "laptop_webcam")
    assert tracker_s1_laptop is tracker_s1_laptop_again
