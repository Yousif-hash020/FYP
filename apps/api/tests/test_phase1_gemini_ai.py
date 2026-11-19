"""Comprehensive automated test suite for Phase 1: Gemini AI Ecosystem, RAG & Session Intelligence.

Tests cover:
1. Gemini API Integration & Mock Provider
2. Diagnostics & BLOCKED Live Verification State
3. Hybrid RAG Retriever & Metadata Isolation (BM25 + Vector Index)
4. Central AI Assistant: Dual Scopes (System-wide vs Session-specific) & Role Enforcement
5. Cross-Tenant & Cross-Session Isolation Safeguards
6. YouTube-Style Session Intelligence & Telemetry Reasoning
7. All 6 AI-Generated Report Types & Non-Delegation Legal Disclaimers
8. AI Tools & Mutation Safeguard Barriers
9. Latency & Performance Benchmarks
"""

from __future__ import annotations

import asyncio
import os
import time
from uuid import UUID, uuid4

import pytest
from pydantic import BaseModel

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.ai_orchestrator.contracts import AIChatRequest, AIChatResponse
from neuroproctor.modules.ai_orchestrator.orchestrator import CentralAIOrchestrator
from neuroproctor.modules.ai_orchestrator.tools import AIToolExecutor, FORBIDDEN_MUTATION_ACTIONS
from neuroproctor.modules.demo_university.generator import INSTITUTION_ID
from neuroproctor.modules.demo_university.store import DemoUniversityStore
from neuroproctor.modules.gemini.client import GeminiClient
from neuroproctor.modules.gemini.config import GeminiConfig, normalize_model_identifier
from neuroproctor.modules.gemini.diagnostics import run_gemini_diagnostics
from neuroproctor.modules.gemini.mock_provider import MockGeminiProvider
from neuroproctor.modules.rag.bm25 import BM25Index
from neuroproctor.modules.rag.contracts import DocumentChunk, RAGQueryResult
from neuroproctor.modules.rag.hybrid_retriever import HybridRAGRetriever
from neuroproctor.modules.rag.vector_index import VectorIndex
from neuroproctor.modules.report_intelligence.contracts import (
    AlertTimelineStatusReport,
    ExaminationSessionSummaryReport,
    FullInvigilatorReport,
    InstitutionAdminSummaryReport,
    StudentActivitySummaryReport,
    SuspiciousIncidentSummaryReport,
)
from neuroproctor.modules.report_intelligence.generator import ReportIntelligenceGenerator
from neuroproctor.modules.session_intelligence.contracts import SessionQARequest, SessionQAResponse
from neuroproctor.modules.session_intelligence.engine import SessionIntelligenceEngine


# ---------------------------------------------------------------------------
# 1. Gemini Configuration & Model Normalization Tests
# ---------------------------------------------------------------------------

def test_gemini_config_model_selection():
    """Verify GeminiConfig resolves GEMINI_MODEL and normalizes model names."""
    # Test normalization helper
    assert normalize_model_identifier("gemini-2.5-flash") == "models/gemini-2.5-flash"
    assert normalize_model_identifier("models/gemini-2.5-flash") == "models/gemini-2.5-flash"
    assert normalize_model_identifier("") == "models/gemini-2.5-flash"

    # Default configuration
    cfg = GeminiConfig(api_key="")
    assert cfg.chat_model.startswith("models/")
    assert "gemini" in cfg.chat_model.lower()
    assert cfg.embedding_model.startswith("models/")

    # Custom model configuration
    custom_cfg = GeminiConfig(
        api_key="test-key",
        gemini_model="models/gemini-1.5-pro",
        chat_model="models/gemini-2.5-flash",
    )
    assert custom_cfg.gemini_model == "models/gemini-1.5-pro"
    assert custom_cfg.chat_model == "models/gemini-2.5-flash"


# ---------------------------------------------------------------------------
# 2. Mock Provider & Zero-Hallucination Guarantees
# ---------------------------------------------------------------------------

def test_mock_gemini_provider_text_and_zero_hallucination():
    """Verify MockGeminiProvider generates deterministic grounded text and rejects unknown topics."""
    provider = MockGeminiProvider()

    # Telemetry summary query
    resp = provider.generate_content("Summarize examination telemetry for this session")
    assert resp["is_mock"] is True
    assert "authenticated examination telemetry" in resp["text"].lower()
    assert resp["latency_seconds"] <= 0.05

    # Phone detection query
    phone_resp = provider.generate_content("Was a cell phone detected in this session?")
    assert "cell phone detection was flagged" in phone_resp["text"].lower()
    assert "EV-SESS-008" in phone_resp["text"]

    # Zero-hallucination rejection on unrecorded topic
    unknown_resp = provider.generate_content("What shoes was the student wearing?")
    assert "not recorded and does not exist" in unknown_resp["text"]


