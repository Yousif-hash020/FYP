"""Pydantic v2 schemas and contracts for SIS/LMS university integrations."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


class ProviderType(StrEnum):
    SANDBOX = "SANDBOX"
    CANVAS = "CANVAS"
    MOODLE = "MOODLE"
    LTI_1_3 = "LTI_1_3"
    GENERIC_REST = "GENERIC_REST"


class SyncEntityType(StrEnum):
    ROSTERS = "ROSTERS"
    STUDENTS = "STUDENTS"
    EXAMS = "EXAMS"
    ENROLLMENTS = "ENROLLMENTS"


class SyncStatus(StrEnum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    PARTIAL_SUCCESS = "PARTIAL_SUCCESS"
    FAILED = "FAILED"
    ROLLED_BACK = "ROLLED_BACK"


class ConflictResolutionStrategy(StrEnum):
    REJECT = "REJECT"
    OVERWRITE = "OVERWRITE"
    MANUAL_OVERRIDE = "MANUAL_OVERRIDE"
    SKIP = "SKIP"


class IntegrationConfigCreate(StrictModel):
    provider_type: ProviderType
    name: Annotated[str, Field(min_length=2, max_length=120)]
    base_url: Annotated[str, Field(min_length=8, max_length=500)]
    client_id: Annotated[str, Field(min_length=1, max_length=120)]
    client_secret: Annotated[str, Field(min_length=8, max_length=500)]
    is_active: bool = True
    grade_passback_enabled: bool = False
    sync_schedule_cron: Annotated[str, Field(max_length=64)] | None = None


class IntegrationConfigUpdate(StrictModel):
    name: Annotated[str, Field(min_length=2, max_length=120)] | None = None
    base_url: Annotated[str, Field(min_length=8, max_length=500)] | None = None
    client_id: Annotated[str, Field(min_length=1, max_length=120)] | None = None
    client_secret: Annotated[str, Field(min_length=8, max_length=500)] | None = None
    is_active: bool | None = None
    grade_passback_enabled: bool | None = None
    sync_schedule_cron: Annotated[str, Field(max_length=64)] | None = None


class IntegrationConfigView(StrictModel):
    id: UUID
    institution_id: UUID
    provider_type: ProviderType
    name: str
    base_url: str
    client_id: str
    is_active: bool
    grade_passback_enabled: bool
    sync_schedule_cron: str | None
    created_at: AwareDatetime
    updated_at: AwareDatetime


class ExternalPersonRecord(StrictModel):
    external_id: Annotated[str, Field(min_length=1, max_length=120)]
    display_name: Annotated[str, Field(min_length=1, max_length=120)]
    email: Annotated[str, Field(min_length=3, max_length=255)]
    reference: Annotated[str, Field(min_length=1, max_length=64)]
    role: Literal["student", "instructor", "proctor"] = "student"


class ExternalRosterRecord(StrictModel):
    external_course_id: Annotated[str, Field(min_length=1, max_length=120)]
    course_code: Annotated[str, Field(min_length=1, max_length=64)]
    course_name: Annotated[str, Field(min_length=1, max_length=120)]
    members: list[ExternalPersonRecord] = Field(default_factory=list)


class ExternalScheduleRecord(StrictModel):
    external_exam_id: Annotated[str, Field(min_length=1, max_length=120)]
    title: Annotated[str, Field(min_length=1, max_length=120)]
    course_code: Annotated[str, Field(min_length=1, max_length=64)]
    start_at: AwareDatetime
    end_at: AwareDatetime


class SyncConflict(StrictModel):
    conflict_id: UUID
    entity_type: SyncEntityType
    external_id: str
    conflict_type: str
    existing_value: str
    incoming_value: str
    resolved: bool = False
    resolution: ConflictResolutionStrategy | None = None


class TriggerSyncRequest(StrictModel):
    entity_types: list[SyncEntityType] = Field(
        default_factory=lambda: [SyncEntityType.ROSTERS, SyncEntityType.STUDENTS, SyncEntityType.EXAMS]
    )
    idempotency_key: UUID
    dry_run: bool = False
    conflict_strategy: ConflictResolutionStrategy = ConflictResolutionStrategy.SKIP


class SyncJobView(StrictModel):
    sync_id: UUID
    config_id: UUID
    institution_id: UUID
    provider_type: ProviderType
    status: SyncStatus
    entity_types: list[SyncEntityType]
    records_processed: int = 0
    records_succeeded: int = 0
    records_failed: int = 0
    conflicts: list[SyncConflict] = Field(default_factory=list)
    error_details: dict[str, Any] | None = None
    dry_run: bool = False
    initiated_by: UUID
    created_at: AwareDatetime
    completed_at: AwareDatetime | None = None


class ConflictResolutionRequest(StrictModel):
    resolutions: dict[str, ConflictResolutionStrategy]


class GradePassbackPreviewRequest(StrictModel):
    exam_id: UUID


class GradePassbackCandidate(StrictModel):
    student_id: UUID
    student_name: str
    student_reference: str
    attempt_status: str
    proctoring_verdict: str
    eligible_for_passback: bool
    disqualification_reason: str | None = None


class GradePassbackPreviewResponse(StrictModel):
    exam_id: UUID
    total_candidates: int
    eligible_count: int
    ineligible_count: int
    passback_allowed_by_policy: bool
    policy_notice: str
    candidates: list[GradePassbackCandidate]
