"""Hybrid RAG retriever combining optimized BM25 lexical search and calibrated dense vector search."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import TYPE_CHECKING, Any
from uuid import UUID

if TYPE_CHECKING:
    from neuroproctor.modules.demo_university.persistence import DatabaseManager

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.demo_university.models import DemoKnowledgeDoc
from neuroproctor.modules.gemini.client import GeminiClient
from neuroproctor.modules.rag.bm25 import BM25Hit, BM25Index
from neuroproctor.modules.rag.contracts import Citation, DocumentChunk, RAGQueryResult
from neuroproctor.modules.rag.query_optimizer import AnalyzedQuery, QueryOptimizer
from neuroproctor.modules.rag.vector_index import VectorIndex

logger = logging.getLogger("neuroproctor.rag")


def _allowed_scopes_for_role(user_role: str) -> set[str]:
    role = (user_role or "admin").lower()
    if role in ("university_admin", "admin", "exam_admin"):
        return {"public", "student", "invigilator", "admin"}
    if role in ("invigilator", "reviewer", "proctor"):
        return {"public", "student", "invigilator"}
    if role == "student":
        return {"public", "student"}
    return {"public"}


class HybridRAGRetriever:
    """Overall System-Based RAG combining BM25 + keyword expansion + typo tolerance + dense semantic retrieval."""

    def __init__(
        self,
        gemini_client: GeminiClient | None = None,
        dense_weight: float = 0.55,
        bm25_weight: float = 0.45,
    ) -> None:
        self.gemini_client = gemini_client or GeminiClient()
        self.dense_weight = dense_weight
        self.bm25_weight = bm25_weight
        self.bm25_index = BM25Index()
        self.vector_index = VectorIndex()
        self.query_optimizer = QueryOptimizer()
        self.indexed_docs_count = 0
        self._query_cache: dict[str, tuple[float, RAGQueryResult]] = {}
        self._embed_cache: dict[str, tuple[float, list[float]]] = {}
        self._cache_ttl: float = 300.0
        self._max_cache_entries: int = 256

    def clear_cache(self) -> None:
        """Clears query and embedding caches."""
        self._query_cache.clear()
        self._embed_cache.clear()

    def upsert_chunk(self, chunk: DocumentChunk) -> None:
        """Idempotently upsert a synchronized document chunk and invalidate query cache."""
        self.bm25_index.upsert_chunk(chunk)
        self.vector_index.add_chunks([chunk])
        self._query_cache.clear()

    @property
    def db(self) -> DatabaseManager:
        from neuroproctor.modules.demo_university.persistence import DatabaseManager
        return DatabaseManager.get_instance()

    def _register_chunk_vocab(self, chunks: list[DocumentChunk]) -> None:
        words: list[str] = []
        for c in chunks:
            words.extend(self.bm25_index.doc_freqs.keys())
            break
        if words:
            self.query_optimizer.register_vocabulary(words)

    def load_persisted_chunks(self, institution_id: UUID) -> int:
        """Loads chunks and precomputed embeddings directly from persistent database."""
        if self.db.has_rag_chunks(institution_id):
            persisted_chunks = self.db.load_rag_chunks(institution_id)
            if persisted_chunks:
                self.bm25_index.add_chunks(persisted_chunks)
                self.vector_index.add_chunks(persisted_chunks)
                self._register_chunk_vocab(persisted_chunks)
                unique_docs = {c.doc_id for c in persisted_chunks}
                self.indexed_docs_count = len(unique_docs)
                logger.info(
                    "Recovered %d RAG chunks (%d documents) from persistent database with embeddings.",
                    len(persisted_chunks),
                    len(unique_docs),
                )
                return len(persisted_chunks)
        return 0

    async def ingest_knowledge_docs(
        self,
        docs: list[DemoKnowledgeDoc],
        institution_id: UUID,
        force_reembed: bool = False,
    ) -> int:
        """Chunk, embed, and index knowledge documents with persistent caching."""
        if not force_reembed and self.db.has_rag_chunks(institution_id):
            loaded = self.load_persisted_chunks(institution_id)
            if loaded > 0:
                return loaded

        chunks: list[DocumentChunk] = []
        for doc in docs:
            raw_text = doc.content
            paras = [p.strip() for p in raw_text.split("\n\n") if p.strip()]
            if not paras:
                paras = [raw_text]

            for idx, para in enumerate(paras):
                chunks.append(
                    DocumentChunk(
                        doc_id=doc.doc_id,
                        chunk_index=idx,
                        title=doc.title,
                        category=doc.category,
                        scope=doc.scope,
                        institution_id=institution_id,
                        is_demo=doc.is_demo,
                        content=para,
                    )
                )

        async def _embed_single(c: DocumentChunk) -> None:
            try:
                c.embedding = await self.gemini_client.embed_content(
                    f"Title: {c.title}\nCategory: {c.category}\nContent: {c.content}"
                )
            except Exception as exc:
                logger.warning("Failed to embed chunk %s-%d: %s", c.doc_id, c.chunk_index, exc)

        await asyncio.gather(*[_embed_single(c) for c in chunks])
        self.db.save_rag_chunks(chunks)
        self.bm25_index.add_chunks(chunks)
        self.vector_index.add_chunks(chunks)
        self._register_chunk_vocab(chunks)
        self.indexed_docs_count += len(docs)
        return len(chunks)

    async def ingest_chunks(
        self,
        chunks: list[DocumentChunk],
        institution_id: UUID | None = None,
    ) -> int:
        """Directly embed and index a list of pre-built DocumentChunks."""
        async def _embed_single(c: DocumentChunk) -> None:
            if c.embedding is None:
                try:
                    c.embedding = await self.gemini_client.embed_content(
                        f"Title: {c.title}\nCategory: {c.category}\nContent: {c.content}"
                    )
                except Exception as exc:
                    logger.warning("Failed to embed chunk %s-%d: %s", c.doc_id, c.chunk_index, exc)

        await asyncio.gather(*[_embed_single(c) for c in chunks])
        self.bm25_index.add_chunks(chunks)
        self.vector_index.add_chunks(chunks)
        self._register_chunk_vocab(chunks)
        return len(chunks)

    async def ingest_examination_events(
        self,
        session: Any,
        events: list[Any],
        institution_id: UUID,
    ) -> int:
        """Indexes salient examination events as metadata-tagged RAG chunks."""
        chunks: list[DocumentChunk] = []
        for idx, ev in enumerate(events):
            if ev.severity in ("HIGH", "CRITICAL") or ev.category in ("face_verification", "phone_detected", "multiple_persons"):
                content = (
                    f"Examination Event [{ev.event_code}] in session {session.session_code} for student {session.student_name} "
                    f"({session.student_number}) taking {session.exam_title}. Category: {ev.category}. Severity: {ev.severity}. "
                    f"Confidence: {ev.confidence:.2f}. Description: {ev.description}."
                )
                chunk = DocumentChunk(
                    doc_id=ev.event_code,
                    chunk_index=idx,
                    title=f"Telemetry Event: {ev.category} ({session.session_code})",
                    category="ai_telemetry_event",
                    scope="invigilator",
                    institution_id=institution_id,
                    session_id=session.id,
                    session_code=session.session_code,
                    student_id=session.student_id,
                    student_number=session.student_number,
                    event_code=ev.event_code,
                    content=content,
                )
                chunk.embedding = await self.gemini_client.embed_content(content)
                chunks.append(chunk)

        if chunks:
            self.bm25_index.add_chunks(chunks)
            self.vector_index.add_chunks(chunks)
            self._register_chunk_vocab(chunks)
        return len(chunks)

    async def _get_cached_query_embedding(self, text: str) -> list[float]:
        """Return cached embedding vector for normalized query text to prevent redundant API calls."""
        now = time.monotonic()
        cached = self._embed_cache.get(text)
        if cached and (now - cached[0]) < self._cache_ttl:
            return cached[1]
        vec = await self.gemini_client.embed_content(text)
        if len(self._embed_cache) >= self._max_cache_entries:
            oldest_key = min(self._embed_cache, key=lambda k: self._embed_cache[k][0])
            self._embed_cache.pop(oldest_key, None)
        self._embed_cache[text] = (now, vec)
        return vec

    async def retrieve(
        self,
        query: str,
        institution_id: UUID | None,
        top_k: int = 5,
        user_role: str = "admin",
        session_code: str | None = None,
        student_id: UUID | None = None,
        analyzed_query: AnalyzedQuery | None = None,
        exclude_telemetry_events: bool = False,
    ) -> RAGQueryResult:
        """Execute optimized hybrid search (BM25 + expansion + typo tolerance + calibrated dense similarity)."""
        if institution_id is None:
            raise ApiError(
                "INSTITUTION_CONTEXT_REQUIRED",
                "MANDATORY_TENANT_ISOLATION: Trusted institution context is required for knowledge retrieval.",
                400,
            )

        if analyzed_query is None:
            analyzed_query = self.query_optimizer.analyze(query)

        cache_key = (
            f"{institution_id}:{user_role}:{top_k}:{int(exclude_telemetry_events)}:"
            f"{session_code or ''}:{student_id or ''}:{analyzed_query.corrected_query}"
        )
        now = time.monotonic()
        if cache_key in self._query_cache:
            ts, cached_result = self._query_cache[cache_key]
            if (now - ts) < self._cache_ttl:
                return cached_result

        allowed_scopes = _allowed_scopes_for_role(user_role)

        # Build enriched embedding text using typo-corrected query + key domain expansion hints
        expansion_preview = " ".join(
            sorted(analyzed_query.expanded_terms, key=lambda k: analyzed_query.expanded_terms[k], reverse=True)[:5]
        )
        embed_input = (
            f"{analyzed_query.corrected_query} {expansion_preview}".strip()
            if (analyzed_query.typo_corrections or expansion_preview)
            else query
        )

        # 1 & 2. Run BM25 lexical scoring alongside cached/live dense embedding lookup
        bm25_hits: list[BM25Hit] = self.bm25_index.search_with_signals(
            query=query,
            institution_id=institution_id,
            top_k=max(top_k * 3, 12),
            allowed_scopes=allowed_scopes,
            session_code=session_code,
            student_id=student_id,
            analyzed=analyzed_query,
        )
        query_vec = await self._get_cached_query_embedding(embed_input)
        dense_rows = self.vector_index.search_with_calibration(
            query_vector=query_vec,
            institution_id=institution_id,
            top_k=max(top_k * 3, 12),
            allowed_scopes=allowed_scopes,
            session_code=session_code,
            student_id=student_id,
        )

        # 3. Calibrated Hybrid Fusion (no score inflation when neither index matches)
        chunk_map: dict[UUID, DocumentChunk] = {}
        bm25_by_id: dict[UUID, BM25Hit] = {}
        dense_by_id: dict[UUID, float] = {}

        for hit in bm25_hits:
            if exclude_telemetry_events and hit.chunk.category in ("ai_telemetry_event", "session_lifecycle_record"):
                continue
            chunk_map[hit.chunk.id] = hit.chunk
            bm25_by_id[hit.chunk.id] = hit

        for chunk, cal_sim, _raw_sim in dense_rows:
            if exclude_telemetry_events and chunk.category in ("ai_telemetry_event", "session_lifecycle_record"):
                continue
            chunk_map[chunk.id] = chunk
            dense_by_id[chunk.id] = cal_sim

        fused: list[tuple[UUID, float, float, float, list[str]]] = []
        for cid, chunk in chunk_map.items():
            bm_hit = bm25_by_id.get(cid)
            lex_score = bm_hit.calibrated_score if bm_hit else 0.0
            sem_score = dense_by_id.get(cid, 0.0)
            matched_kw = bm_hit.matched_keywords if bm_hit else []

            # Require minimum lexical OR genuine above-floor semantic signal
            if lex_score <= 0.0 and sem_score < 0.20:
                continue

            # Reward agreement when BOTH lexical and semantic engines agree on the document
            agreement_bonus = 0.08 if (lex_score >= 0.25 and sem_score >= 0.22) else 0.0
            # Mild penalty for generic chunk if it had zero lexical match when core keywords exist
            score = (self.bm25_weight * lex_score) + (self.dense_weight * sem_score) + agreement_bonus
            if lex_score == 0.0 and analyzed_query.core_keywords:
                score *= 0.72

            score = min(1.0, round(score, 4))
            fused.append((cid, score, lex_score, sem_score, matched_kw))

        fused.sort(key=lambda item: (item[1], item[2], item[3]), reverse=True)
        top_hits = fused[:top_k]

        citations: list[Citation] = []
        context_parts: list[str] = []

        for cid, fused_score, lex_score, sem_score, matched_kw in top_hits:
            c = chunk_map[cid]
            citations.append(
                Citation(
                    doc_id=c.doc_id,
                    title=c.title,
                    category=c.category,
                    scope=c.scope,
                    chunk_index=c.chunk_index,
                    snippet=c.content[:240] + ("..." if len(c.content) > 240 else ""),
                    relevance_score=fused_score,
                    lexical_score=round(lex_score, 4),
                    semantic_score=round(sem_score, 4),
                    source_rag="system",
                    matched_keywords=matched_kw,
                    session_code=c.session_code,
                    event_code=c.event_code,
                    source_reference=(
                        f"{c.doc_id}#{c.chunk_index}" if not c.session_code else f"Session:{c.session_code}:{c.event_code}"
                    ),
                )
            )
            context_parts.append(f"[{c.doc_id}] {c.title} ({c.category}):\n{c.content}")

        max_rel = max((c.relevance_score for c in citations), default=0.0)
        result = RAGQueryResult(
            query=query,
            citations=citations,
            combined_context="\n\n".join(context_parts),
            dense_score_weight=self.dense_weight,
            bm25_score_weight=self.bm25_weight,
            core_keywords=analyzed_query.core_keywords,
            expanded_terms=list(analyzed_query.expanded_terms.keys())[:15],
            typo_corrections=analyzed_query.typo_corrections,
            max_relevance_score=max_rel,
        )

        if len(self._query_cache) >= self._max_cache_entries:
            oldest = min(self._query_cache, key=lambda k: self._query_cache[k][0])
            self._query_cache.pop(oldest, None)
        self._query_cache[cache_key] = (now, result)
        return result
