"""BM25 Okapi lexical ranking implementation."""

from __future__ import annotations

import math
import re
from collections import Counter
from uuid import UUID

from neuroproctor.modules.rag.contracts import DocumentChunk, GLOBAL_SYSTEM_INSTITUTION_ID


def tokenize(text: str) -> list[str]:
    """Tokenize and normalize text into alphanumeric words."""
    return re.findall(r"\b[a-zA-Z0-9_\-]{2,}\b", text.lower())


class BM25Index:
    """In-memory BM25 Okapi index over DocumentChunks."""

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.doc_count = 0
        self.avg_dl = 0.0
        self.doc_lengths: dict[UUID, int] = {}
        self.doc_term_freqs: dict[UUID, Counter[str]] = {}
        self.doc_freqs: Counter[str] = Counter()
        self.chunks_by_id: dict[UUID, DocumentChunk] = {}

    def add_chunks(self, chunks: list[DocumentChunk]) -> None:
        """Add document chunks to the BM25 index."""
        for chunk in chunks:
            if chunk.id in self.chunks_by_id:
                continue
            tokens = tokenize(chunk.content + " " + chunk.title)
            dl = len(tokens)
            self.chunks_by_id[chunk.id] = chunk
            self.doc_lengths[chunk.id] = dl
            tf = Counter(tokens)
            self.doc_term_freqs[chunk.id] = tf
            for term in tf:
                self.doc_freqs[term] += 1
            self.doc_count += 1

        total_len = sum(self.doc_lengths.values())
        self.avg_dl = (total_len / self.doc_count) if self.doc_count > 0 else 1.0

    def search(
        self,
        query: str,
        institution_id: UUID,
        top_k: int = 10,
        allowed_scopes: set[str] | None = None,
        session_code: str | None = None,
        student_id: UUID | None = None,
    ) -> list[tuple[DocumentChunk, float]]:
        """Score and rank chunks against query using BM25 with mandatory tenant isolation and session filtering."""
        if institution_id is None:
            raise ValueError("MANDATORY_TENANT_ISOLATION: institution_id is required for BM25 retrieval.")

        query_terms = tokenize(query)
        if not query_terms or self.doc_count == 0:
            return []

        scores: dict[UUID, float] = {}

        for term in query_terms:
            df = self.doc_freqs.get(term, 0)
            if df == 0:
                continue
            # Robertson-Spärck Jones IDF
            idf = math.log(1.0 + (self.doc_count - df + 0.5) / (df + 0.5))

            for doc_id, tf_map in self.doc_term_freqs.items():
                if term not in tf_map:
                    continue

                chunk = self.chunks_by_id[doc_id]
                # Mandatory metadata filtering: own institution or explicitly authorized global system docs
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

                tf = tf_map[term]
                dl = self.doc_lengths[doc_id]
                # BM25 term score
                numerator = tf * (self.k1 + 1.0)
                denominator = tf + self.k1 * (1.0 - self.b + self.b * (dl / self.avg_dl))
                term_score = idf * (numerator / denominator)
                scores[doc_id] = scores.get(doc_id, 0.0) + term_score

        sorted_docs = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
        return [(self.chunks_by_id[doc_id], round(score, 4)) for doc_id, score in sorted_docs]
