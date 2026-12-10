"""Data contracts and schemas for the Hybrid RAG Knowledge System."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID, uuid4
from pydantic import BaseModel, Field


GLOBAL_SYSTEM_INSTITUTION_ID = UUID("00000000-0000-0000-0000-000000000000")


class DocumentChunk(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    doc_id: str
    chunk_index: int
    title: str
    category: str
    scope: Literal["public", "student", "invigilator", "admin"]
    institution_id: UUID
    is_global: bool = False
    is_demo: bool = True
    session_id: UUID | None = None
    session_code: str | None = None
    student_id: UUID | None = None
    student_number: str | None = None
    event_code: str | None = None
    content: str
    embedding: list[float] | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Citation(BaseModel):
    doc_id: str
    title: str
    category: str
    scope: str
    chunk_index: int
    snippet: str
    relevance_score: float
    lexical_score: float = 0.0
    semantic_score: float = 0.0
    source_rag: str = "system"
    matched_keywords: list[str] = Field(default_factory=list)
    session_code: str | None = None
    event_code: str | None = None
    source_reference: str | None = None


class RAGQueryResult(BaseModel):
    query: str
    citations: list[Citation]
    combined_context: str
    dense_score_weight: float
    bm25_score_weight: float
    core_keywords: list[str] = Field(default_factory=list)
    expanded_terms: list[str] = Field(default_factory=list)
    typo_corrections: dict[str, str] = Field(default_factory=dict)
    max_relevance_score: float = 0.0
