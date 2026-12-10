"""BM25 Okapi lexical ranking with multi-field boosting, stemming, phrase, and expansion support."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from uuid import UUID

from neuroproctor.modules.rag.contracts import DocumentChunk, GLOBAL_SYSTEM_INSTITUTION_ID
from neuroproctor.modules.rag.query_optimizer import (
    AnalyzedQuery,
    QueryOptimizer,
    stem_token,
    tokenize_text,
)


def tokenize(text: str) -> list[str]:
    """Tokenize and normalize text into alphanumeric words."""
    return tokenize_text(text)


def calibrate_bm25_score(raw_score: float, core_coverage: float = 0.0) -> float:
    """Map unbounded BM25 scores into a calibrated [0.0, 1.0] lexical relevance confidence."""
    if raw_score <= 0.0:
        return 0.0
    saturated = raw_score / (raw_score + 3.2)
    return min(1.0, round(saturated * (0.60 + 0.40 * core_coverage), 4))


@dataclass
class BM25Hit:
    """Detailed BM25 retrieval hit with calibrated score and matched keyword diagnostics."""

    chunk: DocumentChunk
    raw_score: float
    calibrated_score: float
    matched_keywords: list[str]
    core_coverage: float


class BM25Index:
    """In-memory multi-field BM25 Okapi index over DocumentChunks."""

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.doc_count = 0
        self.avg_dl = 0.0
        self.doc_lengths: dict[UUID, int] = {}
        self.doc_term_freqs: dict[UUID, Counter[str]] = {}
        self.title_terms: dict[UUID, set[str]] = {}
        self.category_terms: dict[UUID, set[str]] = {}
        self.searchable_text: dict[UUID, str] = {}
        self.doc_freqs: Counter[str] = Counter()
        self.chunks_by_id: dict[UUID, DocumentChunk] = {}

    def _build_field_tokens(self, text: str) -> tuple[list[str], set[str]]:
        """Tokenize text while appending stems so inflections match cleanly."""
        raw = tokenize(text)
        enriched = list(raw)
        vocab = set(raw)
        for tok in raw:
            st = stem_token(tok)
            if st != tok:
                enriched.append(st)
                vocab.add(st)
        return enriched, vocab

    def add_chunks(self, chunks: list[DocumentChunk]) -> None:
        """Add document chunks to the weighted BM25 index."""
        for chunk in chunks:
            if chunk.id in self.chunks_by_id:
                continue
            body_tokens, _ = self._build_field_tokens(chunk.content)
            title_toks, title_set = self._build_field_tokens(chunk.title)
            cat_toks, cat_set = self._build_field_tokens(chunk.category.replace("_", " "))

            # Weight title and category terms lightly inside TF while retaining exact field sets
            tokens = body_tokens + title_toks * 2 + cat_toks
            dl = max(1, len(tokens))
            self.chunks_by_id[chunk.id] = chunk
            self.doc_lengths[chunk.id] = dl
            tf = Counter(tokens)
            self.doc_term_freqs[chunk.id] = tf
            self.title_terms[chunk.id] = title_set
            self.category_terms[chunk.id] = cat_set
            self.searchable_text[chunk.id] = f"{chunk.title} {chunk.category} {chunk.content}".lower()
            for term in tf:
                self.doc_freqs[term] += 1
            self.doc_count += 1

        total_len = sum(self.doc_lengths.values())
        self.avg_dl = (total_len / self.doc_count) if self.doc_count > 0 else 1.0

    def upsert_chunk(self, chunk: DocumentChunk) -> None:
        """Insert or replace a chunk deterministically without creating duplicate IDs or stale doc_freqs."""
        old_tf = self.doc_term_freqs.pop(chunk.id, None)
        if old_tf is not None:
            for term in old_tf:
                if self.doc_freqs.get(term, 0) <= 1:
                    self.doc_freqs.pop(term, None)
                else:
                    self.doc_freqs[term] -= 1
            self.doc_lengths.pop(chunk.id, None)
            self.chunks_by_id.pop(chunk.id, None)
            self.title_terms.pop(chunk.id, None)
            self.category_terms.pop(chunk.id, None)
            self.searchable_text.pop(chunk.id, None)
            self.doc_count = max(0, self.doc_count - 1)
        self.add_chunks([chunk])

    def _is_chunk_permitted(
        self,
        chunk: DocumentChunk,
        institution_id: UUID,
        allowed_scopes: set[str] | None,
        session_code: str | None,
        student_id: UUID | None,
    ) -> bool:
        """Enforce mandatory tenant, role scope, session, and student isolation."""
        is_own = chunk.institution_id == institution_id
        is_global = chunk.institution_id == GLOBAL_SYSTEM_INSTITUTION_ID or getattr(chunk, "is_global", False)
        if not (is_own or is_global):
            return False
        if allowed_scopes and chunk.scope not in allowed_scopes:
            return False
        if session_code and chunk.session_code and chunk.session_code != session_code:
            return False
        if student_id and chunk.student_id and chunk.student_id != student_id:
            return False
        return True

    def search_with_signals(
        self,
        query: str,
        institution_id: UUID,
        top_k: int = 10,
        allowed_scopes: set[str] | None = None,
        session_code: str | None = None,
        student_id: UUID | None = None,
        analyzed: AnalyzedQuery | None = None,
    ) -> list[BM25Hit]:
        """Score chunks using multi-field BM25, keyword coverage, phrase boost, and synonym expansion."""
        if institution_id is None:
            raise ValueError("MANDATORY_TENANT_ISOLATION: institution_id is required for BM25 retrieval.")
        if self.doc_count == 0:
            return []

        if analyzed is None:
            analyzed = QueryOptimizer(extra_vocab=self.doc_freqs.keys()).analyze(query)

        weighted_terms = analyzed.build_weighted_terms()
        if not weighted_terms:
            return []

        core_set = set(analyzed.core_keywords)
        scores: dict[UUID, float] = {}
        matched_by_doc: dict[UUID, set[str]] = {}
        core_hits_by_doc: dict[UUID, set[str]] = {}

        for term, weight in weighted_terms.items():
            df = self.doc_freqs.get(term, 0)
            if df == 0:
                continue
            idf = math.log(1.0 + (self.doc_count - df + 0.5) / (df + 0.5))

            for doc_id, tf_map in self.doc_term_freqs.items():
                if term not in tf_map:
                    continue
                chunk = self.chunks_by_id[doc_id]
                if not self._is_chunk_permitted(chunk, institution_id, allowed_scopes, session_code, student_id):
                    continue

                tf = tf_map[term]
                dl = self.doc_lengths[doc_id]
                numerator = tf * (self.k1 + 1.0)
                denominator = tf + self.k1 * (1.0 - self.b + self.b * (dl / self.avg_dl))
                field_mult = 1.0
                if term in self.title_terms[doc_id]:
                    field_mult *= 1.35
                if term in self.category_terms[doc_id]:
                    field_mult *= 1.15

                term_score = idf * (numerator / denominator) * weight * field_mult
                scores[doc_id] = scores.get(doc_id, 0.0) + term_score
                matched_by_doc.setdefault(doc_id, set()).add(term)
                if term in core_set or stem_token(term) in {stem_token(c) for c in core_set}:
                    core_hits_by_doc.setdefault(doc_id, set()).add(term)

        hits: list[BM25Hit] = []
        core_denom = max(1, len(core_set))
        for doc_id, raw_score in scores.items():
            chunk = self.chunks_by_id[doc_id]
            text_low = self.searchable_text[doc_id]
            # Exact phrase & multi-word coverage boost
            phrase_bonus = sum(1.8 for ph in analyzed.phrases if ph in text_low)
            core_cov = min(1.0, len(core_hits_by_doc.get(doc_id, set())) / core_denom)
            total_raw = raw_score + phrase_bonus + (1.25 * core_cov if len(core_set) > 1 and core_cov >= 0.5 else 0.0)
            calibrated = calibrate_bm25_score(total_raw, core_cov)
            hits.append(
                BM25Hit(
                    chunk=chunk,
                    raw_score=round(total_raw, 4),
                    calibrated_score=calibrated,
                    matched_keywords=sorted(matched_by_doc.get(doc_id, set()))[:10],
                    core_coverage=round(core_cov, 4),
                )
            )

        hits.sort(key=lambda h: (h.raw_score, h.core_coverage), reverse=True)
        return hits[:top_k]

    def search(
        self,
        query: str,
        institution_id: UUID,
        top_k: int = 10,
        allowed_scopes: set[str] | None = None,
        session_code: str | None = None,
        student_id: UUID | None = None,
        analyzed: AnalyzedQuery | None = None,
    ) -> list[tuple[DocumentChunk, float]]:
        """Score and rank chunks against query using enhanced BM25 with tenant and session isolation."""
        hits = self.search_with_signals(
            query=query,
            institution_id=institution_id,
            top_k=top_k,
            allowed_scopes=allowed_scopes,
            session_code=session_code,
            student_id=student_id,
            analyzed=analyzed,
        )
        return [(h.chunk, h.raw_score) for h in hits]
