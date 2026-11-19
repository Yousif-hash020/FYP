"""Isolated, repeatable fixtures and synthetic telemetry scenarios for Phase 3 Active AI Alerts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from neuroproctor.modules.alerts.contracts import (
    AlertEvidence,
    AlertSeverity,
    AlertStatus,
    CreateManualAlertRequest,
    InvigilatorAlert,
    UnifiedTelemetryEvent,
)
from neuroproctor.modules.identity.models import UserSession


def now() -> datetime:
    return datetime.now(UTC)


# Fixed synthetic tenant and session identifiers
INSTITUTION_A = UUID("11111111-1111-1111-1111-111111111111")
INSTITUTION_B = UUID("22222222-2222-2222-2222-222222222222")

INVIGILATOR_A1_ID = UUID("aaaa0001-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
INVIGILATOR_A2_ID = UUID("aaaa0002-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
ADMIN_A_ID = UUID("aaaa0009-aaaa-aaaa-aaaa-aaaaaaaaaaaa")

EXAM_1_ID = UUID("ee000001-eeee-eeee-eeee-eeeeeeeeeeee")
EXAM_2_ID = UUID("ee000002-eeee-eeee-eeee-eeeeeeeeeeee")

SESSION_ACCEPTED_1_ID = UUID("55550001-5555-5555-5555-555555555551")
SESSION_ACCEPTED_2_ID = UUID("55550002-5555-5555-5555-555555555552")
SESSION_PENDING_ID = UUID("55550003-5555-5555-5555-555555555553")
SESSION_DECLINED_ID = UUID("55550004-5555-5555-5555-555555555554")
SESSION_REVOKED_ID = UUID("55550005-5555-5555-5555-555555555555")
SESSION_TENANT_B_ID = UUID("55550099-5555-5555-5555-555555555599")


@dataclass(frozen=True)
class SyntheticStudent:
    student_id: UUID
    full_name: str
    student_number: str
    email: str


# 10 Synthetic Students
SYNTHETIC_STUDENTS = [
    SyntheticStudent(
        student_id=UUID(f"00000000-0000-0000-0000-{i:012d}"),
        full_name=f"Synthetic Student {i}",
        student_number=f"STD-2026-{i:04d}",
        email=f"student{i}@university.edu",
    )
    for i in range(1, 11)
]


def make_user_session(
    subject: str = "invigilator_1",
    email: str = "invigilator1@university.edu",
    institution_id: UUID = INSTITUTION_A,
    role: str = "invigilator",
    display_name: str = "Primary Invigilator",
) -> UserSession:
    return UserSession(
        session_id=f"sess_{subject}_{uuid4().hex[:8]}",
        csrf_token="csrf_test_token_valid",
        issuer="https://auth.university.edu",
        subject=subject,
        display_name=display_name,
        email=email,
        institution_id=institution_id,
        role=role,
        authenticated_at=int(now().timestamp()),
        expires_at=int(now().timestamp()) + 3600,
    )


# =============================================================================
# Synthetic Telemetry Event Builders
# =============================================================================

def make_normal_writing_event(
    student_id: UUID,
    group_session_id: UUID = SESSION_ACCEPTED_1_ID,
    observed_at: datetime | None = None,
) -> UnifiedTelemetryEvent:
    """Normal behavior: Student looking down at physical answer sheet/desk to write."""
    return UnifiedTelemetryEvent(
        event_id=str(uuid4()),
        institution_id=INSTITUTION_A,
        group_session_id=group_session_id,
        student_id=student_id,
        event_type="NORMAL_GAZE",
        observed_at=observed_at or now(),
        confidence=0.88,
        signals={
            "face_detected": True,
            "face_count": 1,
            "person_count": 1,
            "additional_person_visible": False,
            "phone_detected": False,
            "head_pitch": -16.5,
            "gaze_pitch": -14.2,
            "gaze_direction": "LOOKING_DOWN",
            "is_gaze_on_screen": False,
            "is_writing": True,
            "paper_detected": True,
        },
        observation_window_seconds=2.0,
        requires_human_review=False,
    )


def make_paper_detected_alone_event(
    student_id: UUID,
    group_session_id: UUID = SESSION_ACCEPTED_1_ID,
) -> UnifiedTelemetryEvent:
    """Normal behavior: Desk paper detection alone must NEVER trigger an alert."""
    return UnifiedTelemetryEvent(
        event_id=str(uuid4()),
        institution_id=INSTITUTION_A,
        group_session_id=group_session_id,
        student_id=student_id,
        event_type="PAPER_DETECTED",
        observed_at=now(),
        confidence=0.92,
        signals={
            "face_detected": True,
            "face_count": 1,
            "person_count": 1,
            "paper_detected": True,
            "writing_surface_detected": True,
            "phone_detected": False,
            "additional_person_visible": False,
        },
        requires_human_review=False,
    )


def make_screen_gaze_event(
    student_id: UUID,
    group_session_id: UUID = SESSION_ACCEPTED_1_ID,
    observed_at: datetime | None = None,
) -> UnifiedTelemetryEvent:
    """Student looking at the screen."""
    return UnifiedTelemetryEvent(
        event_id=str(uuid4()),
        institution_id=INSTITUTION_A,
        group_session_id=group_session_id,
        student_id=student_id,
        event_type="NORMAL_SCREEN",
        observed_at=observed_at or now(),
        confidence=0.95,
        signals={
            "face_detected": True,
            "face_count": 1,
            "person_count": 1,
            "head_pitch": 0.0,
            "gaze_direction": "SCREEN",
            "is_gaze_on_screen": True,
            "phone_detected": False,
            "additional_person_visible": False,
        },
        requires_human_review=False,
    )


def make_low_confidence_phone_event(
    student_id: UUID,
    group_session_id: UUID = SESSION_ACCEPTED_1_ID,
) -> UnifiedTelemetryEvent:
    """Transient low-confidence detection that must be suppressed or held."""
    return UnifiedTelemetryEvent(
        event_id=str(uuid4()),
        institution_id=INSTITUTION_A,
        group_session_id=group_session_id,
        student_id=student_id,
        event_type="PHONE_DETECTED",
        observed_at=now(),
        confidence=0.42,
        signals={
            "face_detected": True,
            "face_count": 1,
            "phone_detected": True,
            "phone_confidence": 0.42,
            "phone_boxes": [[10, 20, 30, 40]],
        },
        requires_human_review=True,
    )


def make_high_confidence_phone_event(
    student_id: UUID,
    group_session_id: UUID = SESSION_ACCEPTED_1_ID,
    observed_at: datetime | None = None,
) -> UnifiedTelemetryEvent:
    """High-confidence phone detection."""
    return UnifiedTelemetryEvent(
        event_id=str(uuid4()),
        institution_id=INSTITUTION_A,
        group_session_id=group_session_id,
        student_id=student_id,
        event_type="PHONE_DETECTED",
        observed_at=observed_at or now(),
        confidence=0.91,
        signals={
            "face_detected": True,
            "face_count": 1,
            "phone_detected": True,
            "phone_confidence": 0.91,
            "phone_boxes": [[120, 150, 260, 320]],
        },
        evidence_ref="storage://evidence/frames/phone_frame_01.jpg",
        requires_human_review=True,
    )


def make_corroborated_phone_lookdown_event(
    student_id: UUID,
    group_session_id: UUID = SESSION_ACCEPTED_1_ID,
) -> UnifiedTelemetryEvent:
    """Multi-signal corroborated: Student looking downward with phone detected."""
    return UnifiedTelemetryEvent(
        event_id=str(uuid4()),
        institution_id=INSTITUTION_A,
        group_session_id=group_session_id,
        student_id=student_id,
        event_type="PHONE_DETECTED",
        observed_at=now(),
        confidence=0.74,
        signals={
            "face_detected": True,
            "face_count": 1,
            "head_pitch": -18.0,
            "gaze_direction": "LOOKING_DOWN",
            "is_gaze_on_screen": False,
            "phone_detected": True,
            "phone_confidence": 0.74,
            "phone_boxes": [[110, 130, 240, 300]],
        },
        evidence_ref="storage://evidence/frames/phone_lookdown_corroborated.jpg",
        requires_human_review=True,
    )


def make_multiple_faces_event(
    student_id: UUID,
    group_session_id: UUID = SESSION_ACCEPTED_1_ID,
) -> UnifiedTelemetryEvent:
    """Multiple individuals detected in view."""
    return UnifiedTelemetryEvent(
        event_id=str(uuid4()),
        institution_id=INSTITUTION_A,
        group_session_id=group_session_id,
        student_id=student_id,
        event_type="MULTIPLE_FACES",
        observed_at=now(),
        confidence=0.88,
        signals={
            "face_detected": True,
            "face_count": 2,
            "multiple_faces": True,
            "person_count": 2,
            "additional_person_visible": True,
        },
        evidence_ref="storage://evidence/frames/multi_face_01.jpg",
        requires_human_review=True,
    )


def make_spoof_attempt_event(
    student_id: UUID,
    group_session_id: UUID = SESSION_ACCEPTED_1_ID,
) -> UnifiedTelemetryEvent:
    """Presentation attack / anti-spoofing alert."""
    return UnifiedTelemetryEvent(
        event_id=str(uuid4()),
        institution_id=INSTITUTION_A,
        group_session_id=group_session_id,
        student_id=student_id,
        event_type="SPOOF_ATTEMPT",
        observed_at=now(),
        confidence=0.89,
        signals={
            "face_detected": True,
            "face_count": 1,
            "spoof_probability": 0.89,
            "liveness_score": 0.11,
            "is_bona_fide": False,
        },
        evidence_ref="storage://evidence/frames/spoof_01.jpg",
        requires_human_review=True,
    )


def make_face_absent_event(
    student_id: UUID,
    duration_seconds: float = 15.0,
    group_session_id: UUID = SESSION_ACCEPTED_1_ID,
) -> UnifiedTelemetryEvent:
    """Candidate absent from frame for specified duration."""
    return UnifiedTelemetryEvent(
        event_id=str(uuid4()),
        institution_id=INSTITUTION_A,
        group_session_id=group_session_id,
        student_id=student_id,
        event_type="FACE_ABSENT",
        observed_at=now(),
        confidence=0.98,
        signals={
            "face_detected": False,
            "face_count": 0,
            "person_count": 0,
            "is_absent": True,
        },
        observation_window_seconds=duration_seconds,
        evidence_ref="storage://evidence/frames/absence_01.jpg",
        requires_human_review=True,
    )


def make_sustained_gaze_away_event(
    student_id: UUID,
    duration_seconds: float = 6.0,
    group_session_id: UUID = SESSION_ACCEPTED_1_ID,
) -> UnifiedTelemetryEvent:
    """Sustained unusual gaze away from screen and paper."""
    return UnifiedTelemetryEvent(
        event_id=str(uuid4()),
        institution_id=INSTITUTION_A,
        group_session_id=group_session_id,
        student_id=student_id,
        event_type="UNUSUAL_GAZE",
        observed_at=now(),
        confidence=0.85,
        signals={
            "face_detected": True,
            "face_count": 1,
            "gaze_direction": "LOOKING_LEFT",
            "is_gaze_on_screen": False,
            "head_pitch": 0.0,
        },
        observation_window_seconds=duration_seconds,
        evidence_ref="storage://evidence/frames/gaze_away_01.jpg",
        requires_human_review=True,
    )
