"""Data contracts for the Universal Multi-LMS Architecture."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID, uuid4
from pydantic import BaseModel, Field

LMSProviderType = Literal["CANVAS", "MOODLE", "BLACKBOARD", "BRIGHTSPACE", "CUSTOM_LTI"]


class LMSConnectionConfig(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID
    provider: LMSProviderType
    display_name: str
    issuer_url: str
    client_id: str
    deployment_id: str | None = None
    auth_token_url: str | None = None
    keyset_url: str | None = None
    api_base_url: str
    api_token_preview: str | None = None
    is_active: bool = False
    is_demo_sandbox: bool = True
    last_sync_at: datetime | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class LMSUserMapping(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    internal_id: UUID
    institution_id: UUID
    lms_provider: LMSProviderType
    external_user_id: str  # Immutable institutional user ID from LMS (never email)
    external_issuer: str
    role: Literal["student", "instructor", "admin"]
    sync_status: Literal["SYNCHRONIZED", "PENDING", "FAILED"]
    last_synced_at: datetime = Field(default_factory=datetime.utcnow)


class LMSSyncSummary(BaseModel):
    provider: LMSProviderType
    status: Literal["SUCCESS", "PARTIAL", "FAILED"]
    synced_courses_count: int = 0
    synced_students_count: int = 0
    synced_enrollments_count: int = 0
    synced_exams_count: int = 0
    sync_duration_ms: float = 0.0
    sync_timestamp: datetime = Field(default_factory=datetime.utcnow)
    errors: list[str] = Field(default_factory=list)


class LTILaunchPayload(BaseModel):
    iss: str
    sub: str
    aud: str
    exp: int
    deployment_id: str
    target_link_uri: str
    roles: list[str] = Field(default_factory=list)
    custom_params: dict[str, Any] = Field(default_factory=dict)