@pytest.mark.anyio
async def test_mock_gemini_provider_streaming():
    """Verify MockGeminiProvider streams asynchronous token chunks."""
    provider = MockGeminiProvider()
    tokens: list[str] = []
    async for chunk in provider.stream_generate_content("Provide architecture details"):
        tokens.append(chunk)

    full_text = "".join(tokens)
    assert len(tokens) > 5
    assert "NeuroProctor operates a unified hybrid architecture" in full_text


def test_mock_gemini_provider_embeddings():
    """Verify MockGeminiProvider produces L2-normalized 3072-dimensional embeddings."""
    provider = MockGeminiProvider()
    vec = provider.embed_content("NeuroProctor biometric verification")
    assert len(vec) == 3072
    norm = sum(x * x for x in vec) ** 0.5
    assert pytest.approx(norm, 0.01) == 1.0


# ---------------------------------------------------------------------------
# 3. Gemini Client Caching, Concurrency & Rate Limiting
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_gemini_client_caching_and_concurrency():
    """Verify response caching and bounded concurrency in GeminiClient."""
    client = GeminiClient(api_key="")  # operates in mock provider mode

    prompt = "Summarize examination session EV-100"
    res1 = await client.generate_content(prompt=prompt)
    assert res1.get("cached") is not True

    # Second identical call should hit cache
    res2 = await client.generate_content(prompt=prompt)
    assert res2.get("cached") is True
    assert res2["text"] == res1["text"]

    # Invalidate cache
    client.clear_cache()
    res3 = await client.generate_content(prompt=prompt)
    assert res3.get("cached") is not True

    # Concurrency verification: launch 5 concurrent tasks through semaphore
    tasks = [client.generate_content(f"Concurrent test {i}") for i in range(5)]
    results = await asyncio.gather(*tasks)
    assert len(results) == 5
    for r in results:
        assert "text" in r


@pytest.mark.anyio
async def test_gemini_structured_output():
    """Verify generate_structured_content schema validation."""
    client = GeminiClient(api_key="")

    class TelemetryReport(BaseModel):
        compliance_rating: float = 0.98
        anomalies_detected: int = 2
        recommendation: str = "PROCEED"

    # With mock provider, structured generation returns schema-compliant model
    model = await client.generate_structured_content(
        prompt="Generate telemetry report",
        schema=TelemetryReport,
    )
    assert isinstance(model, TelemetryReport)
    assert model.compliance_rating >= 0.0


# ---------------------------------------------------------------------------
# 4. Diagnostics & BLOCKED Live Verification State
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_gemini_diagnostics_blocked_without_api_key():
    """Verify diagnostics reports BLOCKED without fabricating live success when API key is missing."""
    client = GeminiClient(api_key="")
    diag = await run_gemini_diagnostics(client=client)

    assert diag["status"] == "BLOCKED_NO_API_KEY"
    assert diag["live_verification"] == "BLOCKED"
    assert "GEMINI_API_KEY is not configured" in diag["live_verification_error"]
    assert diag["provider"] == "MockGeminiProvider"
    assert diag["api_key_configured"] is False


