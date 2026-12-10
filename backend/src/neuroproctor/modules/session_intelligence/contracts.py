"""Data contracts for YouTube-style Session Intelligence & Video Understanding."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID
from pydantic import BaseModel, Field


class VideoSegmentSummary(BaseModel):
    segment_index: int
    start_seconds: float
    end_seconds: float
    start_timecode: str  # "00:12:30"
    end_timecode: str    # "00:13:00"
    event_ids: list[str] = Field(default_factory=list)
    event_categories: list[str] = Field(default_factory=list)
    visual_summary: str
    activity_level: Literal["NORMAL", "SUSPICIOUS", "ANOMALY", "INACTIVE"]


class EventCitation(BaseModel):
    event_code: str
    category: str
    severity: str
    timestamp_offset_seconds: float
    wall_clock_time: datetime
    timecode: str  # "00:14:22"
    confidence: float
    description: str
    evidence_frame_url: str | None = None
    video_segment_index: int


class SessionQARequest(BaseModel):
    session_id: UUID | None = None
    session_code: str | None = None
    question: str
    time_window_start: float | None = None
    time_window_end: float | None = None


class SessionQAResponse(BaseModel):
    session_code: str
    student_name: str
    exam_title: str
    question: str
    answer: str
    citations: list[EventCitation]
    video_timecodes: list[str]
    compliance_score: float
    human_review_status: str
    is_grounded: bool = True
    model_used: str
    relevance_score: float = 0.0
    has_relevant_evidence: bool = True
    system_citations: list[Any] = Field(default_factory=list)
    dual_rag_used: bool = False
    retrieval_mode: str | None = None
