"""Exhaustive tests for Intelligent Alert Engine rules, corroboration, and suppression."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from neuroproctor.modules.alerts.engine import AlertEngine, AlertRulesConfig
from tests.alerts.fixtures import (
    SYNTHETIC_STUDENTS,
    make_corroborated_phone_lookdown_event,
    make_face_absent_event,
    make_high_confidence_phone_event,
    make_low_confidence_phone_event,
    make_multiple_faces_event,
    make_normal_writing_event,
    make_paper_detected_alone_event,
    make_screen_gaze_event,
    make_spoof_attempt_event,
    make_sustained_gaze_away_event,
)


@pytest.fixture
def engine() -> AlertEngine:
    return AlertEngine(AlertRulesConfig(cooldown_seconds=10.0))


def test_normal_writing_is_strictly_suppressed(engine: AlertEngine) -> None:
    student = SYNTHETIC_STUDENTS[0]
    event = make_normal_writing_event(student.student_id)

    decision = engine.evaluate_event(event)

    assert decision.should_alert is False
    assert decision.is_suppressed is True
    assert "writing" in decision.suppression_reason.lower() or "looking down" in decision.suppression_reason.lower()


def test_paper_detection_alone_never_triggers_alert(engine: AlertEngine) -> None:
    student = SYNTHETIC_STUDENTS[1]
    event = make_paper_detected_alone_event(student.student_id)

    decision = engine.evaluate_event(event)

    assert decision.should_alert is False
    assert decision.is_suppressed is True
    assert "paper" in decision.suppression_reason.lower()


def test_screen_to_paper_gaze_switching_is_suppressed(engine: AlertEngine) -> None:
    student = SYNTHETIC_STUDENTS[2]
    t0 = 1000.0

    # 1. Student looks at screen
    screen_event = make_screen_gaze_event(student.student_id)
    engine.evaluate_event(screen_event, current_time_monotonic=t0)

    # 2. Student looks down at desk to write
    write_event = make_normal_writing_event(student.student_id)
    dec1 = engine.evaluate_event(write_event, current_time_monotonic=t0 + 2.0)
    assert dec1.should_alert is False

    # 3. Student returns gaze to screen
    screen_event_2 = make_screen_gaze_event(student.student_id)
    dec2 = engine.evaluate_event(screen_event_2, current_time_monotonic=t0 + 5.0)
    assert dec2.should_alert is False


def test_low_confidence_phone_is_filtered(engine: AlertEngine) -> None:
    student = SYNTHETIC_STUDENTS[3]
    event = make_low_confidence_phone_event(student.student_id)

    decision = engine.evaluate_event(event)

    assert decision.should_alert is False
    assert decision.is_suppressed is True
    assert "low-confidence" in decision.suppression_reason.lower()


def test_high_confidence_phone_triggers_high_alert(engine: AlertEngine) -> None:
    student = SYNTHETIC_STUDENTS[4]
    event = make_high_confidence_phone_event(student.student_id)

    decision = engine.evaluate_event(event)

    assert decision.should_alert is True
    assert decision.alert_type == "PHONE_DETECTED"
    assert decision.severity == "HIGH"
    assert decision.is_corroborated is True
    assert "unauthorized" in decision.message.lower() or "device" in decision.message.lower()


def test_corroborated_looking_down_with_phone_elevates_alert(engine: AlertEngine) -> None:
    student = SYNTHETIC_STUDENTS[5]
    event = make_corroborated_phone_lookdown_event(student.student_id)

    decision = engine.evaluate_event(event)

    assert decision.should_alert is True
    assert decision.alert_type == "PHONE_DETECTED"
    assert decision.severity == "HIGH"
    assert decision.is_corroborated is True
    assert "looking downward with mobile device" in decision.message.lower()


def test_multiple_faces_triggers_alert(engine: AlertEngine) -> None:
    student = SYNTHETIC_STUDENTS[6]
    event = make_multiple_faces_event(student.student_id)

    decision = engine.evaluate_event(event)

    assert decision.should_alert is True
    assert decision.alert_type == "MULTIPLE_FACES"
    assert decision.severity in ("HIGH", "CRITICAL")
    assert decision.is_corroborated is True


def test_spoof_attempt_triggers_alert(engine: AlertEngine) -> None:
    student = SYNTHETIC_STUDENTS[7]
    event = make_spoof_attempt_event(student.student_id)

    decision = engine.evaluate_event(event)

    assert decision.should_alert is True
    assert decision.alert_type == "SPOOF_ATTEMPT"
    assert decision.severity in ("HIGH", "CRITICAL")
    assert "presentation attack" in decision.message.lower() or "spoof" in decision.message.lower()


def test_brief_face_absence_is_suppressed(engine: AlertEngine) -> None:
    student = SYNTHETIC_STUDENTS[8]
    t0 = 2000.0

    # 1. First absence frame at t0 (0 seconds elapsed)
    event1 = make_face_absent_event(student.student_id, duration_seconds=1.0)
    dec1 = engine.evaluate_event(event1, current_time_monotonic=t0)
    assert dec1.should_alert is False
    assert dec1.is_suppressed is True

    # 2. Still below 4s threshold (e.g. 2.5s elapsed)
    event2 = make_face_absent_event(student.student_id, duration_seconds=2.5)
    dec2 = engine.evaluate_event(event2, current_time_monotonic=t0 + 2.5)
    assert dec2.should_alert is False
    assert dec2.is_suppressed is True


def test_sustained_face_absence_triggers_escalated_severity(engine: AlertEngine) -> None:
    student = SYNTHETIC_STUDENTS[9]
    t0 = 3000.0

    # Initialize absence tracking at t0
    event_init = make_face_absent_event(student.student_id)
    engine.evaluate_event(event_init, current_time_monotonic=t0)

    # 1. Absence for 6 seconds -> LOW
    dec_low = engine.evaluate_event(event_init, current_time_monotonic=t0 + 6.0)
    assert dec_low.should_alert is True
    assert dec_low.severity == "LOW"

    # 2. Absence for 15 seconds -> MEDIUM
    dec_med = engine.evaluate_event(event_init, current_time_monotonic=t0 + 15.0)
    assert dec_med.should_alert is True
    assert dec_med.severity == "MEDIUM"

    # 3. Absence for 30 seconds -> HIGH
    dec_high = engine.evaluate_event(event_init, current_time_monotonic=t0 + 30.0)
    assert dec_high.should_alert is True
    assert dec_high.severity == "HIGH"


def test_sustained_gaze_away_triggers_medium_alert(engine: AlertEngine) -> None:
    student = SYNTHETIC_STUDENTS[0]
    event = make_sustained_gaze_away_event(student.student_id, duration_seconds=6.0)

    decision = engine.evaluate_event(event)

    assert decision.should_alert is True
    assert decision.alert_type == "UNUSUAL_GAZE"
    assert decision.severity == "MEDIUM"
    assert "sustained gaze away" in decision.message.lower()


def test_cooldown_deduplication(engine: AlertEngine) -> None:
    student = SYNTHETIC_STUDENTS[1]
    t0 = 4000.0

    event1 = make_high_confidence_phone_event(student.student_id)
    dec1 = engine.evaluate_event(event1, current_time_monotonic=t0)
    assert dec1.should_alert is True
    assert dec1.evidence_metadata["in_cooldown"] is False

    # Second event within cooldown window (e.g. 3s later)
    event2 = make_high_confidence_phone_event(student.student_id)
    dec2 = engine.evaluate_event(event2, current_time_monotonic=t0 + 3.0)
    assert dec2.should_alert is True
    assert dec2.evidence_metadata["in_cooldown"] is True
