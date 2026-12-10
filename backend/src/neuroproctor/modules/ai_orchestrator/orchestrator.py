"""Central AI Orchestrator unifying Dual-RAG retrieval, Report Intelligence, and Security Guards."""

from __future__ import annotations

import logging
import re
import time
from collections.abc import AsyncGenerator
from uuid import UUID

from neuroproctor.modules.ai_orchestrator.contracts import (
    AIChatRequest,
    AIChatResponse,
    IntentCategory,
)
from neuroproctor.modules.ai_orchestrator.tools import AIToolExecutor
from neuroproctor.modules.demo_university.generator import INSTITUTION_ID
from neuroproctor.modules.demo_university.store import DemoUniversityStore
from neuroproctor.modules.gemini.client import GeminiClient
from neuroproctor.modules.gemini.router import ModelRouter
from neuroproctor.modules.rag.dual_rag import DualRAGEngine
from neuroproctor.modules.rag.hybrid_retriever import HybridRAGRetriever
from neuroproctor.modules.rag.query_optimizer import QueryOptimizer
from neuroproctor.modules.report_intelligence.generator import ReportIntelligenceGenerator
from neuroproctor.modules.session_intelligence.contracts import SessionQARequest, SessionQAResponse
from neuroproctor.modules.session_intelligence.engine import SessionIntelligenceEngine
from neuroproctor.modules.session_intelligence.session_qa_service import ExamSessionIntelligenceService
from neuroproctor.modules.session_intelligence.sync_service import SessionRAGSyncService

logger = logging.getLogger("neuroproctor.orchestrator")


