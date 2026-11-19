"""Confirmed diagnostic intervals must close at the last observed timestamp."""

from uuid import uuid4

import numpy as np
import pytest

from neuroproctor_face import FacePipeline, SessionRef
from neuroproctor_face.temporal import TemporalState


@pytest.mark.parametrize("next_time", [2001, 100, 0])
def test_discontinuous_timestamp_closes_confirmed_interval_without_filling_gap(next_time):
    state = TemporalState(duration_ms=200, confirmations=3, maximum_gap_ms=1000)
    assert state.update("NO_FACE_VISIBLE", 0) == []
    assert state.update("NO_FACE_VISIBLE", 100) == []
    assert state.update("NO_FACE_VISIBLE", 200)[0]["phase"] == "START"
    events = state.update("NO_FACE_VISIBLE", next_time)
    assert len(events) == 1
    assert events[0]["phase"] == "END"
    assert events[0]["end_ms"] == 200
    assert events[0]["start_ms"] == 0
    assert events[0]["purpose"] == "HUMAN_REVIEW_ONLY"


def test_gap_without_confirmed_interval_does_not_invent_end():
    state = TemporalState(duration_ms=200, confirmations=3)
    assert state.update("NO_FACE_VISIBLE", 0) == []
    assert state.update(None, 2001) == []


def test_gap_followed_by_candidate_change_has_only_one_end():
    state = TemporalState(duration_ms=200, confirmations=3)
    for timestamp in [0, 100, 200]:
        state.update("NO_FACE_VISIBLE", timestamp)
    events = state.update("MULTIPLE_FACES_VISIBLE", 2001)
    assert len(events) == 1 and events[0]["kind"] == "NO_FACE_VISIBLE"
    assert state.count == 1 and not state.emitted


@pytest.mark.parametrize("maximum_gap", [250, 1000])
def test_pipeline_gap_returns_end_before_reset_and_preserves_session_isolation(maximum_gap):
    class EmptyDetector:
        model_id, device = "explicit-empty-unit-double", "cpu"

        def detect(self, frame):
            return []

    first = SessionRef(uuid4(), uuid4(), uuid4())
    second = SessionRef(first.institution_id, uuid4(), uuid4())
    pipeline = FacePipeline(
        EmptyDetector(),
        authorize=lambda key: key in {first, second},
        maximum_gap_ms=maximum_gap,
        emit_temporal=True,
    )
    frame = np.zeros((64, 64, 3), dtype=np.uint8)
    for timestamp in range(0, 1001, 100):
        result = pipeline.process_frame(frame, first, timestamp)
    assert result["observations"][0]["phase"] == "START"
    assert pipeline.process_frame(frame, second, 0)["observations"] == []
    ended = pipeline.process_frame(frame, first, 1001 + maximum_gap)["observations"]
    assert len(ended) == 1
    assert ended[0]["phase"] == "END" and ended[0]["end_ms"] == 1000
    assert ended[0]["start_ms"] == 0 and ended[0]["kind"] == "FACE_NOT_VISIBLE"
    assert pipeline.sessions[first].temporal["face"].count == 1
    assert pipeline.sessions[second].temporal["face"].count == 1
    assert not pipeline.process_frame(frame, first, 1101 + maximum_gap)["observations"]
    with pytest.raises(ValueError, match="Replayed"):
        pipeline.process_frame(frame, first, 100)
    pipeline.close()
