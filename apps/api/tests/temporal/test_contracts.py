"""Unit tests for temporal monitoring rules and signals contracts."""

from uuid import uuid4

import pytest
from pydantic import ValidationError

from neuroproctor.modules.temporal.contracts import (
    TemporalEvaluationRequest,
    TemporalEvaluationResult,
    TemporalMonitoringPolicy,
    TemporalRuleConfig,
    TemporalSignal,
    TemporalSignalQuery,
    TemporalSummaryView,
)


def test_rule_config_validation() -> None:
    # Valid rule config
    rule = TemporalRuleConfig(
        rule_type="MULTIPLE_PERSONS",
        min_duration_seconds=2.5,
        min_frame_count=5,
        min_confidence=0.8,
        cooldown_seconds=10.0,
        severity="HIGH",
    )
    assert rule.rule_type == "MULTIPLE_PERSONS"
    assert rule.min_duration_seconds == 2.5
    assert rule.min_frame_count == 5

    # Invalid duration (< 0.1)
    with pytest.raises(ValidationError):
        TemporalRuleConfig(rule_type="MULTIPLE_PERSONS", min_duration_seconds=0.0)

    # Invalid frame count (< 1)
    with pytest.raises(ValidationError):
        TemporalRuleConfig(rule_type="MULTIPLE_PERSONS", min_frame_count=0)

    # Invalid confidence (> 1.0)
    with pytest.raises(ValidationError):
        TemporalRuleConfig(rule_type="MULTIPLE_PERSONS", min_confidence=1.5)


def test_monitoring_policy_defaults_and_uniqueness() -> None:
    exam_id = uuid4()
    policy = TemporalMonitoringPolicy(exam_id=exam_id)
    assert policy.exam_id == exam_id
    assert policy.version == 1
    assert policy.gap_tolerance_seconds == 2.0
    assert len(policy.rules) == 5

    rule_types = {r.rule_type for r in policy.rules}
    assert rule_types == {
        "MULTIPLE_PERSONS",
        "CANDIDATE_ABSENT",
        "SUSTAINED_GAZE_AWAY",
        "PHONE_DETECTED",
        "STREAM_INTERRUPTION",
    }

    # Duplicate rule type is rejected
    with pytest.raises(ValidationError, match="Duplicate rule_type"):
        TemporalMonitoringPolicy(
            exam_id=exam_id,
            rules=(
                TemporalRuleConfig(rule_type="MULTIPLE_PERSONS"),
                TemporalRuleConfig(rule_type="MULTIPLE_PERSONS"),
            ),
        )


def test_temporal_signal_contract() -> None:
    signal = TemporalSignal(
        institution_id=uuid4(),
        attempt_id=uuid4(),
        exam_id=uuid4(),
        rule_type="PHONE_DETECTED",
        severity="HIGH",
        status="ACTIVE",
        start_pts=1000,
        end_pts=2500,
        duration_seconds=1.5,
        frame_count=45,
        confidence=0.92,
        explanation="Mobile phone observed across 45 frames (ownership: UNKNOWN_OWNERSHIP).",
        details={"ownership": "UNKNOWN_OWNERSHIP"},
    )
    assert signal.rule_type == "PHONE_DETECTED"
    assert signal.status == "ACTIVE"
    assert signal.requires_human_review is True
    assert signal.details["ownership"] == "UNKNOWN_OWNERSHIP"

    # Negative PTS is rejected
    with pytest.raises(ValidationError):
        TemporalSignal(
            institution_id=uuid4(),
            attempt_id=uuid4(),
            exam_id=uuid4(),
            rule_type="PHONE_DETECTED",
            severity="HIGH",
            start_pts=-10,
            end_pts=100,
            duration_seconds=1.0,
            frame_count=10,
            confidence=0.9,
            explanation="Test",
        )


def test_temporal_summary_view() -> None:
    attempt_id = uuid4()
    summary = TemporalSummaryView(
        attempt_id=attempt_id,
        total_signals=4,
        by_rule_type={"MULTIPLE_PERSONS": 2, "STREAM_INTERRUPTION": 2},
        by_severity={"HIGH": 2, "INFO": 2},
        stream_interruptions=2,
        max_gap_seconds=3.45,
    )
    assert summary.total_signals == 4
    assert summary.stream_interruptions == 2
    assert summary.max_gap_seconds == 3.45
