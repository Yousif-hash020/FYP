"""Hybrid RAG retriever combining BM25 keyword search and dense semantic vector search."""

from __future__ import annotations

import asyncio
import logging
from typing import Any
from uuid import UUID

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.demo_university.models import DemoKnowledgeDoc
from neuroproctor.modules.gemini.client import GeminiClient
from neuroproctor.modules.rag.bm25 import BM25Index
from neuroproctor.modules.rag.contracts import Citation, DocumentChunk, RAGQueryResult
from neuroproctor.modules.rag.vector_index import VectorIndex

logger = logging.getLogger("neuroproctor.rag")


class HybridRAGRetriever:
    """Enterprise Hybrid Retrieval Engine with BM25 + Dense Semantic Fusion."""

    def __init__(
        self,
        gemini_client: GeminiClient | None = None,
        dense_weight: float = 0.65,
        bm25_weight: float = 0.35,
    ) -> None:
        self.gemini_client = gemini_client or GeminiClient()
        self.dense_weight = dense_weight
        self.bm25_weight = bm25_weight
        self.bm25_index = BM25Index()
        self.vector_index = VectorIndex()
        self.indexed_docs_count = 0
        self._query_cache: dict[str, tuple[float, RAGQueryResult]] = {}
        self._cache_ttl: float = 300.0

    def clear_cache(self) -> None:
        """Clears retrieval cache."""
        self._query_cache.clear()

    @property
    def db(self):
        from neuroproctor.modules.demo_university.persistence import DatabaseManager
        return DatabaseManager.get_instance()

    def load_persisted_chunks(self, institution_id: UUID) -> int:
        """Loads chunks and precomputed embeddings directly from persistent database."""
        if self.db.has_rag_chunks(institution_id):
            persisted_chunks = self.db.load_rag_chunks(institution_id)
            if persisted_chunks:
                self.bm25_index.add_chunks(persisted_chunks)
                self.vector_index.add_chunks(persisted_chunks)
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
        # 1. Check if chunks already exist in database
        if not force_reembed and self.db.has_rag_chunks(institution_id):
            loaded = self.load_persisted_chunks(institution_id)
            if loaded > 0:
                return loaded

        # 2. Chunk documents
        chunks: list[DocumentChunk] = []
        for doc in docs:
            raw_text = doc.content
            paras = [p.strip() for p in raw_text.split("\n\n") if p.strip()]
            if not paras:
                paras = [raw_text]

            for idx, para in enumerate(paras):
                chunk = DocumentChunk(
                    doc_id=doc.doc_id,
                    chunk_index=idx,
                    title=doc.title,
                    category=doc.category,
                    scope=doc.scope,
                    institution_id=institution_id,
                    is_demo=doc.is_demo,
                    content=para,
                )
                chunks.append(chunk)

        # 3. Embed chunks in parallel
        async def _embed_single(c: DocumentChunk) -> None:
            try:
                c.embedding = await self.gemini_client.embed_content(
                    f"Title: {c.title}\nCategory: {c.category}\nContent: {c.content}"
                )
            except Exception as exc:
                logger.warning("Failed to embed chunk %s-%d: %s", c.doc_id, c.chunk_index, exc)

        await asyncio.gather(*[_embed_single(c) for c in chunks])

        # 4. Save chunks and embeddings to database
        self.db.save_rag_chunks(chunks)

        # 5. Populate in-memory indexes
        self.bm25_index.add_chunks(chunks)
        self.vector_index.add_chunks(chunks)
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
            # Only index noteworthy proctoring events or summary checkpoints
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
        return len(chunks)

    async def retrieve(
        self,
        query: str,
        institution_id: UUID | None,
        top_k: int = 5,
        user_role: str = "admin",
        session_code: str | None = None,
        student_id: UUID | None = None,
    ) -> RAGQueryResult:
        """Execute hybrid search combining BM25 and Dense Cosine scores with mandatory tenant isolation and caching."""
        if institution_id is None:
            raise ApiError(
                "INSTITUTION_CONTEXT_REQUIRED",
                "MANDATORY_TENANT_ISOLATION: Trusted institution context is required for knowledge retrieval.",
                400,
            )

        cache_key = f"{institution_id}:{user_role}:{session_code or ''}:{student_id or ''}:{query}"
        if cache_key in self._query_cache:
            ts, cached_result = self._query_cache[cache_key]
            if (asyncio.get_event_loop().time() - ts) < self._cache_ttl:
                return cached_result

        # Role to allowed scopes mapping
        if user_role in ("university_admin", "admin"):
            allowed_scopes = {"public", "student", "invigilator", "admin"}
        elif user_role in ("invigilator", "reviewer", "proctor"):
            allowed_scopes = {"public", "student", "invigilator"}
        elif user_role == "student":
            allowed_scopes = {"public", "student"}
        else:
            allowed_scopes = {"public"}

        # 1. BM25 Search with session and student scoping
        bm25_results = self.bm25_index.search(
            query=query,
            institution_id=institution_id,
            top_k=top_k * 2,
            allowed_scopes=allowed_scopes,
            session_code=session_code,
            student_id=student_id,
        )

        # 2. Dense Semantic Search with session and student scoping
        query_vec = await self.gemini_client.embed_content(query)
        dense_results = self.vector_index.search(
            query_vector=query_vec,
            institution_id=institution_id,
            top_k=top_k * 2,
            allowed_scopes=allowed_scopes,
            session_code=session_code,
            student_id=student_id,
        )

        # 3. Hybrid Normalization & Fusion
        combined_scores: dict[UUID, float] = {}
        chunk_map: dict[UUID, DocumentChunk] = {}

        # Max normalize BM25 scores
        max_bm25 = max((score for _, score in bm25_results), default=1.0) or 1.0
        for chunk, score in bm25_results:
            chunk_map[chunk.id] = chunk
            norm_score = score / max_bm25
            combined_scores[chunk.id] = combined_scores.get(chunk.id, 0.0) + (norm_score * self.bm25_weight)

        # Max normalize Dense scores
        max_dense = max((score for _, score in dense_results), default=1.0) or 1.0
        for chunk, score in dense_results:
            chunk_map[chunk.id] = chunk
            norm_score = max(0.0, score / max_dense)
            combined_scores[chunk.id] = combined_scores.get(chunk.id, 0.0) + (norm_score * self.dense_weight)

        sorted_chunks = sorted(combined_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]

        citations: list[Citation] = []
        context_parts: list[str] = []

        for chunk_id, fused_score in sorted_chunks:
            c = chunk_map[chunk_id]
            citations.append(
                Citation(
                    doc_id=c.doc_id,
                    title=c.title,
                    category=c.category,
                    scope=c.scope,
                    chunk_index=c.chunk_index,
                    snippet=c.content[:200] + ("..." if len(c.content) > 200 else ""),
                    relevance_score=round(fused_score, 4),
                    session_code=c.session_code,
                    event_code=c.event_code,
                    source_reference=f"{c.doc_id}#{c.chunk_index}" if not c.session_code else f"Session:{c.session_code}:{c.event_code}",
                )
            )
            context_parts.append(f"[{c.doc_id}] {c.title}:\n{c.content}")

        combined_context = "\n\n".join(context_parts)

        result = RAGQueryResult(
            query=query,
            citations=citations,
            combined_context=combined_context,
            dense_score_weight=self.dense_weight,
            bm25_score_weight=self.bm25_weight,
        )
        self._query_cache[cache_key] = (asyncio.get_event_loop().time(), result)
        return result
