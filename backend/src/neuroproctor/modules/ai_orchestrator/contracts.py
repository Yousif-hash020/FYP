"""Data contracts for the Central AI Orchestrator."""

from __future__ import annotations

from typing import Literal
from uuid import UUID
from pydantic import BaseModel, Field

from neuroproctor.modules.rag.contracts import Citation
from neuroproctor.modules.session_intelligence.contracts import EventCitation

IntentCategory = Literal[
    "SESSION_INTELLIGENCE",
    "ALERT_ANALYSIS",
    "SYSTEM_KNOWLEDGE",
    "REPORT_INTELLIGENCE",
    "TECHNICAL_SUPPORT",
    "OPERATIONAL_QUERY",
    "POLICY_QUERY",
    "UNAUTHORIZED_ATTEMPT",
]


class AIChatMessage(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str


class AIChatRequest(BaseModel):
    message: str
    conversation_history: list[AIChatMessage] = Field(default_factory=list)
    session_id: UUID | None = None
    session_code: str | None = None
    institution_id: UUID | None = None
    invigilator_id: UUID | None = None
    invigilator_ids: list[UUID] = Field(default_factory=list)
    student_id: UUID | None = None
    user_email: str | None = None
    user_id: str | None = None
    request_id: str | None = None
    scope: Literal["system_wide", "session_specific"] | None = None
    stream: bool = False
    context_hint: str | None = None


class AIChatResponse(BaseModel):
    answer: str
    intent: IntentCategory
    model_used: str
    routing_reason: str
    context_scope: Literal["system_wide", "session_specific"] = "system_wide"
    retrieval_mode: str | None = None
    citations: list[Citation] = Field(default_factory=list)
    event_citations: list[EventCitation] = Field(default_factory=list)
    session_code: str | None = None
    suggested_followups: list[str] = Field(default_factory=list)
    is_grounded: bool = True
    latency_ms: float = 0.0
    dual_rag_mode: str | None = None
    dual_rag_sources: list[str] = Field(default_factory=list)
