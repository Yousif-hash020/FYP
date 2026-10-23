"""Unit tests for the deterministic temporal sliding-window engine."""

from uuid import uuid4

import pytest

from neuroproctor.modules.observations.contracts import (
    BoundingBox,
    FrameObservation,
    HeadPoseObservation,
    ObjectObservation,
    PersonObservation,
    PhoneAssociation,
)
from neuroproctor.modules.temporal.contracts import (
    TemporalMonitoringPolicy,
    TemporalRuleConfig,
)
from neuroproctor.modules.temporal.engine import TemporalRuleEngine

DIGEST = "e" * 64
INSTITUTION_ID = uuid4()
ATTEMPT_ID = uuid4()
EXAM_ID = uuid4()
SEGMENT_ID = uuid4()


def make_frame(
    pts: int,
    *,
    person_count: int = 1,
    primary_present: bool = True,
    phone: bool = False,
    gaze: str = "FORWARD",
    yaw: float = 0.0,
    uncertainty: float = 0.05,
    segment_id=SEGMENT_ID,
) -> FrameObservation:
    persons: list[PersonObservation] = []
    if person_count > 0 and primary_present:
        persons.append(
            PersonObservation(
                track_id=1,
                bbox=BoundingBox(ymin=0.1, xmin=0.2, ymax=0.8, xmax=0.8),
                confidence=0.95,
                is_primary=True,
            )
        )
    for i in range(1, person_count):
        persons.append(
            PersonObservation(
                track_id=i + 1,
                bbox=BoundingBox(ymin=0.1, xmin=0.7, ymax=0.7, xmax=0.9),
                confidence=0.88,
                is_primary=False,
            )
        )

    objects: list[ObjectObservation] = []
    if phone:
        objects.append(
            ObjectObservation(
                label="phone",
                confidence=0.91,
                bbox=BoundingBox(ymin=0.6, xmin=0.6, ymax=0.8, xmax=0.8),
                association=PhoneAssociation(status="UNKNOWN_OWNERSHIP"),
            )
        )

    pose = HeadPoseObservation(
        yaw=yaw,
        pitch=0.0,
        roll=0.0,
        gaze=gaze,  # type: ignore[arg-type]
        confidence=0.92,
    )

    return FrameObservation(
        pts=pts,
        timebase_num=1,
        timebase_den=1000,
        frame_sha256=DIGEST,
        segment_id=segment_id,
        person_count=len(persons),
        persons=tuple(persons),
        objects=tuple(objects),
        pose=pose,
        uncertainty=uncertainty,
        status="OBSERVED",
    )


def test_empty_frames_returns_empty_signals() -> None:
    policy = TemporalMonitoringPolicy(exam_id=EXAM_ID)
    engine = TemporalRuleEngine(policy)
    signals = engine.evaluate(
        institution_id=INSTITUTION_ID,
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        frames=[],
    )
    assert signals == []


def test_chronology_sorting_and_deduplication() -> None:
    policy = TemporalMonitoringPolicy(exam_id=EXAM_ID)
    engine = TemporalRuleEngine(policy)

    # Out-of-order and duplicate PTS
    f1 = make_frame(1000)
    f2 = make_frame(1033)
    f2_dup = make_frame(1033)
    f3 = make_frame(1066)

    signals = engine.evaluate(
        institution_id=INSTITUTION_ID,
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        frames=[f3, f1, f2_dup, f2],
    )
    # Normal candidate frames should produce 0 violation signals
    assert signals == []


def test_stream_interruption_gap_detection() -> None:
    policy = TemporalMonitoringPolicy(exam_id=EXAM_ID, gap_tolerance_seconds=2.0)
    engine = TemporalRuleEngine(policy)

    # PTS gap from 1000ms to 4500ms (3.5s gap > 2.0s tolerance)
    f1 = make_frame(1000)
    f2 = make_frame(4500)

    signals = engine.evaluate(
        institution_id=INSTITUTION_ID,
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        frames=[f1, f2],
    )
    assert len(signals) == 1
    signal = signals[0]
    assert signal.rule_type == "STREAM_INTERRUPTION"
    assert signal.severity == "INFO"
    assert signal.duration_seconds == 3.5
    assert signal.requires_human_review is True
    assert "continuity interruption" in signal.explanation
    assert "does not constitute candidate misconduct" in signal.explanation


def test_multi_person_confirmation_window_and_single_frame_rejection() -> None:
    policy = TemporalMonitoringPolicy(
        exam_id=EXAM_ID,
        rules=(
            TemporalRuleConfig(
                rule_type="MULTIPLE_PERSONS",
                min_duration_seconds=1.0,
                min_frame_count=4,
                min_confidence=0.7,
                cooldown_seconds=10.0,
                severity="HIGH",
            ),
        ),
    )
    engine = TemporalRuleEngine(policy)

    # Case A: Single transient frame with 2 persons (glitch / passing person < 1.0s and < 4 frames)
    transient_frames = [
        make_frame(1000, person_count=1),
        make_frame(1033, person_count=2),  # transient
        make_frame(1066, person_count=1),
    ]
    signals = engine.evaluate(
        institution_id=INSTITUTION_ID,
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        frames=transient_frames,
    )
    assert len(signals) == 0, "Transient single frame must be filtered by confirmation window"

    # Case B: Sustained run of multiple persons (40 frames over 1.3s)
    sustained_frames = [make_frame(1000 + i * 33, person_count=2) for i in range(40)]
    signals = engine.evaluate(
        institution_id=INSTITUTION_ID,
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        frames=sustained_frames,
    )
    assert len(signals) == 1
    s = signals[0]
    assert s.rule_type == "MULTIPLE_PERSONS"
    assert s.severity == "HIGH"
    assert s.frame_count == 40
    assert s.requires_human_review is True
    assert "Multiple persons observed across 40 frames" in s.explanation


