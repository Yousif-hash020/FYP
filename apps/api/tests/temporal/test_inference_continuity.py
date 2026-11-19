"""Real inference failures and reconnects must not confirm visual observations."""

from uuid import uuid4

import pytest

from neuroproctor.modules.observations.contracts import FrameObservation
from neuroproctor.modules.temporal.contracts import (
    TemporalMonitoringPolicy,
    TemporalRuleConfig,
    TemporalSignal,
)
from neuroproctor.modules.temporal.engine import TemporalRuleEngine
from tests.temporal.test_engine import ATTEMPT_ID, EXAM_ID, INSTITUTION_ID, make_frame


def evaluate(frames: list[FrameObservation]) -> list[TemporalSignal]:
    engine = TemporalRuleEngine(
        TemporalMonitoringPolicy(
            exam_id=EXAM_ID,
            gap_tolerance_seconds=2,
            rules=(
                TemporalRuleConfig(
                    rule_type="PHONE_DETECTED",
                    min_duration_seconds=1,
                    min_frame_count=2,
                    min_confidence=0.7,
                    cooldown_seconds=0,
                    severity="INFO",
                ),
            ),
        )
    )
    return engine.evaluate(
        institution_id=INSTITUTION_ID, attempt_id=ATTEMPT_ID, exam_id=EXAM_ID, frames=frames
    )


@pytest.mark.parametrize("status", ["NOT_ANALYZED", "UNCERTAIN"])
def test_failed_inference_cannot_confirm_phone(status: str) -> None:
    frames = [
        make_frame(t, phone=True).model_copy(
            update={
                "status": status,
                "uncertainty": 1.0,
            }
        )
        for t in (0, 1000, 2000)
    ]
    assert evaluate(frames) == []


def test_disconnected_frames_do_not_form_a_continuous_phone_run() -> None:
    assert evaluate([make_frame(0, phone=True), make_frame(3000, phone=True)]) == []


def test_reconnected_segment_does_not_inherit_previous_confirmation() -> None:
    assert (
        evaluate([make_frame(0, phone=True), make_frame(1000, phone=True, segment_id=uuid4())])
        == []
    )


def test_continuous_observed_phone_confirms() -> None:
    signals = evaluate([make_frame(0, phone=True), make_frame(1000, phone=True)])
    assert len(signals) == 1
    assert signals[0].rule_type == "PHONE_DETECTED"
    assert signals[0].requires_human_review


def test_disabled_phone_capability_cannot_emit_even_with_legacy_object_data() -> None:
    frames = [
        make_frame(t, phone=True).model_copy(
            update={
                "capabilities": {"phone": "NOT_ANALYZED", "person": "OBSERVED"},
            }
        )
        for t in (0, 1000)
    ]
    assert evaluate(frames) == []
