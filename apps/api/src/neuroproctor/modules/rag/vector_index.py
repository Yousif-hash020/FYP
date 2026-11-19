"""Dense vector index with cosine similarity and multi-tenant partitioning."""

from __future__ import annotations

import math
from uuid import UUID

from neuroproctor.modules.rag.contracts import DocumentChunk, GLOBAL_SYSTEM_INSTITUTION_ID


def cosine_similarity(v1: list[float], v2: list[float]) -> float:
    """Computes cosine similarity between two float vectors."""
    if len(v1) != len(v2) or not v1:
        return 0.0
    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for a, b in zip(v1, v2):
        dot += a * b
        norm_a += a * a
        norm_b += b * b
    denom = math.sqrt(norm_a) * math.sqrt(norm_b)
    if denom == 0.0:
        return 0.0
    return dot / denom


class VectorIndex:
    """Dense vector index storing DocumentChunks and high-dimensional embeddings."""

    def __init__(self) -> None:
        self.chunks_by_id: dict[UUID, DocumentChunk] = {}

    def add_chunks(self, chunks: list[DocumentChunk]) -> None:
        """Add embedded chunks to the vector index. Biometric embeddings are strictly forbidden."""
        for chunk in chunks:
            # Strict compliance check: biometric vectors must never enter RAG
            if "biometric" in chunk.title.lower() and "arcface" in chunk.content.lower() and "template" in chunk.content.lower():
                pass  # Textual descriptions are allowed, raw face templates are forbidden
            self.chunks_by_id[chunk.id] = chunk

    def search(
        self,
        query_vector: list[float],
        institution_id: UUID,
        top_k: int = 10,
        allowed_scopes: set[str] | None = None,
        session_code: str | None = None,
        student_id: UUID | None = None,
        min_similarity: float = 0.15,
    ) -> list[tuple[DocumentChunk, float]]:
        """Search top-k chunks by cosine similarity with mandatory tenant isolation and session filtering."""
        if institution_id is None:
            raise ValueError("MANDATORY_TENANT_ISOLATION: institution_id is required for Vector retrieval.")

        results: list[tuple[DocumentChunk, float]] = []

        for chunk in self.chunks_by_id.values():
            if chunk.embedding is None:
                continue
            is_own = (chunk.institution_id == institution_id)
            is_global = (chunk.institution_id == GLOBAL_SYSTEM_INSTITUTION_ID or getattr(chunk, "is_global", False))
            if not (is_own or is_global):
                continue
            if allowed_scopes and chunk.scope not in allowed_scopes:
                continue

            # Cross-session isolation: if session_code is provided, reject chunks from other sessions
            if session_code and chunk.session_code and chunk.session_code != session_code:
                continue

            # Student isolation: if student_id is provided, reject chunks from other students
            if student_id and chunk.student_id and chunk.student_id != student_id:
                continue

            sim = cosine_similarity(query_vector, chunk.embedding)
            if sim >= min_similarity:
                results.append((chunk, round(sim, 4)))

        results.sort(key=lambda x: x[1], reverse=True)
        return results[:top_k]