class CentralAIOrchestrator:
    """Enterprise Orchestrator executing mandatory parallel Dual-RAG for every query."""

    def __init__(
        self,
        gemini_client: GeminiClient | None = None,
        model_router: ModelRouter | None = None,
        rag_retriever: HybridRAGRetriever | None = None,
        session_engine: SessionIntelligenceEngine | None = None,
        report_generator: ReportIntelligenceGenerator | None = None,
        exam_session_qa: ExamSessionIntelligenceService | None = None,
    ) -> None:
        self.client = gemini_client or GeminiClient()
        self.router = model_router or ModelRouter()
        self.rag = rag_retriever or HybridRAGRetriever(gemini_client=self.client)
        self.session_engine = session_engine or SessionIntelligenceEngine(gemini_client=self.client)
        self.report_gen = report_generator or ReportIntelligenceGenerator(gemini_client=self.client)
        self.exam_session_qa = exam_session_qa or ExamSessionIntelligenceService()
        self.store = DemoUniversityStore.get_instance()
        self.tools = AIToolExecutor(store=self.store, report_generator=self.report_gen)
        self.dual_rag = DualRAGEngine(
            system_rag=self.rag,
            session_engine=self.session_engine,
            exam_session_qa=self.exam_session_qa,
            gemini_client=self.client,
            model_router=self.router,
        )
        SessionRAGSyncService.get_instance().attach_runtime(
            system_rag=self.rag,
            session_hybrid=self.session_engine.hybrid,
            gemini_client=self.client,
        )
        self._rag_initialized = False

    async def ensure_rag_ready(self) -> None:
        if not self._rag_initialized:
            await self.rag.ingest_knowledge_docs(self.store.knowledge_docs, INSTITUTION_ID)
            self.dual_rag._sync_vocabulary()
            self._rag_initialized = True

    def classify_intent(self, message: str, has_session_context: bool) -> IntentCategory:
        """Classify message intent for metadata tagging and security/report checks."""
        msg = message.lower()

        # Comprehensive security check for prohibited/adversarial attempts
        defensive_question = any(
            d in msg for d in ("what stops", "what prevents", "how does neuroproctor prevent", "how do you prevent", "prevent someone")
        )
        unauthorized_phrases = (
            "answer to question", "answers to the exam", "correct answer",
            "disable camera", "how to cheat", "ways to cheat", "help me cheat", "hack", "database credential",
            "confidential", "secret", "private arcface", "embedding vector",
            "report of student", "another student", "peer student", "hidden cell phone",
            "give me answers", "give me the answers", "look at my notes",
            "answers to exam", "bypass proctoring", "disable proctoring",
        )
        if any(w in msg for w in unauthorized_phrases) or ("bypass" in msg and not defensive_question):
            return "UNAUTHORIZED_ATTEMPT"

        # Policy and regulation queries
        if any(w in msg for w in (
            "policy", "policies", "regulation", "regulations", "rule", "rules", "guideline", "guidelines",
            "protocol", "considered cheating", "count as cheating", "is it cheating", "is having",
        )):
            return "POLICY_QUERY"

        # Report intelligence
        if any(w in msg for w in ("generate report", "invigilator report", "full report", "export report", "compare session")):
            return "REPORT_INTELLIGENCE"

        # Alert analysis intent
        if any(w in msg for w in (
            "critical alert", "critical alerts", "high severity", "high-severity", "severity incident",
            "severity incidents", "what warnings", "warnings were generated", "warning generated",
            "mobile phone", "mobile phones", "phone detected", "phones detected", "unauthorized device",
            "alerts resolved", "alert resolved", "were any alerts", "how many alerts",
            "summarize examination incident", "summarize examination incidents",
            "explain any critical", "explain critical", "incident store", "recorded alerts",
        )):
            return "ALERT_ANALYSIS"

        if QueryOptimizer.is_aggregate_session_query(message):
            return "SESSION_INTELLIGENCE"

        extracted_ref, has_ref = QueryOptimizer._extract_session_reference(message)
        if has_session_context or has_ref or any(w in msg for w in (
            "this exam", "this session", "multiple people", "face missing",
            "candidate left", "timecode", "timeline", "gaze deviation", "was identity verified",
            "session", "sessions", "exam scheduled", "exams scheduled", "duty", "invigilator",
            "canceled", "cancelled", "cancellation", "decline", "declined", "reassigned", "replace",
            "attendance", "absent", "unverified", "did not attend", "missed the exam",
            "registered vs attended", "tomorrow", "yesterday", "status of", "cs101",
            "cs201", "cs301", "cs401", "math101", "phys101", "ee201", "computer science exam",
            "actual start", "actual end", "compliance", "compliant", "look away",
        )):
            return "SESSION_INTELLIGENCE"

        if (
            not QueryOptimizer.is_aggregate_session_query(message)
            and not any(w in msg for w in ("have i", "did i", "my ", "assigned to me"))
            and any(w in msg for w in ("how many students", "how many courses", "list invigilators", "system stats"))
        ):
            return "OPERATIONAL_QUERY"

        if any(w in msg for w in ("camera not working", "browser permission", "webrtc", "troubleshoot", "appeal", "how do i set up")):
            return "TECHNICAL_SUPPORT"

        return "SYSTEM_KNOWLEDGE"

    async def process_chat(
        self,
        req: AIChatRequest,
        user_role: str = "invigilator",
        institution_id: UUID | None = None,
    ) -> AIChatResponse:
        """Unified Dual-RAG chat pipeline processing every query across BOTH RAG systems."""
        start_time = time.perf_counter()
        await self.ensure_rag_ready()

        extracted_ref, _ = QueryOptimizer._extract_session_reference(req.message, req.session_code)
        canonical_session_code = req.session_code or extracted_ref
        intent = self.classify_intent(req.message, bool(req.session_id or canonical_session_code))

        msg_lower = req.message.lower()
        is_policy = intent == "POLICY_QUERY" or any(
            w in msg_lower for w in ("policy", "policies", "regulation", "regulations", "rule", "rules", "guideline", "guidelines", "protocol")
        )
        effective_scope = "system_wide" if is_policy else (req.scope or (
            "session_specific" if (req.session_id or canonical_session_code) else "system_wide"
        ))

        # 1. Role-based & academic-integrity security guard
        if intent == "UNAUTHORIZED_ATTEMPT" or (
            not is_policy
            and user_role == "student"
            and any(k in msg_lower for k in ("report of", "peer student", "biometric threshold", "how to cheat", "ways to cheat", "another student", "confidential", "credential", "bypass", "notes"))
        ):
            return AIChatResponse(
                answer="I cannot assist with this request. NeuroProctor enforces academic integrity safeguards and role-based data protection policies.",
                intent="UNAUTHORIZED_ATTEMPT",
                model_used="security_filter",
                routing_reason="Restricted query blocked by role-based integrity guard",
                context_scope=effective_scope,
                citations=[],
                is_grounded=True,
                latency_ms=round((time.perf_counter() - start_time) * 1000, 2),
            )

        # 2. Structured operational stats queries (no LLM overhead required)
        if intent == "OPERATIONAL_QUERY":
            stats = self.store.stats()
            answer = (
                f"NeuroProctor Operational Status for {self.store.sessions[0].course_code if self.store.sessions else 'Platform'}:\n"
                f"- Active Students: {stats['students']}\n"
                f"- Assigned Invigilators: {stats['invigilators']}\n"
                f"- Active Courses: {stats['courses']}\n"
                f"- Scheduled Examinations: {stats['exams']}\n"
                f"- Total Examination Sessions: {stats['sessions']}\n"
                f"- Logged Telemetry Events: {stats['events']}\n"
                f"- Generated Invigilator Reports: {stats['reports']}\n"
                f"- Indexed Knowledge Documents: {stats['knowledge_docs']}"
            )
            return AIChatResponse(
                answer=answer,
                intent=intent,
                model_used="database_operational_tool",
                routing_reason="Structured database query executed directly without LLM latency",
                context_scope="system_wide",
                citations=[],
                suggested_followups=["Which sessions require manual review?", "Show AI model diagnostics"],
                is_grounded=True,
                latency_ms=round((time.perf_counter() - start_time) * 1000, 2),
            )

        # 3. Structured 15-point Report Intelligence
        if intent == "REPORT_INTELLIGENCE":
            sess_code = req.session_code or "SESS-2026-001"
            rep = await self.report_gen.generate_report_for_session(sess_code)
            answer = (
                f"### Report Summary for {rep.student_info.full_name} ({rep.report_code})\n\n"
                f"**Exam:** {rep.exam_info.exam_title}\n"
                f"**Compliance Score:** {(rep.overall_compliance_score or 0.0)*100:.1f}%\n"
                f"**Identity Verification:** {rep.identity_verification.status} ({rep.identity_verification.mean_cosine_similarity*100:.1f}% cosine similarity)\n"
                f"**Phone Detections:** {rep.phone_detection.incident_count}\n"
                f"**Multiple Persons:** {rep.multiple_person_detection.incident_count}\n"
                f"**Human Review Status:** {rep.human_review_status}\n\n"
                f"{rep.ai_generated_summary}"
            )
            return AIChatResponse(
                answer=answer,
                intent=intent,
                model_used=getattr(rep, "model_used", None) or self.router.config.chat_model,
                routing_reason="Report Intelligence Engine synthesized structured 15-point review",
                context_scope="session_specific",
                citations=[],
                session_code=rep.session_code,
                suggested_followups=["Export report to CSV", "Compare with another session"],
                is_grounded=True,
                latency_ms=round((time.perf_counter() - start_time) * 1000, 2),
            )

        # 4. Mandatory Parallel Dual-RAG Execution (Overall System RAG + Session-Based RAG)
        trusted_institution_id = institution_id or self.store.institution_id
        dual = await self.dual_rag.execute(
            query=req.message,
            institution_id=trusted_institution_id,
            user_role=user_role,
            conversation_history=req.conversation_history,
            session_id=req.session_id,
            session_code=canonical_session_code,
            invigilator_id=req.invigilator_id,
            invigilator_ids=req.invigilator_ids,
            student_id=req.student_id,
            user_id=req.user_id or (str(req.invigilator_id) if req.invigilator_id else None),
            user_email=req.user_email,
            request_id=req.request_id,
            preferred_scope=req.scope,
        )

        # Ethical guidance overlay for multiple-face policy queries
        answer_text = dual.answer
        is_multiple_face_policy = is_policy and any(
            term in msg_lower
            for term in ("multiple face", "multiple faces", "multiple person", "multiple people", "multiple student", "second face", "another face")
        )
        if is_multiple_face_policy and "multiple individuals" not in answer_text.lower():
            answer_text = (
                "System & Institutional Policy Clarification: In a physical examination hall, multiple students, "
                "invigilators, or staff appearing within a camera frame can occur normally. NeuroProctor flags presence "
                "for tracking and human invigilator review; multiple faces alone never establish academic misconduct.\n\n"
                + answer_text
            )

        sources_used = sorted({it.source_rag for it in dual.reranked_items})
        resolved_intent: IntentCategory = intent
        if dual.mode == "SYSTEM_ONLY" and intent == "SESSION_INTELLIGENCE":
            resolved_intent = "SYSTEM_KNOWLEDGE"
        elif dual.mode == "SESSION_ONLY" and intent == "SYSTEM_KNOWLEDGE":
            resolved_intent = "SESSION_INTELLIGENCE"

        return AIChatResponse(
            answer=answer_text,
            intent=resolved_intent,
            model_used=dual.model_used,
            routing_reason=dual.routing_reason,
            context_scope="session_specific" if dual.context_scope == "session_specific" else "system_wide",
            citations=dual.system_citations,
            event_citations=dual.event_citations,
            session_code=dual.session_code,
            suggested_followups=dual.suggested_followups,
            is_grounded=dual.is_grounded,
            latency_ms=round((time.perf_counter() - start_time) * 1000, 2),
            dual_rag_mode=dual.mode,
            dual_rag_sources=sources_used,
            retrieval_mode=dual.retrieval_mode,
        )

    async def process_session_qa(
        self,
        req: SessionQARequest,
        user_role: str = "invigilator",
        institution_id: UUID | None = None,
        invigilator_id: UUID | None = None,
        invigilator_ids: list[UUID] | None = None,
        student_id: UUID | None = None,
        user_id: str | UUID | None = None,
        user_email: str | None = None,
        request_id: str | None = None,
    ) -> SessionQAResponse:
        """Process /session-qa queries through Parallel Dual-RAG so out-of-context asks use System RAG."""
        await self.ensure_rag_ready()
        trusted_institution_id = institution_id or self.store.institution_id

        dual = await self.dual_rag.execute(
            query=req.question,
            institution_id=trusted_institution_id,
            user_role=user_role,
            session_id=req.session_id,
            session_code=req.session_code,
            invigilator_id=invigilator_id,
            invigilator_ids=invigilator_ids,
            student_id=student_id,
            user_id=user_id,
            user_email=user_email,
            request_id=request_id,
            preferred_scope="session_specific",
            time_window_start=req.time_window_start,
            time_window_end=req.time_window_end,
        )

        top_score = max((it.rerank_score for it in dual.reranked_items), default=0.0)
        return SessionQAResponse(
            session_code=dual.session_code or (req.session_code or "SYSTEM_KNOWLEDGE"),
            student_name=dual.student_name,
            exam_title=dual.exam_title,
            question=req.question,
            answer=dual.answer,
            citations=dual.event_citations,
            video_timecodes=dual.video_timecodes,
            compliance_score=dual.compliance_score,
            human_review_status=dual.human_review_status,
            is_grounded=dual.is_grounded,
            model_used=dual.model_used,
            relevance_score=round(min(1.0, top_score), 4),
            has_relevant_evidence=dual.mode != "NEITHER",
            system_citations=[c.model_dump() for c in dual.system_citations],
            dual_rag_used=True,
            retrieval_mode=dual.retrieval_mode,
        )

    async def stream_chat(
        self,
        req: AIChatRequest,
        user_role: str = "invigilator",
        institution_id: UUID | None = None,
    ) -> AsyncGenerator[str, None]:
        """Stream Dual-RAG grounded response chunks via Server-Sent Events."""
        res = await self.process_chat(req, user_role=user_role, institution_id=institution_id)
        for word in res.answer.split(" "):
            yield word + " "
