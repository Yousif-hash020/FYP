from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SummaryGenerationMode(StrEnum):
    DETERMINISTIC_TEMPLATE = "DETERMINISTIC_TEMPLATE"
    MODEL_ASSISTED = "MODEL_ASSISTED"


class EvidenceCitation(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    source_domain: str = Field(min_length=1, max_length=64)
    record_id: str = Field(min_length=1, max_length=128)
    timestamp: datetime | None = None
    fact: str = Field(min_length=1, max_length=1024)


class SessionSummarySection(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    title: str = Field(min_length=1, max_length=128)
    content: str = Field(min_length=1, max_length=8192)
    citations: list[EvidenceCitation] = Field(default_factory=list)


class SessionSummaryView(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    attempt_id: UUID
    student_id: UUID
    exam_id: UUID
    generated_at: datetime
    generation_mode: SummaryGenerationMode
    cache_valid: bool
    cache_hash: str = Field(min_length=64, max_length=64)
    time_in_exam_seconds: float = Field(ge=0.0)
    connectivity_status: str = Field(min_length=1, max_length=64)
    continuity_gap_count: int = Field(ge=0)
    verification_status: str = Field(min_length=1, max_length=64)
    observed_incident_count: int = Field(ge=0)
    human_reviewed_incident_count: int = Field(ge=0)
    confirmed_anomaly_count: int = Field(ge=0)
    overturned_appeals_count: int = Field(ge=0)
    executive_summary: str = Field(min_length=1, max_length=4096)
    sections: list[SessionSummarySection] = Field(default_factory=list)
    unsupported_claims_rejected: int = Field(default=0, ge=0)
    distinction_disclaimer: str = Field(
        default=(
            "Session overview is generated strictly from authenticated system "
            "logs and events. AI observations represent unconfirmed candidate signals "
            "until reviewed by human invigilators."
        ),
        max_length=512,
    )


class GenerateSummaryRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    force_regenerate: bool = False
    preferred_mode: SummaryGenerationMode = SummaryGenerationMode.DETERMINISTIC_TEMPLATE


class QuestionAnsweringRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    question: str = Field(min_length=3, max_length=500)


class QuestionAnsweringResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    attempt_id: UUID
    question: str = Field(min_length=3, max_length=500)
    answer: str = Field(min_length=1, max_length=4096)
    is_supported: bool
    citations: list[EvidenceCitation] = Field(default_factory=list)
    unsupported_reason: str | None = Field(default=None, max_length=1024)
    confidence: float = Field(ge=0.0, le=1.0)
    answered_at: datetime