def test_candidate_absence_confirmation_window() -> None:
    policy = TemporalMonitoringPolicy(
        exam_id=EXAM_ID,
        rules=(
            TemporalRuleConfig(
                rule_type="CANDIDATE_ABSENT",
                min_duration_seconds=1.0,
                min_frame_count=5,
                min_confidence=0.7,
                cooldown_seconds=10.0,
                severity="HIGH",
            ),
        ),
    )
    engine = TemporalRuleEngine(policy)

    # 35 frames with 0 persons (candidate left the desk for 1.15s)
    absent_frames = [make_frame(1000 + i * 33, person_count=0) for i in range(35)]
    signals = engine.evaluate(
        institution_id=INSTITUTION_ID,
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        frames=absent_frames,
    )
    assert len(signals) == 1
    s = signals[0]
    assert s.rule_type == "CANDIDATE_ABSENT"
    assert s.requires_human_review is True
    assert "Candidate absence observed across 35 frames" in s.explanation


def test_sustained_gaze_away_and_brief_glance_rejection() -> None:
    policy = TemporalMonitoringPolicy(
        exam_id=EXAM_ID,
        rules=(
            TemporalRuleConfig(
                rule_type="SUSTAINED_GAZE_AWAY",
                min_duration_seconds=1.0,
                min_frame_count=5,
                min_confidence=0.65,
                cooldown_seconds=10.0,
                severity="MEDIUM",
            ),
        ),
    )
    engine = TemporalRuleEngine(policy)

    # Case A: Brief natural glance away (2 frames = 66ms, e.g. normal eye movement or blink)
    glance_frames = [
        make_frame(1000, gaze="FORWARD"),
        make_frame(1033, gaze="LOOKING_LEFT", yaw=-35.0),
        make_frame(1066, gaze="LOOKING_LEFT", yaw=-35.0),
        make_frame(1100, gaze="FORWARD"),
    ]
    signals = engine.evaluate(
        institution_id=INSTITUTION_ID,
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        frames=glance_frames,
    )
    assert len(signals) == 0, "Brief glance must not trigger sustained gaze away alert"

    # Case B: Sustained diverted gaze (35 frames = 1.15s)
    sustained_gaze = [
        make_frame(1000 + i * 33, gaze="LOOKING_LEFT", yaw=-40.0) for i in range(35)
    ]
    signals = engine.evaluate(
        institution_id=INSTITUTION_ID,
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        frames=sustained_gaze,
    )
    assert len(signals) == 1
    s = signals[0]
    assert s.rule_type == "SUSTAINED_GAZE_AWAY"
    assert s.severity == "MEDIUM"
    assert s.requires_human_review is True
    assert "Sustained diverted gaze (LOOKING_LEFT)" in s.explanation


def test_phone_detected_with_honest_unknown_ownership() -> None:
    policy = TemporalMonitoringPolicy(
        exam_id=EXAM_ID,
        rules=(
            TemporalRuleConfig(
                rule_type="PHONE_DETECTED",
                min_duration_seconds=0.5,
                min_frame_count=3,
                min_confidence=0.7,
                cooldown_seconds=10.0,
                severity="HIGH",
            ),
        ),
    )
    engine = TemporalRuleEngine(policy)

    # 20 frames with mobile phone detected in the background scene
    phone_frames = [make_frame(1000 + i * 33, phone=True) for i in range(20)]
    signals = engine.evaluate(
        institution_id=INSTITUTION_ID,
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        frames=phone_frames,
    )
    assert len(signals) == 1
    s = signals[0]
    assert s.rule_type == "PHONE_DETECTED"
    assert s.requires_human_review is True
    # Verify strict honest attribution: UNKNOWN_OWNERSHIP preserved in explanation
    assert "ownership: UNKNOWN_OWNERSHIP" in s.explanation
    assert "ownership unverified" in s.explanation


def test_alert_cooldown_suppression() -> None:
    policy = TemporalMonitoringPolicy(
        exam_id=EXAM_ID,
        rules=(
            TemporalRuleConfig(
                rule_type="MULTIPLE_PERSONS",
                min_duration_seconds=0.5,
                min_frame_count=4,
                min_confidence=0.7,
                cooldown_seconds=5.0,  # 5 second cooldown
                severity="HIGH",
            ),
        ),
    )
    engine = TemporalRuleEngine(policy)

    # Event 1: frames 1000 to 1600 (0.6s) -> ACTIVE
    run1 = [make_frame(1000 + i * 33, person_count=2) for i in range(20)]
    # Normal candidate period: 1660 to 2000
    normal = [make_frame(1700 + i * 33, person_count=1) for i in range(10)]
    # Event 2: frames 2100 to 2700 (within 5.0s cooldown of event 1) -> COOLDOWN_SUPPRESSED
    run2 = [make_frame(2100 + i * 33, person_count=2) for i in range(20)]

    all_frames = run1 + normal + run2
    signals = engine.evaluate(
        institution_id=INSTITUTION_ID,
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        frames=all_frames,
    )
    assert len(signals) == 2
    assert signals[0].status == "ACTIVE"
    assert signals[1].status == "COOLDOWN_SUPPRESSED"
