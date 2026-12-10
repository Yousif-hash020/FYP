"""Mandatory Parallel Dual-RAG Pipeline Merging Overall System RAG and Session-Based RAG.

For every incoming user query:
1. Optimizes the query once (normalization, keyword extraction, typo correction, synonyms, context).
2. Queries Overall System RAG and Session-Based RAG in parallel (`asyncio.gather`).
3. Collects, normalizes, deduplicates, filters, and contextually reranks retrieved evidence.
4. Synthesizes an accurate, grounded response from combined context—never silently returning
   an out-of-context default when one RAG system holds the answer.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from neuroproctor.modules.gemini.client import GeminiClient
from neuroproctor.modules.gemini.router import ModelRouter
from neuroproctor.modules.rag.contracts import Citation, RAGQueryResult
from neuroproctor.modules.rag.hybrid_retriever import HybridRAGRetriever
from neuroproctor.modules.rag.query_optimizer import AnalyzedQuery, QueryOptimizer, tokenize_text
from neuroproctor.modules.session_intelligence.contracts import EventCitation, SessionQARequest, SessionQAResponse
from neuroproctor.modules.session_intelligence.engine import SessionIntelligenceEngine
from neuroproctor.modules.session_intelligence.session_hybrid import (
    SessionRetrievalResult,
    is_purely_conceptual_question,
)
from neuroproctor.modules.session_intelligence.session_qa_service import ExamSessionIntelligenceService

logger = logging.getLogger("neuroproctor.dual_rag")

_DENIED_STATUSES = frozenset({"CROSS_TENANT_DENIED", "ACCESS_DENIED"})
_EMPTY_DB_STATUSES = frozenset({"NO_DATA", "NOT_FOUND", "RECORD_NOT_FOUND", "OUT_OF_CONTEXT"})


@dataclass
class MergedEvidenceItem:
    """Normalized retrieval evidence item from either Overall System RAG or Session-Based RAG."""

    source_rag: str  # "system" | "session"
    item_id: str
    title: str
    content: str
    base_score: float
    rerank_score: float = 0.0
    matched_keywords: list[str] = field(default_factory=list)
    system_citation: Citation | None = None
    event_citation: EventCitation | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class DualRAGResult:
    """Complete merged result produced by executing both RAG systems."""

    answer: str
    mode: str  # "BOTH" | "SYSTEM_ONLY" | "SESSION_ONLY" | "SESSION_NOT_FOUND_WITH_SYSTEM" | "NEITHER" | "DENIED"
    analyzed_query: AnalyzedQuery
    retrieval_mode: str = "GENERAL_SYSTEM"
    system_citations: list[Citation] = field(default_factory=list)
    event_citations: list[EventCitation] = field(default_factory=list)
    reranked_items: list[MergedEvidenceItem] = field(default_factory=list)
    session_code: str | None = None
    student_name: str = "Unknown"
    exam_title: str = "Unknown"
    compliance_score: float = 0.0
    human_review_status: str = "INFORMATIONAL"
    video_timecodes: list[str] = field(default_factory=list)
    model_used: str = "dual_rag_pipeline"
    routing_reason: str = ""
    context_scope: str = "system_wide"
    is_grounded: bool = True
    suggested_followups: list[str] = field(default_factory=list)
    access_denied_status: str | None = None


def clean_response_text(text: str) -> str:
    """Strip internal index markers and messy markdown clutter from generated answers."""
    if not text:
        return ""
    cleaned = re.sub(r"\[(?:SESS-COUNTS|DB-SESS|DB-EV|SESS):[^\]]+\]", "", text)
    cleaned = re.sub(
        r"\s*\[(?:(?:DOC|SYNC|POL|ENG|ARC)-[A-Z0-9_-]+(?:#\d+)?|[a-f0-9]{6,12}|GS-[A-Z0-9_-]+)"
        r"(?:\s*,\s*(?:(?:DOC|SYNC|POL|ENG|ARC)-[A-Z0-9_-]+(?:#\d+)?|[a-f0-9]{6,12}|GS-[A-Z0-9_-]+))*\]",
        "",
        cleaned,
    )
    cleaned = re.sub(r"\[\s*,\s*\]", "", cleaned)
    cleaned = re.sub(r"[ \t]+([.,;:])", r"\1", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return "\n".join(line.rstrip() for line in cleaned.splitlines()).strip()


def _token_jaccard(text_a: str, text_b: str) -> float:
    sa = set(tokenize_text(text_a))
    sb = set(tokenize_text(text_b))
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


class DualRAGEngine:
    """Parallel Dual-RAG retriever, deduplicator, contextual reranker, and grounded synthesizer."""

    def __init__(
        self,
        system_rag: HybridRAGRetriever,
        session_engine: SessionIntelligenceEngine,
        exam_session_qa: ExamSessionIntelligenceService,
        gemini_client: GeminiClient | None = None,
        model_router: ModelRouter | None = None,
    ) -> None:
        self.system_rag = system_rag
        self.session_engine = session_engine
        self.exam_session_qa = exam_session_qa
        self.client = gemini_client or session_engine.client
        self.router = model_router or ModelRouter()
        self.optimizer = QueryOptimizer()

    def _sync_vocabulary(self) -> None:
        """Keep the shared QueryOptimizer vocabulary synced with indexed document terms."""
        if self.system_rag.bm25_index.doc_freqs:
            self.optimizer.register_vocabulary(self.system_rag.bm25_index.doc_freqs.keys())

    async def _run_session_retrieval(
        self,
        req: SessionQARequest,
        analyzed: AnalyzedQuery,
        institution_id: UUID,
        user_role: str,
        invigilator_id: UUID | None,
        invigilator_ids: list[UUID] | None,
        student_id: UUID | None,
        user_id: UUID | str | None,
        user_email: str | None,
    ) -> tuple[SessionQAResponse | None, SessionRetrievalResult]:
        """Run DB GroupSession intelligence and hybrid video-session retrieval safely."""
        db_task = asyncio.to_thread(
            self.exam_session_qa.answer_query,
            question=req.question,
            institution_id=institution_id,
            user_role=user_role,
            session_identifier=req.session_id or req.session_code,
            user_id=user_id or invigilator_id,
            user_email=user_email,
            invigilator_ids=invigilator_ids,
        )
        hybrid_task = asyncio.to_thread(
            self.session_engine.retrieve_evidence,
            req=req,
            analyzed=analyzed,
            user_role=user_role,
            invigilator_id=invigilator_id,
            invigilator_ids=invigilator_ids,
            student_id=student_id,
            institution_id=institution_id,
        )
        db_res, hybrid_res = await asyncio.gather(db_task, hybrid_task)
        return db_res, hybrid_res

    def _collect_candidates(
        self,
        sys_res: RAGQueryResult,
        db_res: SessionQAResponse | None,
        sess_res: SessionRetrievalResult,
        analyzed: AnalyzedQuery,
    ) -> tuple[list[MergedEvidenceItem], str | None]:
        """Normalize and filter raw hits from both RAG pipelines."""
        candidates: list[MergedEvidenceItem] = []

        # 1. Overall System RAG candidates (exclude raw events so Session RAG owns session evidence)
        for cit in sys_res.citations:
            if cit.relevance_score < 0.06 and not cit.matched_keywords:
                continue
            candidates.append(
                MergedEvidenceItem(
                    source_rag="system",
                    item_id=f"{cit.doc_id}#{cit.chunk_index}",
                    title=cit.title,
                    content=cit.snippet if len(cit.snippet) >= 180 else cit.snippet,
                    base_score=cit.relevance_score,
                    matched_keywords=list(cit.matched_keywords),
                    system_citation=cit,
                    metadata={"category": cit.category, "doc_id": cit.doc_id},
                )
            )
        # Preserve full chunk content when available from combined_context blocks
        full_blocks = _parse_system_context_blocks(sys_res.combined_context)
        for item in candidates:
            if item.source_rag == "system" and item.system_citation:
                doc_key = item.system_citation.doc_id
                if doc_key in full_blocks:
                    item.content = full_blocks[doc_key]

        # 2. Session-Based RAG — Structured DB GroupSession results (if relevant)
        explicit_not_found_msg: str | None = None
        db_has_valid_match = (
            db_res is not None
            and db_res.human_review_status not in _EMPTY_DB_STATUSES
            and db_res.human_review_status not in _DENIED_STATUSES
        )
        # Prevent non-explicit policy queries from being hijacked by scheduled-session attendance fallback
        is_conceptual_or_policy = is_purely_conceptual_question(analyzed) or (
            not analyzed.explicit_session_requested
            and any(w in analyzed.core_keywords for w in ("policy", "policies", "rule", "rules", "regulation", "regulations"))
        )
        if db_has_valid_match and db_res is not None and not is_conceptual_or_policy:
            db_score = max(db_res.relevance_score, 0.86 if analyzed.explicit_session_requested else 0.72)
            candidates.append(
                MergedEvidenceItem(
                    source_rag="session",
                    item_id=f"DB-SESS:{db_res.session_code}",
                    title=f"Group Session Record: {db_res.session_code} ({db_res.exam_title})",
                    content=db_res.answer,
                    base_score=db_score,
                    matched_keywords=list(analyzed.core_keywords),
                    metadata={"session_code": db_res.session_code, "is_db_summary": True, "db_res": db_res},
                )
            )
            for ev_cit in db_res.citations:
                candidates.append(
                    MergedEvidenceItem(
                        source_rag="session",
                        item_id=f"DB-EV:{ev_cit.event_code}",
                        title=f"Alert {ev_cit.event_code} ({ev_cit.category}, {ev_cit.severity})",
                        content=f"[{ev_cit.timecode}] {ev_cit.description} (confidence {ev_cit.confidence:.2f})",
                        base_score=0.75,
                        event_citation=ev_cit,
                        metadata={"session_code": db_res.session_code},
                    )
                )

        # 3. Session-Based RAG — Hybrid DemoSession/Telemetry/Video Timeline results
        if sess_res.status == "NOT_FOUND" and not db_has_valid_match:
            explicit_not_found_msg = sess_res.answer_hint or (
                f"Examination session '{sess_res.session_code}' was not found in authorized records."
            )
        elif sess_res.has_relevant_evidence:
            cit_by_code = {c.event_code: c for c in sess_res.citations}
            if sess_res.matched_events_summary:
                candidates.append(
                    MergedEvidenceItem(
                        source_rag="session",
                        item_id=f"SESS-COUNTS:{sess_res.session_code}",
                        title=f"Session Telemetry Summary: {sess_res.session_code} ({sess_res.student_name})",
                        content=sess_res.matched_events_summary,
                        base_score=max(sess_res.relevance_score, 0.82),
                        matched_keywords=list(analyzed.core_keywords),
                        metadata={"session_code": sess_res.session_code, "is_count_summary": True},
                    )
                )
            for snip in sess_res.matched_snippets:
                if snip["score"] < 0.22:
                    continue
                ev_cit = cit_by_code.get(snip["doc_id"])
                candidates.append(
                    MergedEvidenceItem(
                        source_rag="session",
                        item_id=f"SESS:{snip['doc_id']}",
                        title=snip["title"],
                        content=snip["content"],
                        base_score=snip["score"],
                        matched_keywords=snip.get("matched_keywords", []),
                        event_citation=ev_cit,
                        metadata={"session_code": snip.get("session_code"), "category": snip.get("category")},
                    )
                )

        return candidates, explicit_not_found_msg

    def _deduplicate_and_rerank(
        self,
        candidates: list[MergedEvidenceItem],
        analyzed: AnalyzedQuery,
        preferred_scope: str | None = None,
    ) -> list[MergedEvidenceItem]:
        """Remove near-duplicate snippets and rerank combining relevance, coverage, and authority."""
        if not candidates:
            return []

        conceptual = is_purely_conceptual_question(analyzed)
        core_set = set(analyzed.core_keywords)
        core_denom = max(1, len(core_set))

        scored: list[MergedEvidenceItem] = []
        for item in candidates:
            item_tokens = set(tokenize_text(f"{item.title} {item.content}"))
            coverage = len(item_tokens & core_set) / core_denom

            # Context-aware authority prior (soft bias, never hides strong hits from other RAG)
            authority_boost = 0.0
            if item.source_rag == "session":
                if analyzed.explicit_session_requested or analyzed.is_count_query:
                    authority_boost += 0.20
                elif analyzed.soft_session_affinity > analyzed.soft_system_affinity:
                    authority_boost += 0.12
                if preferred_scope == "session_specific" and not conceptual:
                    authority_boost += 0.06
                if conceptual:
                    authority_boost -= 0.18
            else:  # system
                if conceptual or analyzed.soft_system_affinity >= analyzed.soft_session_affinity:
                    authority_boost += 0.18
                if preferred_scope == "system_wide":
                    authority_boost += 0.05

            rerank = (0.58 * item.base_score) + (0.22 * coverage) + authority_boost
            item.rerank_score = round(max(0.0, min(1.25, rerank)), 4)
            if item.rerank_score >= 0.16:
                scored.append(item)

        scored.sort(key=lambda it: (it.rerank_score, it.base_score), reverse=True)

        # Deduplicate while preserving higher-ranked authoritative entries
        deduped: list[MergedEvidenceItem] = []
        seen_hashes: set[str] = set()
        for item in scored:
            norm_hash = hashlib.sha256(" ".join(tokenize_text(item.content)).encode()).hexdigest()
            if norm_hash in seen_hashes:
                continue
            if any(
                existing.item_id == item.item_id or _token_jaccard(existing.content, item.content) >= 0.78
                for existing in deduped
            ):
                continue
            seen_hashes.add(norm_hash)
            deduped.append(item)

        # Balance selection: up to 4 session items + up to 3 system items, max 6 combined
        final_items: list[MergedEvidenceItem] = []
        sess_count = 0
        sys_count = 0
        for item in deduped:
            if item.source_rag == "session" and sess_count < 4:
                final_items.append(item)
                sess_count += 1
            elif item.source_rag == "system" and sys_count < 3:
                final_items.append(item)
                sys_count += 1
            if len(final_items) >= 6:
                break

        return final_items

    async def execute(
        self,
        query: str,
        institution_id: UUID,
        user_role: str = "invigilator",
        conversation_history: list[Any] | None = None,
        session_id: UUID | None = None,
        session_code: str | None = None,
        invigilator_id: UUID | None = None,
        invigilator_ids: list[UUID] | None = None,
        student_id: UUID | None = None,
        user_id: UUID | str | None = None,
        user_email: str | None = None,
        request_id: str | None = None,
        preferred_scope: str | None = None,
        time_window_start: float | None = None,
        time_window_end: float | None = None,
    ) -> DualRAGResult:
        """Execute full parallel Dual-RAG retrieval, fusion, reranking, and LLM generation."""
        self._sync_vocabulary()
        analyzed = self.optimizer.analyze(
            query=query,
            conversation_history=conversation_history,
            explicit_session_code=session_code,
        )

        # For aggregate queries ("how many sessions have I completed"), ignore passive tab dropdown session_code
        if analyzed.is_aggregate_query and not analyzed.in_text_session_reference:
            effective_session_code = None
            eff_session_id = None
        else:
            effective_session_code = session_code or analyzed.session_reference
            eff_session_id = session_id

        qa_req = SessionQARequest(
            session_id=eff_session_id,
            session_code=(
                effective_session_code
                if (effective_session_code and (effective_session_code.startswith(("GS-", "SESS-")) or effective_session_code.isdigit()))
                else (None if analyzed.is_aggregate_query else session_code)
            ),
            question=query,
            time_window_start=time_window_start,
            time_window_end=time_window_end,
        )

        # Mandatory parallel execution of BOTH Overall System RAG and Session-Based RAG
        sys_res, (db_res, sess_res) = await asyncio.gather(
            self.system_rag.retrieve(
                query=query,
                institution_id=institution_id,
                top_k=5,
                user_role=user_role,
                analyzed_query=analyzed,
                exclude_telemetry_events=True,
            ),
            self._run_session_retrieval(
                req=qa_req,
                analyzed=analyzed,
                institution_id=institution_id,
                user_role=user_role,
                invigilator_id=invigilator_id,
                invigilator_ids=invigilator_ids,
                student_id=student_id,
                user_id=user_id,
                user_email=user_email,
            ),
        )

        overall_rag_status = f"FOUND({len(sys_res.citations)},max={sys_res.max_relevance_score:.2f})" if sys_res.citations else "NO_RELEVANT_DOCS"
        db_status = db_res.human_review_status if db_res else "NONE"
        sess_rag_status = f"{sess_res.status}(hits={len(sess_res.matched_snippets)},score={sess_res.relevance_score:.2f})"

        # Strict access-control enforcement (never bypass tenant or assignment isolation)
        for denied_candidate in (db_res, sess_res):
            if denied_candidate is not None and denied_candidate.human_review_status in _DENIED_STATUSES:
                ans = denied_candidate.answer if hasattr(denied_candidate, "answer") else denied_candidate.answer_hint
                logger.warning(
                    "DUAL_RAG_TRACE request_id=%s user_id=%s role=%s session=%s auth=%s retrieval_mode=%s db=%s sys=%s sess=%s llm=SKIPPED",
                    request_id or "-", user_id or invigilator_id or "-", user_role,
                    denied_candidate.session_code, denied_candidate.human_review_status,
                    analyzed.retrieval_mode, db_status, overall_rag_status, sess_rag_status,
                )
                return DualRAGResult(
                    answer=ans,
                    mode="DENIED",
                    analyzed_query=analyzed,
                    retrieval_mode=analyzed.retrieval_mode,
                    session_code=denied_candidate.session_code,
                    student_name="Restricted",
                    exam_title="Restricted",
                    human_review_status=denied_candidate.human_review_status,
                    model_used="security_guard",
                    routing_reason="Session/tenant access denied by authorization guard",
                    context_scope="session_specific",
                    is_grounded=True,
                    access_denied_status=denied_candidate.human_review_status,
                )

        candidates, session_not_found_msg = self._collect_candidates(sys_res, db_res, sess_res, analyzed)
        reranked = self._deduplicate_and_rerank(candidates, analyzed, preferred_scope=preferred_scope)

        sys_items = [it for it in reranked if it.source_rag == "system"]
        sess_items = [it for it in reranked if it.source_rag == "session"]

        sys_citations = [it.system_citation for it in sys_items if it.system_citation is not None]
        ev_citations = self._collect_event_citations(sess_items, sess_res)
        video_timecodes = [c.timecode for c in ev_citations]

        # Determine mode and scope cleanly
        if session_not_found_msg and sys_items:
            mode = "SESSION_NOT_FOUND_WITH_SYSTEM"
            context_scope = "session_specific"
        elif sys_items and sess_items:
            mode = "BOTH"
            context_scope = (
                "session_specific"
                if (analyzed.explicit_session_requested or analyzed.is_aggregate_query or sess_items[0].rerank_score >= sys_items[0].rerank_score)
                else "system_wide"
            )
        elif sess_items:
            mode = "SESSION_ONLY"
            context_scope = "session_specific"
        elif sys_items:
            mode = "SYSTEM_ONLY"
            context_scope = "system_wide"
        elif session_not_found_msg:
            mode = "NEITHER"
            context_scope = "session_specific"
        else:
            mode = "NEITHER"
            context_scope = preferred_scope or "system_wide"

        # Fast structured return ONLY when neither RAG found anything relevant (zero LLM hallucination)
        if mode == "NEITHER":
            unavailable_answer = (
                f"{session_not_found_msg} No matching system documentation was found for this question."
                if session_not_found_msg
                else (
                    "The requested information is not recorded in authorized examination session telemetry "
                    "and does not match available NeuroProctor system documentation. NeuroProctor refrains "
                    "from speculating or fabricating unverified facts."
                )
            )
            logger.info(
                "DUAL_RAG_TRACE request_id=%s user_id=%s role=%s session=%s auth=AUTHORIZED retrieval_mode=%s db=%s sys=%s sess=%s mode=%s llm=SKIPPED_NO_EVIDENCE",
                request_id or "-", user_id or invigilator_id or "-", user_role,
                effective_session_code or "-", analyzed.retrieval_mode, db_status, overall_rag_status, sess_rag_status, mode,
            )
            return DualRAGResult(
                answer=unavailable_answer,
                mode="NEITHER",
                analyzed_query=analyzed,
                retrieval_mode=analyzed.retrieval_mode,
                session_code=sess_res.session_code if session_not_found_msg else None,
                human_review_status="NOT_FOUND" if session_not_found_msg else "OUT_OF_CONTEXT",
                model_used="dual_rag_guard",
                routing_reason="Both RAGs executed in parallel; neither held relevant evidence above threshold",
                context_scope=context_scope,
                is_grounded=True,
                suggested_followups=[
                    "What are the active AI models in NeuroProctor?",
                    "Show my complete session statistics",
                    "Show system proctoring rules",
                ],
            )

        # Build deterministic grounded fallback directly from the merged reranked evidence
        synthesized_fallback = self._synthesize_from_evidence(
            query=query,
            reranked=reranked,
            sys_items=sys_items,
            sess_items=sess_items,
            session_not_found_msg=session_not_found_msg,
        )

        # Use crisp structured DB result directly for pure aggregate analytics, attendance tables,
        # and individual session records when user didn't also ask for system/policy explanation
        db_only_item = next(
            (it for it in sess_items if it.metadata.get("is_db_summary")),
            None,
        )
        asks_system_context = any(
            k in analyzed.corrected_query
            for k in ("how does", "what is", "protocol", "policy", "rules", "arcface", "yolo", "explain", "threshold")
        )
        if (
            db_only_item is not None
            and not session_not_found_msg
            and not asks_system_context
            and (
                analyzed.is_aggregate_query
                or db_only_item.metadata["db_res"].human_review_status in ("ATTENDANCE_VERIFIED", "AGGREGATE_ANALYTICS")
                or any(k in analyzed.corrected_query for k in ("alert", "alerts", "incident", "incidents", "phone", "mismatch", "spoof", "warning"))
                or (not sys_items)
                or sys_res.max_relevance_score < 0.65
            )
        ):
            db_obj: SessionQAResponse = db_only_item.metadata["db_res"]
            logger.info(
                "DUAL_RAG_TRACE request_id=%s user_id=%s role=%s session=%s auth=AUTHORIZED retrieval_mode=%s db=%s sys=%s sess=%s mode=%s llm=DIRECT_STRUCTURED_DB",
                request_id or "-", user_id or invigilator_id or "-", user_role,
                db_obj.session_code, db_obj.retrieval_mode or analyzed.retrieval_mode,
                db_status, overall_rag_status, sess_rag_status, mode,
            )
            return DualRAGResult(
                answer=clean_response_text(db_obj.answer),
                mode=mode,
                analyzed_query=analyzed,
                retrieval_mode=db_obj.retrieval_mode or analyzed.retrieval_mode,
                system_citations=sys_citations if asks_system_context else [],
                event_citations=ev_citations,
                reranked_items=reranked,
                session_code=None if db_obj.session_code == "AGGREGATE" else db_obj.session_code,
                student_name=db_obj.student_name,
                exam_title=db_obj.exam_title,
                compliance_score=db_obj.compliance_score,
                human_review_status=db_obj.human_review_status,
                video_timecodes=video_timecodes,
                model_used=db_obj.model_used,
                routing_reason=f"Parallel Dual-RAG ({mode}); authoritative structured database result selected",
                context_scope=context_scope,
                is_grounded=True,
                suggested_followups=self._default_followups(mode),
            )

        # Synthesize combined answer via Gemini LLM with grounded fallback protection
        prompt, system_inst = self._build_combined_prompt(
            query=query,
            reranked=reranked,
            analyzed=analyzed,
            conversation_history=conversation_history,
            session_not_found_msg=session_not_found_msg,
        )
        selected_model, _ = self.router.select_model(prompt)
        gen_res = await self.client.generate_content(
            prompt=prompt,
            system_instruction=system_inst,
            model=selected_model,
            temperature=0.15,
            max_output_tokens=1024,
            grounding_data={"synthesized_answer": synthesized_fallback},
        )
        llm_status = "GROUNDED_FALLBACK" if gen_res.get("is_mock") else ("CACHED" if gen_res.get("cached") else "LIVE")
        raw_answer = (gen_res.get("text") or "").strip() or synthesized_fallback
        final_answer = clean_response_text(raw_answer)

        eff_session_code = (
            sess_res.session_code
            if (sess_items or session_not_found_msg)
            else None
        )
        if eff_session_code == "AGGREGATE":
            eff_session_code = None

        logger.info(
            "DUAL_RAG_TRACE request_id=%s user_id=%s role=%s session=%s auth=AUTHORIZED retrieval_mode=%s db=%s sys=%s sess=%s mode=%s llm=%s(%s)",
            request_id or "-", user_id or invigilator_id or "-", user_role,
            eff_session_code or "-", analyzed.retrieval_mode, db_status,
            overall_rag_status, sess_rag_status, mode, llm_status, gen_res.get("model", selected_model),
        )
        return DualRAGResult(
            answer=final_answer,
            mode=mode,
            analyzed_query=analyzed,
            retrieval_mode=analyzed.retrieval_mode,
            system_citations=sys_citations,
            event_citations=ev_citations,
            reranked_items=reranked,
            session_code=eff_session_code,
            student_name=sess_res.student_name if (sess_items or session_not_found_msg) else "System Knowledge",
            exam_title=sess_res.exam_title if (sess_items or session_not_found_msg) else "NeuroProctor Platform",
            compliance_score=sess_res.compliance_score if sess_items else 1.0,
            human_review_status=(
                "NOT_FOUND"
                if session_not_found_msg
                else (sess_res.human_review_status if sess_items else "SYSTEM_KNOWLEDGE_GROUNDED")
            ),
            video_timecodes=video_timecodes,
            model_used=gen_res.get("model", selected_model),
            routing_reason=f"Parallel Dual-RAG ({mode}) with hybrid keyword/BM25/vector reranking",
            context_scope=context_scope,
            is_grounded=True,
            suggested_followups=self._default_followups(mode),
        )

    @staticmethod
    def _collect_event_citations(
        sess_items: list[MergedEvidenceItem],
        sess_res: SessionRetrievalResult,
    ) -> list[EventCitation]:
        collected: list[EventCitation] = []
        seen: set[str] = set()
        for it in sess_items:
            if it.event_citation and it.event_citation.event_code not in seen:
                seen.add(it.event_citation.event_code)
                collected.append(it.event_citation)
        if not collected and sess_items and sess_res.citations:
            for c in sess_res.citations:
                if c.event_code not in seen:
                    seen.add(c.event_code)
                    collected.append(c)
        return collected

    @staticmethod
    def _build_combined_prompt(
        query: str,
        reranked: list[MergedEvidenceItem],
        analyzed: AnalyzedQuery,
        conversation_history: list[Any] | None,
        session_not_found_msg: str | None,
    ) -> tuple[str, str]:
        system_inst = (
            "You are NeuroProctor Dual-RAG AI Assistant combining Official System Documentation "
            "and Authenticated Examination Session Telemetry.\n"
            "STRICT RULES:\n"
            "1. Answer directly and naturally using ONLY the verified evidence below.\n"
            "2. Never invent session statistics, student names, counts, timestamps, or events.\n"
            "3. If a requested session was not found, state that clearly first, then provide helpful "
            "definitions or context from System Documentation if available.\n"
            "4. Use clean headings and short bullet points without excessive asterisks or duplicate headings.\n"
            "5. Cite readable document IDs like [DOC-MOD-001] or event codes/timecodes; NEVER output internal markers "
            "like SESS-COUNTS, DB-SESS, #0, or raw database UUIDs.\n"
            "6. Avoid repeating the same information."
        )

        hist_lines: list[str] = []
        if conversation_history:
            for msg in conversation_history[-4:]:
                role = msg.get("role", "user") if isinstance(msg, dict) else getattr(msg, "role", "user")
                text = msg.get("content", "") if isinstance(msg, dict) else getattr(msg, "content", "")
                if text:
                    hist_lines.append(f"- {role.upper()}: {text[:240]}")

        sess_blocks: list[str] = []
        sys_blocks: list[str] = []
        for it in reranked:
            block = f"Source [{it.item_id}] ({it.source_rag.upper()} | score={it.rerank_score:.2f}) — {it.title}:\n{it.content}"
            if it.source_rag == "session":
                sess_blocks.append(block)
            else:
                sys_blocks.append(block)

        parts: list[str] = []
        if hist_lines:
            parts.append("RECENT CONVERSATION HISTORY:\n" + "\n".join(hist_lines))
        if session_not_found_msg:
            parts.append(f"SESSION LOOKUP STATUS:\n{session_not_found_msg}")
        if sess_blocks:
            parts.append("SESSION-BASED RAG EVIDENCE:\n" + "\n\n".join(sess_blocks))
        if sys_blocks:
            parts.append("OVERALL SYSTEM RAG EVIDENCE:\n" + "\n\n".join(sys_blocks))
        if analyzed.typo_corrections:
            parts.append(f"SPELLING NORMALIZATION: {analyzed.typo_corrections}")

        parts.append(f"USER QUESTION: {query}")
        parts.append("Provide a clear, accurate, non-repetitive answer based strictly on the retrieved evidence.")
        return "\n\n".join(parts), system_inst

    @staticmethod
    def _synthesize_from_evidence(
        query: str,
        reranked: list[MergedEvidenceItem],
        sys_items: list[MergedEvidenceItem],
        sess_items: list[MergedEvidenceItem],
        session_not_found_msg: str | None,
    ) -> str:
        """Build a concise, clean fallback answer strictly from merged evidence when Gemini is offline."""
        sections: list[str] = []
        if session_not_found_msg:
            sections.append(session_not_found_msg)

        if sess_items:
            sess_lines = []
            for it in sess_items[:4]:
                if it.metadata.get("is_count_summary") or it.metadata.get("is_db_summary"):
                    sess_lines.append(it.content)
                elif it.event_citation:
                    c = it.event_citation
                    sess_lines.append(
                        f"- **{c.event_code}** (`{c.category}`, {c.severity} at `{c.timecode}`, conf {c.confidence:.2f}): {c.description}"
                    )
                else:
                    sess_lines.append(f"- **{it.title}**: {it.content}")
            sections.append("**Session Evidence:**\n" + "\n".join(sess_lines))

        if sys_items:
            sys_lines = []
            for it in sys_items[:3]:
                doc_id = it.system_citation.doc_id if it.system_citation else it.item_id
                sys_lines.append(f"- **[{doc_id}] {it.title}:** {it.content}")
            sections.append("**NeuroProctor System Documentation:**\n" + "\n".join(sys_lines))

        return "\n\n".join(sections)

    @staticmethod
    def _default_followups(mode: str) -> list[str]:
        if mode in ("SESSION_ONLY", "BOTH"):
            return [
                "Explain the AI models behind these detections",
                "Summarize overall session compliance and review status",
                "What are the invigilator review protocols for flagged alerts?",
            ]
        return [
            "What examination sessions are available?",
            "Explain the computer vision models active in NeuroProctor",
            "How is multi-tenant biometric privacy enforced?",
        ]


def _parse_system_context_blocks(combined_context: str) -> dict[str, str]:
    """Extract full chunk text keyed by doc_id from HybridRAGRetriever combined_context."""
    blocks: dict[str, str] = {}
    if not combined_context:
        return blocks
    for raw_block in combined_context.split("\n\n"):
        m = re.match(r"^\[([^\]]+)\]\s+[^\n]*:\n(.*)$", raw_block.strip(), re.DOTALL)
        if m:
            doc_id = m.group(1).strip()
            body = m.group(2).strip()
            if doc_id not in blocks:
                blocks[doc_id] = body
            else:
                blocks[doc_id] += "\n" + body
    return blocks
