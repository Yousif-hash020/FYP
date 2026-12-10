"""Pydantic schemas and contracts for Group Examination & Session Management."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID
from pydantic import BaseModel, Field


class CreateExamRequest(BaseModel):
    course_id: UUID
    title: str = Field(min_length=3, max_length=120)
    duration_minutes: int = Field(gt=0, le=480)
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    ruleset: dict[str, Any] = Field(default_factory=dict)


class ExamSummary(BaseModel):
    id: UUID
    course_id: UUID
    course_code: str
    title: str
    duration_minutes: int
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    status: str
    ruleset: dict[str, Any] = Field(default_factory=dict)


class CourseSummary(BaseModel):
    id: UUID
    code: str
    name: str
    department: str
    credits: int
    term: str


class StudentSummary(BaseModel):
    id: UUID
    student_number: str
    full_name: str
    email: str
    department: str
    program: str
    year_of_study: int
    biometric_enrolled: bool = True
    face_enrolled: bool = False


class EnrollStudentFaceRequest(BaseModel):
    image_base64: str = Field(description="JPEG or PNG photograph data URI or base64 string")


class EnrollStudentFaceResponse(BaseModel):
    status: str
    student_id: UUID
    student_number: str
    student_name: str
    face_quality: float
    embedding_dimensions: int = 512
    message: str


class StudentFaceProfileStatus(BaseModel):
    enrolled: bool
    student_id: UUID
    student_number: str
    student_name: str
    enrolled_at: str | None = None


class InvigilatorSummary(BaseModel):
    id: UUID
    staff_number: str
    full_name: str
    email: str
    department: str
    status: str  # ACTIVE, INVITED, DISABLED, etc.


class StudentConflictDetail(BaseModel):
    student_id: UUID
    student_name: str
    student_number: str
    conflicting_session_id: UUID
    conflicting_session_code: str
    conflicting_session_title: str
    conflict_start: datetime
    conflict_end: datetime


class InvigilatorConflictDetail(BaseModel):
    invigilator_id: UUID
    invigilator_name: str
    conflicting_session_id: UUID
    conflicting_session_code: str
    conflicting_session_title: str
    conflict_start: datetime
    conflict_end: datetime


class ConflictCheckRequest(BaseModel):
    scheduled_start: datetime
    scheduled_end: datetime
    student_ids: list[UUID] = Field(default_factory=list)
    invigilator_id: UUID | None = None
    exclude_session_id: UUID | None = None


class ConflictCheckResponse(BaseModel):
    has_conflicts: bool
    student_conflicts: list[StudentConflictDetail] = Field(default_factory=list)
    invigilator_conflict: InvigilatorConflictDetail | None = None


class CreateGroupSessionRequest(BaseModel):
    exam_id: UUID
    title: str = Field(min_length=3, max_length=120)
    primary_invigilator_id: UUID
    scheduled_start: datetime
    scheduled_end: datetime
    student_ids: list[UUID] = Field(min_length=1)
    timezone: str | None = "UTC"
    room_location: str | None = None


class CreateAndScheduleExamRequest(BaseModel):
    course_id: UUID
    title: str = Field(min_length=3, max_length=120)
    scheduled_start: datetime
    scheduled_end: datetime
    primary_invigilator_id: UUID
    student_ids: list[UUID] = Field(min_length=1)
    timezone: str = "UTC"
    room_location: str | None = None
    ruleset: dict[str, Any] = Field(default_factory=dict)


class UpdateGroupSessionScheduleRequest(BaseModel):
    scheduled_start: datetime
    scheduled_end: datetime
    room_location: str | None = None


class UpdateGroupSessionRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=120)
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    timezone: str | None = Field(default=None, max_length=64)
    room_location: str | None = Field(default=None, max_length=120)
    primary_invigilator_id: UUID | None = None
    student_ids: list[UUID] | None = None


class ParticipantDetail(BaseModel):
    id: UUID
    student_id: UUID
    student_name: str
    student_number: str
    attendance_status: str
    individual_monitoring_status: str
    join_time: datetime | None = None
    leave_time: datetime | None = None
    compliance_score: float = 1.0
    total_events: int = 0
    critical_events: int = 0


class AssignmentHistoryEntry(BaseModel):
    id: UUID
    group_session_id: UUID
    invigilator_id: UUID
    invigilator_name: str
    assigned_by: UUID | None = None
    assigned_at: datetime
    status: Literal["PENDING", "ACCEPTED", "DECLINED", "REVOKED", "EXPIRED"]
    responded_at: datetime | None = None
    decline_reason: str | None = None
    created_at: datetime


class GroupSessionResponse(BaseModel):
    id: UUID
    institution_id: UUID
    session_code: str
    title: str
    exam_id: UUID
    exam_title: str
    course_id: UUID
    course_code: str
    primary_invigilator_id: UUID
    primary_invigilator_name: str
    primary_invigilator_email: str | None = None
    scheduled_start: datetime
    scheduled_end: datetime
    duration_minutes: int
    actual_start: datetime | None = None
    actual_end: datetime | None = None
    actual_duration_seconds: float | None = None
    status: str  # SCHEDULED, IN_PROGRESS, COMPLETED, CANCELLED
    assignment_status: Literal["PENDING", "ACCEPTED", "DECLINED", "REVOKED", "EXPIRED"]
    decline_reason: str | None = None
    assigned_at: datetime | None = None
    responded_at: datetime | None = None
    acceptance_deadline: datetime | None = None
    room_location: str | None = None
    timezone: str | None = "UTC"
    participant_count: int = 0
    participants: list[ParticipantDetail] = Field(default_factory=list)
    history: list[AssignmentHistoryEntry] = Field(default_factory=list)
    created_at: datetime


class RespondAssignmentRequest(BaseModel):
    action: Literal["ACCEPT", "DECLINE"]
    decline_reason: str | None = None


class StartGroupSessionRequest(BaseModel):
    early_start_override: bool = False
    override_reason: str | None = None


class FinishGroupSessionRequest(BaseModel):
    summary_notes: str | None = None
    had_monitoring_coverage: bool | None = None


class ReassignGroupSessionRequest(BaseModel):
    new_invigilator_id: UUID
    reason: str | None = None


class CancelGroupSessionRequest(BaseModel):
    reason: str | None = None


class StudentAttendanceItem(BaseModel):
    attendance_id: UUID
    student_id: UUID
    student_name: str
    canonical_roll_number: str
    university_student_uuid: str | None = None
    attendance_status: Literal[
        "NOT_STARTED",
        "PENDING_VERIFICATION",
        "PRESENT",
        "ABSENT",
        "REVIEW_REQUIRED",
        "NOT_APPLICABLE",
    ]
    verification_method: str | None = None
    first_verified_at: datetime | None = None
    last_verified_at: datetime | None = None
    verification_confidence: float | None = None
    verification_observation_count: int = 0
    camera_source: str | None = None
    track_reference: str | None = None
    evidence_reference: str | None = None
    manually_reviewed_by: str | None = None
    manual_review_reason: str | None = None
    last_updated_at: datetime


class SessionAttendanceSummary(BaseModel):
    session_id: UUID
    session_code: str
    exam_title: str
    course_code: str
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    session_status: str
    invigilator_name: str | None = None
    batch: str | None = "SP23"
    program: str | None = "BCS"
    section: str | None = "C"
    total_registered: int = 0
    present_count: int = 0
    absent_count: int = 0
    pending_count: int = 0
    review_required_count: int = 0
    not_started_count: int = 0
    not_applicable_count: int = 0
    attendance_percentage: float = 0.0
    records: list[StudentAttendanceItem] = []


class ManualAttendanceReviewRequest(BaseModel):
    student_id: UUID
    new_status: Literal["PRESENT", "ABSENT", "REVIEW_REQUIRED"]
    reason: str = Field(..., min_length=3, description="Mandatory audit reason for manual attendance override")


