"""Data contracts for the 15-Point Invigilator Report Intelligence Engine."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID, uuid4
from pydantic import BaseModel, Field


class StudentInfoSection(BaseModel):
    student_id: UUID
    student_number: str
    full_name: str
    email: str
    department: str
    program: str
    institution: str


class ExamInfoSection(BaseModel):
    exam_id: UUID
    course_code: str
    exam_title: str
    scheduled_start: datetime
    scheduled_end: datetime
    duration_minutes: int
    invigilator_name: str


class BiometricVerificationSection(BaseModel):
    status: Literal["VERIFIED", "UNVERIFIED", "MISMATCH", "INCONCLUSIVE"]
    model: str = "ArcFace ResNet-50 (512-d)"
    mean_cosine_similarity: float
    verification_checks_count: int
    baseline_enrolled_at: str


class FacePresenceSection(BaseModel):
    tracking_rate_percent: float
    face_absent_incidents_count: int
    total_absent_duration_seconds: float
    max_single_absence_seconds: float


class MultiplePersonsSection(BaseModel):
    detected: bool
    incident_count: int
    timestamps: list[str] = Field(default_factory=list)
    confidence_levels: list[float] = Field(default_factory=list)


class PhoneDetectionSection(BaseModel):
    detected: bool
    incident_count: int
    timestamps: list[str] = Field(default_factory=list)
    max_confidence: float
    bounding_box_available: bool


class HeadPoseSection(BaseModel):
    model: str = "6DRepNet Continuous SO(3)"
    deviations_count: int
    mean_yaw_degrees: float
    mean_pitch_degrees: float
    max_yaw_deviation_degrees: float


class GazeMonitoringSection(BaseModel):
    model: str = "L2CS-Net 3D ResNet-50"
    screen_focus_percent: float
    diversions_count: int
    sustained_diversions_count: int


class AntiSpoofingSection(BaseModel):
    model: str = "Dual-Branch MobileNetV3 + MiniFASNet V2"
    status: Literal["PASSED", "ATTACK_FLAGGED", "SUSPICIOUS"]
    mean_liveness_score: float
    attack_incidents_count: int


class TimelineEntry(BaseModel):
    timecode: str
    event_code: str
    category: str
    severity: str
    confidence: float
    description: str


class EvidenceReference(BaseModel):
    event_code: str
    type: Literal["video_clip", "frame_snapshot", "biometric_trace"]
    url: str
    timecode: str


class FullInvigilatorReport(BaseModel):
    """Authoritative 15-Point Invigilator Examination Report."""

    report_id: UUID = Field(default_factory=uuid4)
    report_code: str
    session_id: UUID
    session_code: str
    generated_at: datetime
    is_demo: bool = True

    # 1. Student Information
    student_info: StudentInfoSection

    # 2. Examination Information
    exam_info: ExamInfoSection

    # 3. Identity Verification
    identity_verification: BiometricVerificationSection

    # 4. Face Presence
    face_presence: FacePresenceSection

    # 5. Multiple Person Detection
    multiple_person_detection: MultiplePersonsSection

    # 6. Phone Detection
    phone_detection: PhoneDetectionSection

    # 7. Head Pose Analysis
    head_pose_analysis: HeadPoseSection

    # 8. Gaze Monitoring
    gaze_monitoring: GazeMonitoringSection

    # 9. Anti-Spoofing Results
    anti_spoofing_results: AntiSpoofingSection

    # 10. Chronological Event Timeline
    chronological_timeline: list[TimelineEntry]

    # 11. Evidence References
    evidence_references: list[EvidenceReference]

    # 12. AI-Generated Summary
    ai_generated_summary: str
    overall_compliance_score: float

    # 13. Invigilator Notes
    invigilator_notes: str | None = None

    # 14. Human Review Status
    human_review_status: Literal["PENDING", "APPROVED", "FLAGGED", "DISMISSED", "ESCALATED"]

    # 15. Final Human Decision
    final_human_decision: str | None = None
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None


class SessionComparisonResult(BaseModel):
    session_codes: list[str]
    student_names: list[str]
    compliance_scores: list[float]
    critical_event_counts: list[int]
    phone_incident_counts: list[int]
    multiple_person_counts: list[int]
    similarity_score: float
    comparative_summary: str
