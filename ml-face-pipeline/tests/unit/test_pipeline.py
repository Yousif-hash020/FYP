from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import numpy as np
import pytest
from test_geometry import projected

from neuroproctor_face import FacePipeline, SessionRef
from neuroproctor_face.temporal import TemporalState


class Detector:
    model_id = "explicit-unit-double"
    device = "cpu"

    def __init__(self, count=1):
        self.count = count

    def detect(self, frame):
        return [{"bbox": [30, 20, 290, 230], "confidence": None} for _ in range(self.count)]


class Landmarks:
    model_id = "explicit-unit-double"

    def detect(self, frame, box):
        return projected((0, 0, 0), 320, 240)


def scope():
    return SessionRef(uuid4(), uuid4(), uuid4())


def frame():
    return np.random.default_rng(19).integers(30, 210, (240, 320, 3), np.uint8)


def test_zero_timestamp_calibration_and_replay():
    key = scope()
    p = FacePipeline(Detector(), Landmarks(), authorize=lambda k: k == key)
    p.request_calibration(key)
    for index in range(5):
        result = p.process_frame(frame(), key, index * 100)
    assert result["head_pose"]["direction"] == "FORWARD"
    assert result["head_pose"]["confidence"] is None
    with pytest.raises(ValueError, match="Replayed"):
        p.process_frame(frame(), key, 400)


def test_authorization_before_and_after_inference_has_no_state_leak():
    key = scope()
    calls = []
    p = FacePipeline(Detector(), Landmarks())
    with pytest.raises(PermissionError):
        p.process_frame(frame(), key, 0)
    assert not p.sessions

    def authority(k):
        calls.append(k)
        return len(calls) == 1

    p.authorize = authority
    with pytest.raises(PermissionError):
        p.process_frame(frame(), key, 0)
    assert not p.sessions


@pytest.mark.parametrize(
    "input_frame",
    [
        None,
        np.zeros((5, 5, 3), np.uint8),
        np.zeros((64, 64, 3), float),
        np.zeros((64, 64), np.uint8),
    ],
)
def test_invalid_frame_does_not_become_observed_face_absence(input_frame):
    key = scope()
    p = FacePipeline(Detector(), authorize=lambda k: True)
    result = p.process_frame(input_frame, key, 0)
    assert result["status"] == "UNAVAILABLE" and result["face"]["count"] is None
    assert result["head_pose"]["direction"] == result["eye_direction"]["direction"] == "UNKNOWN"


@pytest.mark.parametrize("count,quality", [(0, "NO_FACE"), (2, "MULTIPLE_FACES")])
def test_missing_or_multiple_faces_never_run_landmarks(count, quality):
    class Forbidden:
        def detect(self, *args):
            raise AssertionError("Do not select a face from ambiguity")

    key = scope()
    p = FacePipeline(Detector(count), Forbidden(), authorize=lambda k: True)
    result = p.process_frame(frame(), key, 0)
    assert result["face"]["quality"] == quality
    assert result["head_pose"]["direction"] == "UNKNOWN" and not result["landmarks"]["available"]


def test_foreign_tenant_same_session_id_cannot_reuse_calibration():
    first = scope()
    second = SessionRef(uuid4(), first.attempt_id, first.session_id)
    p = FacePipeline(Detector(), Landmarks(), authorize=lambda k: k in {first, second})
    p.request_calibration(first)
    for i in range(5):
        p.process_frame(frame(), first, i * 100)
    other = p.process_frame(frame(), second, 0)
    assert other["head_pose"]["direction"] == "UNKNOWN"
    assert p.sessions[first].pose.baseline is not None and p.sessions[second].pose.baseline is None


def test_concurrent_sessions_capacity_gap_and_cleanup():
    keys = [scope(), scope()]
    p = FacePipeline(Detector(), Landmarks(), authorize=lambda k: True, maximum_sessions=2)
    with ThreadPoolExecutor(2) as threads:
        results = list(threads.map(lambda key: p.process_frame(frame(), key, 0), keys))
    assert len(results) == 2 and len(p.sessions) == 2
    with pytest.raises(RuntimeError, match="CAPACITY"):
        p.process_frame(frame(), scope(), 0)
    p.close_session(keys[0])
    p.process_frame(frame(), scope(), 0)
    p.close()
    assert not p.sessions
    with pytest.raises(RuntimeError, match="closed"):
        p.process_frame(frame(), keys[1], 100)


def test_sampling_and_expired_state_are_bounded():
    key = scope()
    p = FacePipeline(Detector(), Landmarks(), authorize=lambda k: True)
    p.process_frame(frame(), key, 0)
    assert p.process_frame(frame(), key, 1)["status"] == "SKIPPED_SAMPLING"
    p.sessions[key].touched -= 100
    p.process_frame(frame(), scope(), 0)
    assert key not in p.sessions


def test_temporal_confirmation_end_deduplication_cooldown_and_gap():
    state = TemporalState(duration_ms=200, confirmations=3, cooldown_ms=1000)
    assert state.update("HEAD_LEFT", 0) == [] and state.update("HEAD_LEFT", 100) == []
    assert state.update("HEAD_LEFT", 200)[0]["phase"] == "START"
    assert state.update("HEAD_LEFT", 300) == []
    ended = state.update(None, 400)
    assert ended[0]["phase"] == "END" and ended[0]["end_ms"] == 300
    for time in [500, 600, 700]:
        assert state.update("HEAD_LEFT", time) == []
    assert state.update("HEAD_LEFT", 3000) == []


@pytest.mark.parametrize("missing_model", [False, True])
def test_landmark_unavailability_discards_previous_eye_history(missing_model):
    key = scope()
    p = FacePipeline(Detector(), Landmarks(), authorize=lambda k: k == key)
    p.process_frame(frame(), key, 0)
    p.sessions[key].eye_history.append((0.8, 0.5))

    class MissingLandmarks:
        model_id = "explicit-unavailable-double"

        def detect(self, *args):
            return None

    p.landmarks = None if missing_model else MissingLandmarks()
    result = p.process_frame(frame(), key, 100)
    assert result["eye_direction"]["direction"] == "UNKNOWN"
    assert not p.sessions[key].eye_history


def test_optional_pad_failure_preserves_valid_face_result():
    class FailingPad:
        def diagnose(self, *args):
            raise RuntimeError("Explicit simulated optional-model failure")

    key = scope()
    p = FacePipeline(
        Detector(),
        Landmarks(),
        authorize=lambda k: k == key,
        pad_model=FailingPad(),
        enable_pad_diagnostics=True,
    )
    result = p.process_frame(frame(), key, 0)
    assert result["anti_spoofing"]["status"] == "UNAVAILABLE"
    assert result["face"]["count"] == 1 and result["landmarks"]["available"]
