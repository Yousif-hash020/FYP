"""Typed Pydantic contracts for temporal proctoring behavior and versioned monitoring rules."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


def now() -> datetime:
    return datetime.now(UTC)


RuleType = Literal[
    "MULTIPLE_PERSONS",
    "CANDIDATE_ABSENT",
    "SUSTAINED_GAZE_AWAY",
    "PHONE_DETECTED",
    "STREAM_INTERRUPTION",
]

SignalSeverity = Literal["INFO", "LOW", "MEDIUM", "HIGH"]

SignalStatus = Literal["ACTIVE", "RESOLVED", "COOLDOWN_SUPPRESSED"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class TemporalRuleConfig(StrictModel):
    """Declarative specification for a single monitoring rule."""

    rule_type: RuleType
    enabled: bool = True
    min_duration_seconds: float = Field(default=2.0, ge=0.1, le=60.0)
    min_frame_count: int = Field(default=3, ge=1, le=300)
    min_confidence: float = Field(default=0.6, ge=0.0, le=1.0)
    cooldown_seconds: float = Field(default=10.0, ge=0.0, le=300.0)
    severity: SignalSeverity = "MEDIUM"


class TemporalMonitoringPolicy(StrictModel):
    """Exam-scoped versioned monitoring rule policy."""

    exam_id: UUID
    version: int = Field(default=1, ge=1)
    gap_tolerance_seconds: float = Field(default=2.0, ge=0.5, le=30.0)
    rules: tuple[TemporalRuleConfig, ...] = Field(
        default_factory=lambda: (
            TemporalRuleConfig(
                rule_type="MULTIPLE_PERSONS",
                min_duration_seconds=2.0,
                min_frame_count=5,
                min_confidence=0.7,
                cooldown_seconds=15.0,
                severity="HIGH",
            ),
            TemporalRuleConfig(
                rule_type="CANDIDATE_ABSENT",
                min_duration_seconds=3.0,
                min_frame_count=6,
                min_confidence=0.7,
                cooldown_seconds=20.0,
                severity="HIGH",
            ),
            TemporalRuleConfig(
                rule_type="SUSTAINED_GAZE_AWAY",
                min_duration_seconds=3.0,
                min_frame_count=8,
                min_confidence=0.65,
                cooldown_seconds=15.0,
                severity="MEDIUM",
            ),
            TemporalRuleConfig(
                rule_type="PHONE_DETECTED",
                min_duration_seconds=1.0,
                min_frame_count=3,
                min_confidence=0.75,
                cooldown_seconds=20.0,
                severity="HIGH",
            ),
            TemporalRuleConfig(
                rule_type="STREAM_INTERRUPTION",
                min_duration_seconds=2.0,
                min_frame_count=1,
                min_confidence=1.0,
                cooldown_seconds=10.0,
                severity="INFO",
            ),
        )
    )

    @field_validator("rules")
    @classmethod
    def unique_rule_types(
        cls, rules: tuple[TemporalRuleConfig, ...]
    ) -> tuple[TemporalRuleConfig, ...]:
        seen: set[str] = set()
        for r in rules:
            if r.rule_type in seen:
                raise ValueError(f"Duplicate rule_type: {r.rule_type}")
            seen.add(r.rule_type)
        return rules


class TemporalSignal(StrictModel):
    """Explainable, multi-frame proctoring review signal generated over a time window."""

    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID
    attempt_id: UUID
    exam_id: UUID
    rule_type: RuleType
    severity: SignalSeverity
    status: SignalStatus = "ACTIVE"
    start_pts: int = Field(ge=0)
    end_pts: int = Field(ge=0)
    duration_seconds: float = Field(ge=0.0)
    frame_count: int = Field(ge=1)
    confidence: float = Field(ge=0.0, le=1.0)
    explanation: str = Field(min_length=1, max_length=500)
    details: dict[str, Any] = Field(default_factory=dict)
    requires_human_review: bool = True
    created_at: datetime = Field(default_factory=now)


class TemporalEvaluationRequest(StrictModel):
    """Request to evaluate temporal rules over recorded observation frames."""

    start_pts: int | None = Field(default=None, ge=0)
    end_pts: int | None = Field(default=None, ge=0)


class TemporalEvaluationResult(StrictModel):
    """Outcome of temporal rule evaluation."""

    attempt_id: UUID
    frames_evaluated: int = Field(ge=0)
    signals_generated: int = Field(ge=0)
    signals: tuple[TemporalSignal, ...]


class TemporalSignalQuery(StrictModel):
    """Filter criteria for querying temporal signals."""

    rule_type: RuleType | None = None
    severity: SignalSeverity | None = None
    status: SignalStatus | None = None
    start_pts: int | None = Field(default=None, ge=0)
    end_pts: int | None = Field(default=None, ge=0)


class TemporalSummaryView(StrictModel):
    """Aggregated temporal metrics and signals summary for an attempt."""

    attempt_id: UUID
    total_signals: int = Field(ge=0)
    by_rule_type: dict[str, int] = Field(default_factory=dict)
    by_severity: dict[str, int] = Field(default_factory=dict)
    stream_interruptions: int = Field(ge=0)
    max_gap_seconds: float = Field(ge=0.0)