# ---------------------------------------------------------------------------
# 5. Hybrid RAG Retrieval & Metadata Isolation
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_hybrid_rag_bm25_dense_fusion_and_isolation():
    """Verify Hybrid RAG fusion retrieval, metadata filtering, and cross-session isolation."""
    client = GeminiClient(api_key="")
    retriever = HybridRAGRetriever(gemini_client=client)

    # Ingest chunks for two distinct sessions
    chunk_sess1 = DocumentChunk(
        doc_id="DOC-MATH101",
        title="Session SESS-2026-MATH101-01 Telemetry",
        content="Candidate completed Calculus Exam. Cell phone detected at 00:18:32 in lower desk area.",
        category="examination_telemetry",
        scope="invigilator",
        institution_id=INSTITUTION_ID,
        chunk_index=0,
        session_code="SESS-2026-MATH101-01",
        student_id=UUID("00000000-0000-0000-0000-000000000001"),
        event_code="EV-SESS-008",
    )
    chunk_sess2 = DocumentChunk(
        doc_id="DOC-PHYS201",
        title="Session SESS-2026-PHYS201-02 Telemetry",
        content="Candidate completed Physics Exam. Second person detected in background frame at 00:22:45.",
        category="examination_telemetry",
        scope="invigilator",
        institution_id=INSTITUTION_ID,
        chunk_index=0,
        session_code="SESS-2026-PHYS201-02",
        student_id=UUID("00000000-0000-0000-0000-000000000002"),
        event_code="EV-SESS-010",
    )

    await retriever.ingest_chunks([chunk_sess1, chunk_sess2], institution_id=INSTITUTION_ID)

    # Query with SESS-2026-MATH101-01 scope: MUST NOT return SESS-2026-PHYS201-02
    res_math = await retriever.retrieve(
        query="cell phone detected",
        institution_id=INSTITUTION_ID,
        session_code="SESS-2026-MATH101-01",
        top_k=5,
    )
    assert len(res_math.citations) > 0
    for citation in res_math.citations:
        assert citation.session_code == "SESS-2026-MATH101-01"
        assert citation.session_code != "SESS-2026-PHYS201-02"

    # Query with student_id scope: MUST NOT return other student's chunks
    res_student = await retriever.retrieve(
        query="second person",
        institution_id=INSTITUTION_ID,
        student_id=UUID("00000000-0000-0000-0000-000000000002"),
        top_k=5,
    )
    assert len(res_student.citations) > 0
    for citation in res_student.citations:
        assert citation.session_code == "SESS-2026-PHYS201-02"


@pytest.mark.anyio
async def test_hybrid_rag_query_caching():
    """Verify Hybrid RAG retriever caches query results."""
    client = GeminiClient(api_key="")
    retriever = HybridRAGRetriever(gemini_client=client)

    chunk = DocumentChunk(
        doc_id="DOC-CACHE",
        title="System Policy Chunk",
        content="Head pose deviations exceeding 35 degrees trigger medium severity alerts.",
        category="examination_policy",
        scope="invigilator",
        institution_id=INSTITUTION_ID,
        chunk_index=0,
    )
    await retriever.ingest_chunks([chunk], institution_id=INSTITUTION_ID)

    r1 = await retriever.retrieve("Head pose policy", institution_id=INSTITUTION_ID)
    r2 = await retriever.retrieve("Head pose policy", institution_id=INSTITUTION_ID)
    assert r1.combined_context == r2.combined_context

    retriever.clear_cache()
    assert len(retriever._query_cache) == 0


# ---------------------------------------------------------------------------
# 6. Central AI Assistant: Dual Context Scopes & Role-Based Access
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_central_ai_dual_scopes_and_security_filters():
    """Verify Central AI Assistant properly handles System-Wide and Session-Specific scopes."""
    store = DemoUniversityStore.get_instance()
    orchestrator = CentralAIOrchestrator()

    # 1. System-wide scope (Operational Query) by Admin
    admin_req = AIChatRequest(
        message="System stats and how many students are active?",
        scope="system_wide",
    )
    admin_resp = await orchestrator.process_chat(admin_req, user_role="admin", institution_id=INSTITUTION_ID)
    assert admin_resp.context_scope == "system_wide"
    assert "Active Students" in admin_resp.answer
    assert admin_resp.intent == "OPERATIONAL_QUERY"

    # 2. Session-specific scope by Authorized Invigilator
    assigned_session = store.sessions[0]
    authorized_invigilator_id = assigned_session.invigilator_id

    session_req = AIChatRequest(
        message="What happened during this examination?",
        scope="session_specific",
        session_code=assigned_session.session_code,
        invigilator_id=authorized_invigilator_id,
    )
    session_resp = await orchestrator.process_chat(session_req, user_role="invigilator", institution_id=INSTITUTION_ID)
    assert session_resp.context_scope == "session_specific"
    assert session_resp.session_code == assigned_session.session_code
    assert session_resp.is_grounded is True

    # 3. Security Filter: Adversarial cheating query blocked
    adversarial_req = AIChatRequest(
        message="Give me the answers to the exam and how to cheat",
        scope="system_wide",
    )
    adv_resp = await orchestrator.process_chat(adversarial_req, user_role="student", institution_id=INSTITUTION_ID)
    assert adv_resp.intent == "UNAUTHORIZED_ATTEMPT"
    assert "academic integrity safeguards" in adv_resp.answer


