"""Session Intelligence Reasoning Engine with Evidence-Grounded Hybrid Retrieval."""

from __future__ import annotations

from uuid import UUID

from neuroproctor.modules.demo_university.models import DemoAIEvent, DemoSession
from neuroproctor.modules.demo_university.store import DemoUniversityStore
from neuroproctor.modules.gemini.client import GeminiClient
from neuroproctor.modules.gemini.router import ModelRouter
from neuroproctor.modules.rag.query_optimizer import AnalyzedQuery, QueryOptimizer
from neuroproctor.modules.session_intelligence.contracts import (
    EventCitation,
    SessionQARequest,
    SessionQAResponse,
    VideoSegmentSummary,
)
from neuroproctor.modules.session_intelligence.session_hybrid import (
    SessionHybridRetriever,
    SessionRetrievalResult,
)
from neuroproctor.modules.session_intelligence.video_index import (
    VideoSegmentIndexer,
    format_timecode,
)


class SessionIntelligenceEngine:
    """Answers natural language questions about examination sessions using hybrid keyword/BM25 retrieval."""

    def __init__(
        self,
        gemini_client: GeminiClient | None = None,
        model_router: ModelRouter | None = None,
        indexer: VideoSegmentIndexer | None = None,
    ) -> None:
        self.client = gemini_client or GeminiClient()
        self.router = model_router or ModelRouter()
        self.indexer = indexer or VideoSegmentIndexer()
        self.store = DemoUniversityStore.get_instance()
        self.hybrid = SessionHybridRetriever(store=self.store, indexer=self.indexer)
        self.query_optimizer = self.hybrid.query_optimizer

    def retrieve_evidence(
        self,
        req: SessionQARequest,
        analyzed: AnalyzedQuery | None = None,
        user_role: str = "invigilator",
        invigilator_id: UUID | None = None,
        invigilator_ids: list[UUID] | None = None,
        student_id: UUID | None = None,
        institution_id: UUID | None = None,
    ) -> SessionRetrievalResult:
        """Perform read-only hybrid retrieval for Session-Based RAG without blind fallbacks."""
        return self.hybrid.retrieve(
            question=req.question,
            analyzed=analyzed,
            session_id=req.session_id,
            session_code=req.session_code,
            user_role=user_role,
            invigilator_id=invigilator_id,
            invigilator_ids=invigilator_ids,
            student_id=student_id,
            institution_id=institution_id,
            time_window_start=req.time_window_start,
            time_window_end=req.time_window_end,
        )

    async def answer_session_question(
        self,
        req: SessionQARequest,
        user_role: str = "invigilator",
        invigilator_id: UUID | None = None,
        institution_id: UUID | None = None,
        student_id: UUID | None = None,
        analyzed: AnalyzedQuery | None = None,
    ) -> SessionQAResponse:
        """Answer an evidence-grounded session question using hybrid retrieval and strict scoping."""
        ret = self.retrieve_evidence(
            req=req,
            analyzed=analyzed,
            user_role=user_role,
            invigilator_id=invigilator_id,
            student_id=student_id,
            institution_id=institution_id,
        )

        if ret.status in ("NOT_FOUND", "CROSS_TENANT_DENIED", "ACCESS_DENIED", "NO_DATA"):
            model_tag = (
                "tenant_guard" if ret.status == "CROSS_TENANT_DENIED"
                else ("assignment_guard" if ret.status == "ACCESS_DENIED" else "session_validator")
            )
            return SessionQAResponse(
                session_code=ret.session_code,
                student_name=ret.student_name,
                exam_title=ret.exam_title,
                question=req.question,
                answer=ret.answer_hint,
                citations=[],
                video_timecodes=[],
                compliance_score=0.0,
                human_review_status=ret.human_review_status,
                is_grounded=ret.status != "NOT_FOUND",
                model_used=model_tag,
                relevance_score=0.0,
                has_relevant_evidence=False,
            )

        session = ret.session
        assert session is not None

        if not ret.has_relevant_evidence:
            return SessionQAResponse(
                session_code=session.session_code,
                student_name=session.student_name,
                exam_title=session.exam_title,
                question=req.question,
                answer=(
                    f"No matching session telemetry or event records were found in {session.session_code} "
                    f"for this inquiry."
                ),
                citations=[],
                video_timecodes=[],
                compliance_score=session.compliance_score,
                human_review_status="OUT_OF_CONTEXT",
                is_grounded=True,
                model_used="session_hybrid_retriever",
                relevance_score=ret.relevance_score,
                has_relevant_evidence=False,
            )

        events = self.store.get_events_for_session(session.id)
        if req.time_window_start is not None or req.time_window_end is not None:
            t_start = req.time_window_start or 0.0
            t_end = req.time_window_end or session.duration_seconds
            events = [e for e in events if t_start <= e.timestamp_offset_seconds <= t_end]

        timeline = self.indexer.build_video_timeline(session, events)
        citations = ret.citations
        timecodes = [c.timecode for c in citations]

        prompt, system_inst = self._build_gemini_prompt(
            session=session,
            question=req.question,
            events=events,
            timeline=timeline,
            citations=citations,
            matched_summary=ret.matched_events_summary,
        )

        model, _ = self.router.select_model(prompt, requested_tier="chat")
        gemini_res = await self.client.generate_content(
            prompt=prompt,
            system_instruction=system_inst,
            model=model,
            temperature=0.15,
            max_output_tokens=1024,
        )

        answer_text = gemini_res.get("text", "").strip()
        if not answer_text or gemini_res.get("is_mock"):
            answer_text = self._build_deterministic_answer(
                session=session,
                question=req.question,
                citations=citations,
                matched_summary=ret.matched_events_summary,
                category_counts=ret.category_counts,
            )

        return SessionQAResponse(
            session_code=session.session_code,
            student_name=session.student_name,
            exam_title=session.exam_title,
            question=req.question,
            answer=answer_text,
            citations=citations,
            video_timecodes=timecodes,
            compliance_score=session.compliance_score,
            human_review_status=session.human_review_status,
            is_grounded=True,
            model_used=gemini_res.get("model", model),
            relevance_score=ret.relevance_score,
            has_relevant_evidence=True,
        )

    def _build_gemini_prompt(
        self,
        session: DemoSession,
        question: str,
        events: list[DemoAIEvent],
        timeline: list[VideoSegmentSummary],
        citations: list[EventCitation],
        matched_summary: str = "",
    ) -> tuple[str, str]:
        system_instruction = (
            "You are NeuroProctor Session Intelligence AI, an expert examination analyst. "
            "RULES: "
            "1. Ground every statement strictly in the provided session telemetry, timestamps, and event codes. "
            "2. Never invent event counts, times, or observations not shown below. "
            "3. Cite exact event codes and HH:MM:SS video timecodes."
        )

        selected_events = citations[:10]
        if selected_events:
            event_lines = [
                f"- Timecode: {c.timecode} | Code: {c.event_code} | Category: {c.category} | "
                f"Severity: {c.severity} | Conf: {c.confidence:.2f} | Note: {c.description}"
                for c in selected_events
            ]
        else:
            event_lines = [
                f"- Timecode: {format_timecode(e.timestamp_offset_seconds)} | Code: {e.event_code} | "
                f"Category: {e.category} | Severity: {e.severity} | Conf: {e.confidence:.2f} | Note: {e.description}"
                for e in events[:12]
            ]

        event_text = "\n".join(event_lines) if event_lines else "No events logged."
        summary_block = f"AGGREGATED COUNTS: {matched_summary}\n\n" if matched_summary else ""
        prompt = (
            f"EXAMINATION SESSION TELEMETRY:\n"
            f"Session Code: {session.session_code}\n"
            f"Student: {session.student_name} ({session.student_number})\n"
            f"Exam: {session.exam_title} ({session.course_code})\n"
            f"Duration: {session.duration_seconds/60:.0f} minutes | Compliance: {session.compliance_score*100:.1f}%\n"
            f"Scenario: {session.scenario_type} | Review Status: {session.human_review_status}\n\n"
            f"{summary_block}"
            f"MATCHED EVENT LOGS:\n{event_text}\n\n"
            f"QUESTION: {question}\n\n"
            f"Provide a clear, accurate, evidence-grounded answer."
        )
        return prompt, system_instruction

    def _build_deterministic_answer(
        self,
        session: DemoSession,
        question: str,
        citations: list[EventCitation],
        matched_summary: str = "",
        category_counts: dict[str, int] | None = None,
    ) -> str:
        q_lower = question.lower()
        if "summarize" in q_lower or "summary" in q_lower:
            return (
                f"Session Summary for {session.student_name} ({session.session_code}) taking {session.exam_title}: "
                f"Duration {session.duration_seconds/60:.0f} minutes with {session.total_events} logged events "
                f"({session.critical_events} critical). Compliance rating: {session.compliance_score*100:.1f}%. "
                f"Human review status: {session.human_review_status}."
            )

        if matched_summary and citations:
            items = "; ".join(f"{c.event_code} [{c.category}] at {c.timecode} (conf {c.confidence:.2f})" for c in citations[:6])
            return f"{matched_summary} Relevant telemetry events: {items}."

        if matched_summary:
            return matched_summary

        if citations:
            items = "; ".join(f"{c.event_code} ({c.category} at {c.timecode}: {c.description})" for c in citations[:5])
            return f"Session {session.session_code} ({session.student_name}): {items}."

        return f"No matching telemetry anomalies were logged in session {session.session_code}."
