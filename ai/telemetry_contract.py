"""
NeuroProctor AI — Standardized Examination Telemetry Contract.
Normalized telemetry contract compatible with the Active AI Alerts Agent,
preserving backward compatibility with ProctoringUnifiedTelemetry.

Critical Integrity Rules:
- Normal behaviors: 'looking_down', 'writing_posture', and 'paper_detected'
  have requires_human_review = False and must NOT trigger suspicious alerts.
- Suspicious review-worthy behaviors: 'phone_detected', 'possible_spoof',
  'multiple_faces', 'face_missing', 'sustained_offscreen_gaze'
  flag requires_human_review = True when confirmed over temporal observation windows.
- Uncertain conditions emit 'uncertain_observation'.
"""

from dataclasses import dataclass, field, asdict
from typing import Optional, Dict, Any, List, Tuple
from uuid import uuid4
import time


# Authorized Event Types per Contract Specification
VALID_EVENT_TYPES = {
    "face_missing",
    "multiple_faces",
    "phone_detected",
    "possible_spoof",
    "sustained_offscreen_gaze",
    "writing_posture",
    "paper_detected",
    "looking_down",
    "uncertain_observation",
}

# Normal Behaviors that must NEVER automatically become suspicious alerts
BENIGN_EXAM_BEHAVIORS = {
    "writing_posture",
    "paper_detected",
    "looking_down",
}


@dataclass
class ExamObservationTelemetry:
    """
    Standardized Telemetry Event for the Active AI Alerts Agent.
    Represents an examination-aware observation emitted by the computer vision layer.
    """
    event_id: str                                    # Unique UUID string
    institution_id: Optional[str]                   # Multi-tenant institution identifier
    group_session_id: Optional[str]                 # Group examination session ID
    student_id: Optional[str]                       # Examinee student identifier
    event_type: str                                  # One of VALID_EVENT_TYPES
    observed_at: float                              # Epoch milliseconds timestamp
    confidence: float                               # [0.0, 1.0] confidence score
    signals: Dict[str, Any]                         # Raw model and sensor signals
    observation_window_seconds: float               # Temporal window duration used for evaluation
    model_name: str                                 # Primary model or fusion engine name
    model_version: str                              # Model release / pipeline version
    evidence_ref: Optional[str]                     # Identifier/path to evidence frame or crop
    requires_human_review: bool                     # Whether this observation requires invigilator triage

    def __post_init__(self):
        if self.event_type not in VALID_EVENT_TYPES:
            raise ValueError(f"Invalid event_type '{self.event_type}'. Must be one of {sorted(VALID_EVENT_TYPES)}")

        # Enforce Critical Rule: Benign examination behaviors must not automatically require human review
        if self.event_type in BENIGN_EXAM_BEHAVIORS:
            self.requires_human_review = False

        if not 0.0 <= self.confidence <= 1.0:
            self.confidence = max(0.0, min(1.0, float(self.confidence)))

    def to_dict(self) -> Dict[str, Any]:
        """Serializes telemetry event to JSON-compatible dictionary."""
        d = asdict(self)
        d["confidence"] = round(self.confidence, 4)
        d["observation_window_seconds"] = round(self.observation_window_seconds, 2)
        return d

    @classmethod
    def create(
        cls,
        event_type: str,
        confidence: float,
        signals: Dict[str, Any],
        student_id: Optional[str] = None,
        institution_id: Optional[str] = None,
        group_session_id: Optional[str] = None,
        observation_window_seconds: float = 1.0,
        model_name: str = "NeuroProctor-TemporalFusion",
        model_version: str = "2.0-phase2",
        evidence_ref: Optional[str] = None,
        requires_human_review: Optional[bool] = None,
    ) -> "ExamObservationTelemetry":
        """Factory method with automatic UUID, timestamp, and review determination."""
        if requires_human_review is None:
            # Benign behaviors are false; suspicious behaviors are true
            requires_human_review = (event_type not in BENIGN_EXAM_BEHAVIORS and event_type != "uncertain_observation")

        return cls(
            event_id=str(uuid4()),
            institution_id=institution_id,
            group_session_id=group_session_id,
            student_id=student_id,
            event_type=event_type,
            observed_at=time.time() * 1000.0,
            confidence=confidence,
            signals=signals,
            observation_window_seconds=observation_window_seconds,
            model_name=model_name,
            model_version=model_version,
            evidence_ref=evidence_ref,
            requires_human_review=requires_human_review,
        )