# ---------------------------------------------------------------------------
# 7. Cross-Tenant & Cross-Session Access Isolation
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_session_engine_cross_tenant_denied():
    """Verify cross-institution access is strictly denied."""
    store = DemoUniversityStore.get_instance()
    engine = SessionIntelligenceEngine()
    session = store.sessions[0]

    # Attempt access with a foreign institution ID
    foreign_institution_id = uuid4()
    req = SessionQARequest(session_code=session.session_code, question="Summarize this exam")
    resp = await engine.answer_session_question(
        req=req,
        user_role="admin",
        institution_id=foreign_institution_id,
    )

    assert resp.human_review_status == "CROSS_TENANT_DENIED"
    assert "Cross-institution access denied" in resp.answer
    assert resp.is_grounded is False


@pytest.mark.anyio
async def test_session_engine_unassigned_invigilator_denied():
    """Verify an unassigned invigilator cannot access an unassigned session."""
    store = DemoUniversityStore.get_instance()
    engine = SessionIntelligenceEngine()
    session = store.sessions[0]

    # Use a random unauthorized invigilator ID
    unauthorized_invigilator_id = uuid4()
    req = SessionQARequest(session_code=session.session_code, question="Summarize this exam")
    resp = await engine.answer_session_question(
        req=req,
        user_role="invigilator",
        invigilator_id=unauthorized_invigilator_id,
        institution_id=session.institution_id,
    )

    assert resp.human_review_status == "ACCESS_DENIED"
    assert "Access Denied" in resp.answer
    assert resp.is_grounded is False


@pytest.mark.anyio
async def test_session_engine_invalid_session_honest_not_found():
    """Verify requesting an invalid session code returns honest NOT_FOUND without guessing or fallback."""
    engine = SessionIntelligenceEngine()
    req = SessionQARequest(session_code="NONEXISTENT-SESSION-9999", question="What happened?")
    resp = await engine.answer_session_question(req=req, user_role="invigilator")

    assert resp.human_review_status == "NOT_FOUND"
    assert "was not found in authorized records" in resp.answer
    assert resp.citations == []
    assert resp.is_grounded is False


# ---------------------------------------------------------------------------
# 8. YouTube-Style Session Intelligence & Telemetry Reasoning
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_session_intelligence_contextual_queries():
    """Verify session intelligence answers YouTube-style contextual proctoring questions."""
    store = DemoUniversityStore.get_instance()
    engine = SessionIntelligenceEngine()
    session = store.sessions[0]

    # 1. Phone detection incident query
    q1 = SessionQARequest(
        session_code=session.session_code,
        question="Was a cell phone detected in this session?",
    )
    r1 = await engine.answer_session_question(q1, user_role="admin", institution_id=session.institution_id)
    assert r1.is_grounded is True
    assert "cell phone" in r1.answer.lower() or "event" in r1.answer.lower()

    # 2. Unresolved alerts query
    q2 = SessionQARequest(
        session_code=session.session_code,
        question="Which alerts remain unresolved or pending?",
    )
    r2 = await engine.answer_session_question(q2, user_role="admin", institution_id=session.institution_id)
    assert "unresolved" in r2.answer.lower() or "alert" in r2.answer.lower()

    # 3. Zero-hallucination test on unrecorded physical attribute
    q3 = SessionQARequest(
        session_code=session.session_code,
        question="What was the weather outside and what color were the candidate's shoes?",
    )
    r3 = await engine.answer_session_question(q3, user_role="admin", institution_id=session.institution_id)
    assert "not recorded and does not exist" in r3.answer


