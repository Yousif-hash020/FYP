"""Main positive and negative runtime checks; synthetic fixtures are not model metrics."""

from dataclasses import replace
from uuid import uuid4

import numpy as np
import pytest

from monitoring.face import OrientationState, pupil_position
from monitoring.pipeline import SessionKey, UnifiedInferenceService
from monitoring.qualification import DetectorEvidence
from monitoring.tracking import ObjectTracker

SHA = "a" * 64


def evidence(**updates):
    e = DetectorEvidence(
        "phone", SHA, "b" * 64, 0.8, 0.8, 0.8, 100, True, True, True, True, True, True, True, True
    )
    return replace(e, **updates)


class Detector:
    metadata = {"sha256": SHA}
    calls = 0

    def detect(self, rgb):
        self.calls += 1
        return [{"label": "phone", "box": [0.1, 0.1, 0.4, 0.5], "score": 0.9, "model_sha256": SHA}]


def key():
    return SessionKey(uuid4(), uuid4(), "student-camera", uuid4())


def process(service, session, pts=0, **overrides):
    args = dict(pts=pts, timebase_num=1, timebase_den=1000, segment_id=uuid4(), authorized=True)
    args.update(overrides)
    return service.process(session, np.zeros((32, 32, 3), np.uint8), **args)


def test_experimental_gate_accepts_exact_boundary_without_production_promotion():
    assert evidence().status() == "EXPERIMENTAL_ELIGIBLE"


@pytest.mark.parametrize(
    "updates,expected",
    [
        ({"precision": 0.79, "recall": 0.79, "f1": 0.79}, "BELOW_80_PERCENT"),
        ({"f1": float("nan")}, "INSUFFICIENT_EVALUATION_DATA"),
        ({"f1": 0.9}, "INCONSISTENT_METRICS"),
        ({"independent": False}, "INSUFFICIENT_EVALUATION_DATA"),
        ({"fresh_holdout": False}, "INSUFFICIENT_EVALUATION_DATA"),
        ({"rights_review_passed": False}, "INSUFFICIENT_EVALUATION_DATA"),
        ({"leakage_review_passed": False}, "INSUFFICIENT_EVALUATION_DATA"),
        ({"labels_reviewed": False}, "INSUFFICIENT_EVALUATION_DATA"),
        ({"gpu_executed": False}, "GPU_TEST_PENDING"),
        ({"video_test_passed": False}, "FUNCTIONAL_TEST_PENDING"),
        ({"critical_blockers": ("license",)}, "COMPATIBILITY_BLOCKED"),
    ],
)
def test_experimental_gate_rejects_invalid_or_incomplete_evidence(updates, expected):
    assert evidence(**updates).status() == expected


def test_unqualified_configuration_never_executes_models():
    detector = Detector()
    service = UnifiedInferenceService({"phone": detector})
    frame = process(service, key())
    assert detector.calls == 0
    assert frame.status == "NOT_ANALYZED" and frame.uncertainty == 1
    assert frame.capabilities["person"] == "NOT_ANALYZED"


def test_qualified_phone_does_not_imply_person_absence_or_ownership():
    service = UnifiedInferenceService(
        {"phone": Detector()}, {"phone": evidence()}, experimental_enabled=True
    )
    frame = process(service, key())
    assert frame.status == "OBSERVED"
    assert frame.capabilities["phone"] == "OBSERVED"
    assert frame.capabilities["person"] == "NOT_ANALYZED"
    assert frame.objects[0].association.status == "UNKNOWN_OWNERSHIP"
    assert frame.pose is None


@pytest.mark.parametrize(
    "overrides", [{"authorized": False}, {"source": "screen_share"}, {"source": "microphone"}]
)
def test_unauthorized_or_non_camera_sources_rejected(overrides):
    with pytest.raises(PermissionError):
        process(UnifiedInferenceService(), key(), **overrides)


def test_frame_failure_is_unknown_and_does_not_stop_other_sessions():
    class Failing(Detector):
        def detect(self, rgb):
            raise RuntimeError("missing model")

    service = UnifiedInferenceService(
        {"phone": Failing()}, {"phone": evidence()}, experimental_enabled=True
    )
    assert process(service, key()).capabilities["phone"] == "UNCERTAIN"
    assert process(service, key()).status == "NOT_ANALYZED"


def test_session_backpressure_cleanup_and_replay():
    service = UnifiedInferenceService(maximum_sessions=1)
    session, segment = key(), uuid4()
    process(service, session, segment_id=segment)
    with pytest.raises(ValueError, match="replay"):
        process(service, session, segment_id=segment)
    with pytest.raises(RuntimeError, match="BACKPRESSURE"):
        process(service, key())
    service.close(session)
    process(service, key())


def test_tracker_is_class_aware_one_to_one_and_cleans_up_after_gap():
    tracker = ObjectTracker()
    rows = [
        {"label": "person", "box": [0.1, 0.1, 0.4, 0.5]},
        {"label": "phone", "box": [0.1, 0.1, 0.4, 0.5]},
    ]
    first = tracker.update(rows, 0)
    second = tracker.update(rows, 0.5)
    assert [r["track_id"] for r in first] == [r["track_id"] for r in second]
    assert first[0]["track_id"] != first[1]["track_id"]
    third = tracker.update(rows, 3)
    assert third[0]["track_id"] != first[0]["track_id"]
    with pytest.raises(ValueError):
        tracker.update(rows, 2)


def test_calibration_is_per_session_and_missing_face_clears_smoothing():
    first, second = OrientationState(), OrientationState()
    first.observe(np.array([0.0, 10.0, 0.0]), calibrate=True)
    assert second.observe(np.array([0.0, 40.0, 0.0]))[0] == "UNKNOWN"
    first.reset()
    assert first.baseline is None and len(first.history) == 0


def test_empty_or_blink_eye_cannot_manufacture_direction():
    assert pupil_position(np.zeros((20, 20), np.uint8), np.zeros((6, 2))) is None