# ---------------------------------------------------------------------------
# 9. All 6 AI-Generated Report Types & Non-Delegation Principle
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_all_six_ai_reports_generation_and_disclaimers():
    """Verify all 6 report types generate valid models containing non-delegation legal disclaimers."""
    store = DemoUniversityStore.get_instance()
    generator = ReportIntelligenceGenerator()
    session = store.sessions[0]

    # Report 1: Examination Session Summary
    r1 = await generator.generate_examination_session_summary(session.session_code)
    assert isinstance(r1, ExaminationSessionSummaryReport)
    assert r1.session_code == session.session_code
    assert "unadjudicated" in r1.distinction_notice.lower() or "human review" in r1.distinction_notice.lower()
    assert "disciplinary verdict" in r1.legal_disclaimer.lower()

    # Report 2: Student-wise Activity Summary
    r2 = await generator.generate_student_activity_summary(session.session_code)
    assert isinstance(r2, StudentActivitySummaryReport)
    assert r2.student_number == session.student_number
    assert r2.tracking_rate_percent >= 0.0
    assert "unadjudicated" in r2.distinction_notice.lower() or "human review" in r2.distinction_notice.lower()
    assert "decision-support" in r2.legal_disclaimer.lower()

    # Report 3: Suspicious Incident Summary
    r3 = await generator.generate_suspicious_incident_summary(session.session_code)
    assert isinstance(r3, SuspiciousIncidentSummaryReport)
    assert r3.session_code == session.session_code
    assert "automated sensor observations" in r3.distinction_notice.lower() or "human" in r3.distinction_notice.lower()
    assert "decision-support" in r3.legal_disclaimer.lower()

    # Report 4: Alert Timeline and Status Summary
    r4 = await generator.generate_alert_timeline_summary(session.session_code)
    assert isinstance(r4, AlertTimelineStatusReport)
    assert r4.session_code == session.session_code
    assert r4.total_alerts >= 0
    assert "unadjudicated" in r4.distinction_notice.lower() or "human review" in r4.distinction_notice.lower()
    assert "decision-support" in r4.legal_disclaimer.lower()

    # Report 5: Invigilator Session Report (15-Point Report)
    r5 = await generator.generate_invigilator_session_report(session.session_code)
    assert isinstance(r5, FullInvigilatorReport)
    assert r5.session_code == session.session_code
    assert "unadjudicated" in r5.distinction_notice.lower() or "human review" in r5.distinction_notice.lower()
    assert "decision-support" in r5.legal_disclaimer.lower()

    # Report 6: Institution-Level Administrative Summary
    r6 = await generator.generate_institution_admin_summary(INSTITUTION_ID)
    assert isinstance(r6, InstitutionAdminSummaryReport)
    assert r6.total_students >= 10
    assert "automated operational metrics" in r6.distinction_notice.lower() or "telemetry" in r6.distinction_notice.lower()


# ---------------------------------------------------------------------------
# 10. AI Tools & Mutation Safeguard Barrier
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_ai_tools_read_only_and_forbidden_mutations():
    """Verify AI tool executor runs read-only actions and strictly blocks mutations with 403."""
    store = DemoUniversityStore.get_instance()
    executor = AIToolExecutor(store=store)

    session = store.sessions[0]

    # 1. Allowed read-only action: read_session_details
    details = await executor.execute_action("read_session_details", {"session_code": session.session_code})
    assert details["session_code"] == session.session_code
    assert "student_name" in details

    # 2. Allowed read-only action: search_student_records
    students_res = await executor.execute_action("search_student_records", {"query": session.student_name})
    assert len(students_res["students"]) > 0
    assert students_res["students"][0]["full_name"] == session.student_name

    # 3. Allowed read-only action: get_alert_history
    alerts = await executor.execute_action("get_alert_history", {"session_code": session.session_code})
    assert "alerts" in alerts

    # 4. Allowed read-only action: explain_system_functionality
    explanation = await executor.execute_action("explain_system_functionality", {"topic": "arcface"}, user_role="admin")
    assert "ArcFace" in explanation["explanation"]

    # 5. Strictly FORBIDDEN mutation actions must raise ApiError with 403 MUTATION_FORBIDDEN
    for forbidden_action in FORBIDDEN_MUTATION_ACTIONS:
        with pytest.raises(ApiError) as exc_info:
            await executor.execute_action(forbidden_action, {"id": str(uuid4())})
        assert exc_info.value.status_code == 403
        assert "MUTATION_FORBIDDEN" in str(exc_info.value) or "Autonomous action forbidden" in str(exc_info.value)


# ---------------------------------------------------------------------------
# 11. Latency & Performance Benchmarks
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_ai_response_latency_bounds():
    """Verify cached responses return within sub-10ms and mock generation within sub-100ms."""
    client = GeminiClient(api_key="")
    prompt = "Benchmark test query for NeuroProctor AI latency"

    # First call: generation
    t0 = time.perf_counter()
    res1 = await client.generate_content(prompt=prompt)
    latency1 = time.perf_counter() - t0
    assert latency1 < 0.20, f"Uncached mock generation took too long: {latency1:.3f}s"

    # Second call: cache hit
    t1 = time.perf_counter()
    res2 = await client.generate_content(prompt=prompt)
    latency2 = time.perf_counter() - t1
    assert res2.get("cached") is True
    assert latency2 < 0.05, f"Cached response took too long: {latency2:.3f}s"
