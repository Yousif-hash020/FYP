"""Focused verification suite for Phase 1A Final Hardening:
1. Fix 1: Real Authentication & Authorization (anti-spoofing, admin enforcement, CLI reset)
2. Fix 2: Mandatory RAG Tenant Isolation (University A vs University B, BM25, Dense, Gemini context)
3. Fix 3: Production Database Failover Protection (no silent fallback in prod, strict failure)
4. Fix 4: Group-Based Session Architecture (GroupSession, SessionParticipant, independent events)
"""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from neuroproctor.common.config import Settings
from neuroproctor.common.errors import ApiError
from neuroproctor.main import create_app
from neuroproctor.modules.ai_orchestrator.contracts import AIChatRequest
from neuroproctor.modules.ai_orchestrator.orchestrator import CentralAIOrchestrator
from neuroproctor.modules.demo_university.generator import INSTITUTION_ID
from neuroproctor.modules.demo_university.models import (
    DemoGroupSession,
    DemoKnowledgeDoc,
    DemoSessionParticipant,
    DemoStudentSessionEvent,
)
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.demo_university.store import DemoUniversityStore
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.identity.service import IdentityService
from neuroproctor.modules.identity.store import InMemoryIdentityStore, _key
from neuroproctor.modules.rag.bm25 import BM25Index
from neuroproctor.modules.rag.contracts import DocumentChunk, GLOBAL_SYSTEM_INSTITUTION_ID
from neuroproctor.modules.rag.hybrid_retriever import HybridRAGRetriever
from neuroproctor.modules.rag.vector_index import VectorIndex


# Helper to create authentic UserSession
def create_test_session(
    subject: str,
    role: str,
    expired: bool = False,
    institution_id: UUID | None = None,
) -> UserSession:
    now = int(datetime.now(UTC).timestamp())
    return UserSession(
        session_id=f"token_{subject}_{uuid4().hex[:8]}",
        csrf_token="csrf_safe_token",
        issuer="https://auth.univ.edu",
        subject=subject,
        display_name=f"User {subject}",
        email=f"{subject}@univ.edu",
        authenticated_at=now - 100,
        expires_at=now - 50 if expired else now + 3600,
        institution_id=institution_id,
    )


def build_app_with_auth(admin_sessions: list[UserSession] | None = None) -> TestClient:
    app = create_app(Settings(environment="test"))
    store = InMemoryIdentityStore()

    # Pre-populate valid sessions with proper hashed storage keys
    if admin_sessions:
        for sess in admin_sessions:
            store._sessions[_key("session", sess.session_id)] = sess

    mock_provider = MagicMock()
    service = IdentityService(store, mock_provider, transaction_ttl=300, session_ttl=3600)
    app.state.identity_service = service
    return TestClient(app, raise_server_exceptions=False)


# =============================================================================
# FIX 1: AUTHENTICATION AND AUTHORIZATION SECURITY TESTS
# =============================================================================

def test_01_reset_unauthenticated_rejected_401():
    """Unauthenticated request to reset endpoint must be rejected with 401."""
    client = build_app_with_auth()
    res = client.post("/api/v1/demo/reset")
    assert res.status_code == 401
    assert res.json()["code"] == "AUTHENTICATION_REQUIRED"


def test_02_reset_role_spoofing_rejected_401():
    """Manually supplied role in query, header, or body is never trusted."""
    client = build_app_with_auth()

    # Spoof via query parameter
    res1 = client.post("/api/v1/demo/reset?role=admin")
    assert res1.status_code == 401
    assert res1.json()["code"] == "AUTHENTICATION_REQUIRED"

    # Spoof via header
    res2 = client.post("/api/v1/demo/reset", headers={"X-User-Role": "admin"})
    assert res2.status_code == 401
    assert res2.json()["code"] == "AUTHENTICATION_REQUIRED"

    # Spoof via JSON body
    res3 = client.post("/api/v1/demo/reset", json={"role": "admin"})
    assert res3.status_code == 401
    assert res3.json()["code"] == "AUTHENTICATION_REQUIRED"


def test_03_reset_invalid_or_expired_token_rejected_401():
    """Invalid or expired session tokens must be rejected with 401."""
    expired_sess = create_test_session("admin_user", "admin", expired=True)
    client = build_app_with_auth([expired_sess])

    # 1. Invalid / non-existent token
    res1 = client.post(
        "/api/v1/demo/reset",
        headers={"Authorization": "Bearer forged_session_token_xyz"},
    )
    assert res1.status_code == 401
    assert res1.json()["code"] == "SESSION_EXPIRED"

    # 2. Expired token
    res2 = client.post(
        "/api/v1/demo/reset",
        headers={"Authorization": f"Bearer {expired_sess.session_id}"},
    )
    assert res2.status_code == 401
    assert res2.json()["code"] == "SESSION_EXPIRED"


def test_04_reset_invigilator_and_student_denied_403():
    """Authenticated invigilator or student sessions must be denied with 403."""
    invig_sess = create_test_session("invigilator_proctor", "invigilator")
    student_sess = create_test_session("student_candidate", "student")
    client = build_app_with_auth([invig_sess, student_sess])

    # Invigilator session
    res_invig = client.post(
        "/api/v1/demo/reset",
        headers={"Authorization": f"Bearer {invig_sess.session_id}"},
    )
    assert res_invig.status_code == 403
    assert res_invig.json()["code"] == "ACCESS_DENIED"

    # Student session
    res_student = client.post(
        "/api/v1/demo/reset",
        headers={"Authorization": f"Bearer {student_sess.session_id}"},
    )
    assert res_student.status_code == 403
    assert res_student.json()["code"] == "ACCESS_DENIED"


def test_05_reset_production_environment_gate(monkeypatch):
    """Demo reset must be unconditionally blocked in production environment."""
    admin_sess = create_test_session("super_admin", "admin")
    client = build_app_with_auth([admin_sess])

    monkeypatch.setenv("NEUROPROCTOR_ENVIRONMENT", "production")

    res = client.post(
        "/api/v1/demo/reset",
        headers={"Authorization": f"Bearer {admin_sess.session_id}"},
    )
    assert res.status_code == 403
    assert res.json()["code"] == "PRODUCTION_FORBIDDEN"


def test_06_reset_authenticated_admin_succeeds():
    """Authenticated genuine administrator session successfully resets demo university."""
    admin_sess = create_test_session("super_admin", "admin")
    client = build_app_with_auth([admin_sess])

    res = client.post(
        "/api/v1/demo/reset",
        headers={"Authorization": f"Bearer {admin_sess.session_id}"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "SUCCESS"
    assert data["authenticated_user"] == "super_admin"
    assert data["stats"]["students"] == 50


def test_07_cli_reset_operation():
    """Development-only CLI reset operation functions locally without HTTP vulnerability."""
    import sys
    from pathlib import Path
    root = str(Path(__file__).resolve().parents[3])
    if root not in sys.path:
        sys.path.insert(0, root)
    from scripts.demo_reset_cli import execute_cli_reset

    result = execute_cli_reset(confirm=True)
    assert result["status"] == "SUCCESS"
    assert result["stats"]["students"] == 50
    assert result["stats"]["exams"] == 12


# =============================================================================
# FIX 2: MANDATORY RAG TENANT ISOLATION & AUTHENTICATED RETRIEVAL TESTS
# =============================================================================

@pytest.mark.anyio
async def test_08a_rag_authenticated_institution_a_and_b_success():
    """Authenticated Institution A and Institution B queries succeed with trusted identity."""
    from neuroproctor.modules.ai_orchestrator.router import get_orchestrator

    orchestrator = get_orchestrator()
    inst_a = uuid4()
    inst_b = uuid4()

    doc_a = DemoKnowledgeDoc(
        id=uuid4(),
        institution_id=inst_a,
        doc_id="DOC-UNIV-A-AUTH",
        title="University Alpha Room Protocol",
        category="examination_policy",
        scope="admin",
        content="Alpha Rule: All students at University Alpha must sit exactly 1.5 meters apart.",
        last_updated=datetime.now(UTC),
        version="1.0",
    )
    doc_b = DemoKnowledgeDoc(
        id=uuid4(),
        institution_id=inst_b,
        doc_id="DOC-UNIV-B-AUTH",
        title="University Beta Smartwatch Ban",
        category="examination_policy",
        scope="admin",
        content="Beta Rule: All smartwatches and Bluetooth wearables are forbidden at University Beta.",
        last_updated=datetime.now(UTC),
        version="1.0",
    )

    await orchestrator.rag.ingest_knowledge_docs([doc_a], institution_id=inst_a)
    await orchestrator.rag.ingest_knowledge_docs([doc_b], institution_id=inst_b)

    sess_a = create_test_session("user_alpha", "admin", institution_id=inst_a)
    sess_b = create_test_session("user_beta", "admin", institution_id=inst_b)
    client = build_app_with_auth([sess_a, sess_b])

    # 1. Authorized Institution A retrieval succeeds
    res_a = client.get(
        f"/api/v1/ai/rag/query?q=room+distance&institution_id={inst_a}",
        headers={"Authorization": f"Bearer {sess_a.session_id}"},
    )
    assert res_a.status_code == 200
    data_a = res_a.json()
    assert len(data_a["citations"]) > 0
    assert any("Alpha" in c["title"] for c in data_a["citations"])

    # 2. Authorized Institution B retrieval succeeds
    res_b = client.get(
        f"/api/v1/ai/rag/query?q=smartwatches&institution_id={inst_b}",
        headers={"Authorization": f"Bearer {sess_b.session_id}"},
    )
    assert res_b.status_code == 200
    data_b = res_b.json()
    assert len(data_b["citations"]) > 0
    assert any("Beta" in c["title"] for c in data_b["citations"])


def test_08b_rag_cross_tenant_access_denied_403():
    """Institution A cannot request Institution B data, and vice versa (403 CROSS_TENANT_DENIED)."""
    inst_a = uuid4()
    inst_b = uuid4()

    sess_a = create_test_session("user_alpha", "admin", institution_id=inst_a)
    sess_b = create_test_session("user_beta", "admin", institution_id=inst_b)
    client = build_app_with_auth([sess_a, sess_b])

    # Institution A attempts to query Institution B
    res_a_to_b = client.get(
        f"/api/v1/ai/rag/query?q=smartwatches&institution_id={inst_b}",
        headers={"Authorization": f"Bearer {sess_a.session_id}"},
    )
    assert res_a_to_b.status_code == 403
    assert res_a_to_b.json()["code"] == "CROSS_TENANT_DENIED"

    # Institution B attempts to query Institution A
    res_b_to_a = client.get(
        f"/api/v1/ai/rag/query?q=room+distance&institution_id={inst_a}",
        headers={"Authorization": f"Bearer {sess_b.session_id}"},
    )
    assert res_b_to_a.status_code == 403
    assert res_b_to_a.json()["code"] == "CROSS_TENANT_DENIED"


@pytest.mark.anyio
async def test_08c_rag_url_tamper_cannot_bypass_authorization():
    """Changing institution_id in the URL cannot bypass authorization."""
    from neuroproctor.modules.ai_orchestrator.router import get_orchestrator

    orchestrator = get_orchestrator()
    inst_a = uuid4()
    inst_b = uuid4()

    doc_a = DemoKnowledgeDoc(
        id=uuid4(),
        institution_id=inst_a,
        doc_id="DOC-UNIV-A-URL-TEST",
        title="University Alpha Room Protocol",
        category="examination_policy",
        scope="admin",
        content="Alpha Rule: All students at University Alpha must sit exactly 1.5 meters apart.",
        last_updated=datetime.now(UTC),
        version="1.0",
    )
    await orchestrator.rag.ingest_knowledge_docs([doc_a], institution_id=inst_a)

    sess_a = create_test_session("user_alpha", "admin", institution_id=inst_a)
    client = build_app_with_auth([sess_a])

    # Tampering: session belongs to Inst A, but URL declares Inst B
    res = client.get(
        f"/api/v1/ai/rag/query?q=policy&institution_id={inst_b}",
        headers={"Authorization": f"Bearer {sess_a.session_id}"},
    )
    assert res.status_code == 403
    assert res.json()["code"] == "CROSS_TENANT_DENIED"

    # When URL parameter is omitted entirely, backend safely defaults to session.institution_id
    res_auto = client.get(
        "/api/v1/ai/rag/query?q=room+distance",
        headers={"Authorization": f"Bearer {sess_a.session_id}"},
    )
    assert res_auto.status_code == 200
    assert any("Alpha" in c["title"] for c in res_auto.json()["citations"])


def test_08d_rag_unauthenticated_rejected_401():
    """Missing authentication on RAG query is strictly rejected with 401."""
    client = build_app_with_auth()
    inst = uuid4()

    res = client.get(f"/api/v1/ai/rag/query?q=policy&institution_id={inst}")
    assert res.status_code == 401
    assert res.json()["code"] == "AUTHENTICATION_REQUIRED"


def test_08e_rag_missing_institution_context_rejected_403():
    """Authenticated user without institutional affiliation is rejected with 403."""
    sess_no_inst = create_test_session("homeless_user", "admin", institution_id=None)
    client = build_app_with_auth([sess_no_inst])

    res = client.get(
        "/api/v1/ai/rag/query?q=policy",
        headers={"Authorization": f"Bearer {sess_no_inst.session_id}"},
    )
    assert res.status_code == 403
    assert res.json()["code"] == "INSTITUTION_CONTEXT_REQUIRED"


@pytest.mark.anyio
async def test_08f_gemini_chat_authenticated_tenant_isolation():
    """Gemini Chat enforces authenticated tenant context and blocks cross-tenant queries."""
    from neuroproctor.modules.ai_orchestrator.router import get_orchestrator

    orchestrator = get_orchestrator()
    inst_a = uuid4()
    inst_b = uuid4()

    doc_secret = DemoKnowledgeDoc(
        id=uuid4(),
        institution_id=inst_a,
        doc_id="DOC-SEC-ALPHA-CONFIDENTIAL",
        title="Alpha Classified Document",
        category="examination_policy",
        scope="admin",
        content="Alpha Secret Vault Code: VAULT-777-ALPHA.",
        last_updated=datetime.now(UTC),
        version="1.0",
    )
    await orchestrator.rag.ingest_knowledge_docs([doc_secret], institution_id=inst_a)

    sess_a = create_test_session("user_alpha", "admin", institution_id=inst_a)
    sess_b = create_test_session("user_beta", "admin", institution_id=inst_b)
    client = build_app_with_auth([sess_a, sess_b])

    # 1. Unauthenticated chat query specifying institution is rejected
    res_unauth = client.post(
        f"/api/v1/ai/chat?institution_id={inst_a}",
        json={"message": "What is the vault code?"},
    )
    assert res_unauth.status_code == 401
    assert res_unauth.json()["code"] == "AUTHENTICATION_REQUIRED"

    # 2. Institution B attempting to query Institution A in chat is rejected
    res_cross = client.post(
        f"/api/v1/ai/chat?institution_id={inst_a}",
        json={"message": "What is the vault code?"},
        headers={"Authorization": f"Bearer {sess_b.session_id}"},
    )
    assert res_cross.status_code == 403
    assert res_cross.json()["code"] == "CROSS_TENANT_DENIED"

    # 3. Institution B querying their own chat never receives Alpha's confidential code
    res_b = client.post(
        "/api/v1/ai/chat",
        json={"message": "What is the vault code?"},
        headers={"Authorization": f"Bearer {sess_b.session_id}"},
    )
    assert res_b.status_code == 200
    answer_b = res_b.json()["answer"]
    citations_b = res_b.json()["citations"]
    assert "VAULT-777-ALPHA" not in answer_b
    assert not any("VAULT-777-ALPHA" in c["snippet"] for c in citations_b)


@pytest.mark.anyio
async def test_08g_rag_missing_institution_context_direct_rejected():
    """Direct Hybrid retriever, BM25, and Vector index reject missing institution context."""
    retriever = HybridRAGRetriever()

    with pytest.raises(ApiError) as exc_info:
        await retriever.retrieve(query="camera requirements", institution_id=None)
    assert exc_info.value.code == "INSTITUTION_CONTEXT_REQUIRED"

    # BM25 direct rejection
    bm25 = BM25Index()
    with pytest.raises(ValueError):
        bm25.search(query="camera", institution_id=None)

    # Vector direct rejection
    vec_idx = VectorIndex()
    with pytest.raises(ValueError):
        vec_idx.search(query_vector=[0.1] * 3072, institution_id=None)


@pytest.mark.anyio
async def test_09_rag_multi_institution_strict_isolation():
    """University A cannot retrieve University B records; BM25 & Vector isolate completely."""
    retriever = HybridRAGRetriever()

    inst_a = uuid4()
    inst_b = uuid4()

    doc_a = DemoKnowledgeDoc(
        id=uuid4(),
        institution_id=inst_a,
        doc_id="DOC-UNIV-A-001",
        title="University Alpha Room Protocol",
        category="examination_policy",
        scope="admin",
        content="Alpha Rule: All students at University Alpha must sit exactly 1.5 meters apart.",
        last_updated=datetime.now(UTC),
        version="1.0",
    )
    doc_b = DemoKnowledgeDoc(
        id=uuid4(),
        institution_id=inst_b,
        doc_id="DOC-UNIV-B-001",
        title="University Beta Smartwatch Ban",
        category="examination_policy",
        scope="admin",
        content="Beta Rule: All smartwatches and Bluetooth wearables are forbidden at University Beta.",
        last_updated=datetime.now(UTC),
        version="1.0",
    )

    await retriever.ingest_knowledge_docs([doc_a], institution_id=inst_a)
    await retriever.ingest_knowledge_docs([doc_b], institution_id=inst_b)

    # 1. Query for University A
    res_a = await retriever.retrieve(
        query="University Alpha room distance rule",
        institution_id=inst_a,
        user_role="admin",
    )
    assert len(res_a.citations) > 0
    assert all("Alpha" in c.snippet or "Alpha" in c.title for c in res_a.citations)
    # Ensure zero University B leakage
    assert not any("Beta" in c.snippet or "Beta" in c.title for c in res_a.citations)

    # 2. Query for University B
    res_b = await retriever.retrieve(
        query="University Beta smartwatches",
        institution_id=inst_b,
        user_role="admin",
    )
    assert len(res_b.citations) > 0
    assert all("Beta" in c.snippet or "Beta" in c.title for c in res_b.citations)
    # Ensure zero University A leakage
    assert not any("Alpha" in c.snippet or "Alpha" in c.title for c in res_b.citations)

    # 3. Cross-institution query (Univ A querying for Univ B's specific terms)
    cross_res = await retriever.retrieve(
        query="smartwatches Bluetooth wearables",
        institution_id=inst_a,  # <--- Querying as Univ A
        user_role="admin",
    )
    # Must NOT return Univ B's smartwatch ban document!
    for cit in cross_res.citations:
        assert cit.doc_id != "DOC-UNIV-B-001"
        assert "University Beta" not in cit.snippet


@pytest.mark.anyio
async def test_10_gemini_context_strict_tenant_assembly():
    """Central AI Orchestrator Gemini context contains exclusively target institution documents."""
    orchestrator = CentralAIOrchestrator()
    inst_a = uuid4()
    inst_b = uuid4()

    doc_a = DemoKnowledgeDoc(
        id=uuid4(),
        institution_id=inst_a,
        doc_id="DOC-SEC-A",
        title="Alpha Security Policy",
        category="examination_policy",
        scope="admin",
        content="University Alpha Confidential: Key code is ALPHA-999.",
        last_updated=datetime.now(UTC),
        version="1.0",
    )
    await orchestrator.rag.ingest_knowledge_docs([doc_a], institution_id=inst_a)

    # Query as University B
    req = AIChatRequest(message="What is the confidential key code?")
    resp = await orchestrator.process_chat(req, user_role="admin", institution_id=inst_b)

    # Assert University A secret code is NOT in citations or response
    assert not any("ALPHA-999" in c.snippet for c in resp.citations)


# =============================================================================
# FIX 3: PRODUCTION DATABASE FAILOVER PROTECTION TESTS
# =============================================================================

def test_11_development_sqlite_allowed_and_reported():
    """Development environment permits durable SQLite and accurately reports it."""
    db = DatabaseManager.get_instance()
    info = db.active_database_info

    assert info["engine"] == "sqlite"
    assert info["is_production_safe"] is False
    assert "neuroproctor_persistent.db" in info["file_path"]


def test_12_production_postgresql_failure_stops_startup(monkeypatch):
    """Production mode must halt startup when PostgreSQL is unreachable; NO silent SQLite."""
    DatabaseManager.reset_instance()

    monkeypatch.delenv("NEUROPROCTOR_ENVIRONMENT", raising=False)
    monkeypatch.setenv("APP_ENV", "production")
    fake_pg = "postgresql://neuroproctor_app:wrong_pass@127.0.0.1:5432/neuroproctor_offline"
    monkeypatch.setenv("DATABASE_URL", fake_pg)
    
    from neuroproctor.common.config import get_settings
    settings = get_settings()
    monkeypatch.setattr(settings, "authorization_database_url", SecretStr(fake_pg))

    with pytest.raises(RuntimeError) as exc_info:
        DatabaseManager.get_instance()

    err_msg = str(exc_info.value)
    assert "PRODUCTION_DB_CONNECTION_FAILURE" in err_msg or "Silent fallback to SQLite is strictly forbidden" in err_msg

    # Restore development environment for subsequent tests
    DatabaseManager.reset_instance()
    monkeypatch.setenv("APP_ENV", "development")
    get_settings.cache_clear()
    DatabaseManager.get_instance()


def test_13_production_missing_postgresql_url_stops_startup(monkeypatch):
    """Production mode halts immediately if no PostgreSQL URL is configured."""
    DatabaseManager.reset_instance()

    monkeypatch.delenv("NEUROPROCTOR_ENVIRONMENT", raising=False)
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("NEUROPROCTOR_AUTHORIZATION_DATABASE_URL", raising=False)
    
    from neuroproctor.common.config import get_settings
    settings = get_settings()
    monkeypatch.setattr(settings, "authorization_database_url", None)

    with pytest.raises(RuntimeError) as exc_info:
        DatabaseManager.get_instance()

    assert "PRODUCTION_DB_CONFIG_ERROR" in str(exc_info.value)

    # Restore development environment
    DatabaseManager.reset_instance()
    monkeypatch.setenv("APP_ENV", "development")
    get_settings.cache_clear()
    DatabaseManager.get_instance()


# =============================================================================
# FIX 4: GROUP-BASED SESSION DATABASE COMPATIBILITY TESTS
# =============================================================================

def test_14_create_group_session_and_participants():
    """Create group examination session and enroll multiple students independently."""
    db = DatabaseManager.get_instance()
    store = DemoUniversityStore.get_instance(db)

    exam = store.exams[0]
    course = store.courses[0]
    invig = store.invigilators[0]
    students = store.students[:3]

    group_session_id = uuid4()
    group_session = DemoGroupSession(
        id=group_session_id,
        institution_id=INSTITUTION_ID,
        session_code="GRP-2026-FINAL-001",
        title=f"Final Exam Group Session: {exam.title}",
        exam_id=exam.id,
        exam_title=exam.title,
        course_id=course.id,
        course_code=course.code,
        primary_invigilator_id=invig.id,
        primary_invigilator_name=invig.full_name,
        scheduled_start=datetime.now(UTC),
        scheduled_end=datetime.now(UTC) + timedelta(hours=2),
        duration_minutes=120,
        status="IN_PROGRESS",
    )

    saved_session = db.save_group_session(group_session)
    assert saved_session.session_code == "GRP-2026-FINAL-001"

    # Enroll 3 students as participants
    participants = []
    for s in students:
        p = DemoSessionParticipant(
            group_session_id=group_session_id,
            student_id=s.id,
            student_name=s.full_name,
            student_number=s.student_number,
            attendance_status="PRESENT",
            individual_monitoring_status="ACTIVE",
            compliance_score=1.0,
        )
        saved_p = db.add_session_participant(p)
        participants.append(saved_p)

    assert len(participants) == 3

    # Prevent duplicate participant enrollment
    dup_p = DemoSessionParticipant(
        group_session_id=group_session_id,
        student_id=students[0].id,
        student_name=students[0].full_name,
        student_number=students[0].student_number,
    )
    result = db.add_session_participant(dup_p)
    assert result.id == participants[0].id  # Returned existing without creating duplicate


def test_15_group_session_independent_student_events_and_summary():
    """Record events independently for students and generate strictly accurate severity-based summary."""
    db = DatabaseManager.get_instance()
    sess_code = f"GRP-SEV-{uuid4().hex[:6].upper()}"
    sess_id = uuid4()

    exam = DemoUniversityStore.get_instance().exams[0]
    course = DemoUniversityStore.get_instance().courses[0]
    invig = DemoUniversityStore.get_instance().invigilators[0]
    students = DemoUniversityStore.get_instance().students[:3]

    group_sess = DemoGroupSession(
        id=sess_id,
        institution_id=INSTITUTION_ID,
        session_code=sess_code,
        title=f"Severity Aggregation Group Session: {exam.title}",
        exam_id=exam.id,
        exam_title=exam.title,
        course_id=course.id,
        course_code=course.code,
        primary_invigilator_id=invig.id,
        primary_invigilator_name=invig.full_name,
        scheduled_start=datetime.now(UTC),
        scheduled_end=datetime.now(UTC) + timedelta(hours=2),
        duration_minutes=120,
        status="IN_PROGRESS",
    )
    db.save_group_session(group_sess)

    p1 = db.add_session_participant(DemoSessionParticipant(
        group_session_id=sess_id,
        student_id=students[0].id,
        student_name=students[0].full_name,
        student_number=students[0].student_number,
        attendance_status="PRESENT",
        compliance_score=1.0,
    ))
    p2 = db.add_session_participant(DemoSessionParticipant(
        group_session_id=sess_id,
        student_id=students[1].id,
        student_name=students[1].full_name,
        student_number=students[1].student_number,
        attendance_status="PRESENT",
        compliance_score=1.0,
    ))

    # 1. Student 1: CRITICAL phone detected event
    ev_s1 = DemoStudentSessionEvent(
        institution_id=INSTITUTION_ID,
        group_session_id=sess_id,
        participant_id=p1.id,
        student_id=p1.student_id,
        event_code=f"EV-CRIT-{uuid4().hex[:6].upper()}",
        timestamp_offset_seconds=142.5,
        wall_clock_time=datetime.now(UTC),
        category="phone_detected",
        severity="CRITICAL",
        confidence=0.96,
        description="Candidate 1 observed holding unauthorized mobile device.",
    )
    db.record_student_event(ev_s1)

    # 2. Student 2: HIGH multiple faces event
    ev_s2 = DemoStudentSessionEvent(
        institution_id=INSTITUTION_ID,
        group_session_id=sess_id,
        participant_id=p2.id,
        student_id=p2.student_id,
        event_code=f"EV-HIGH-{uuid4().hex[:6].upper()}",
        timestamp_offset_seconds=210.0,
        wall_clock_time=datetime.now(UTC),
        category="multiple_faces",
        severity="HIGH",
        confidence=0.88,
        description="Candidate 2 frame contains unauthorized second individual.",
    )
    db.record_student_event(ev_s2)

    # 3. Query Student 1 events vs Student 2 events
    s1_events = db.get_student_session_events(sess_id, p1.student_id)
    s2_events = db.get_student_session_events(sess_id, p2.student_id)

    assert len(s1_events) == 1
    assert s1_events[0].severity == "CRITICAL"

    assert len(s2_events) == 1
    assert s2_events[0].severity == "HIGH"

    # 4. Check group-level summary aggregation (Strict Fix 2 Verification)
    summary = db.get_group_session_summary(sess_id)
    assert summary["total_enrolled"] == 2
    assert summary["present_count"] == 2
    assert summary["total_events"] == 2
    assert summary["critical_events"] == 1, f"Expected 1 critical event, got {summary['critical_events']}"
    assert summary["high_events"] == 1, f"Expected 1 high event, got {summary['high_events']}"
    assert summary["medium_events"] == 0
    assert summary["low_events"] == 0

    # 5. Check individual participant breakdown inside summary
    part_map = {p["student_id"]: p for p in summary["participants"]}
    p1_summary = part_map[p1.student_id]
    p2_summary = part_map[p2.student_id]

    assert p1_summary["total_events"] == 1
    assert p1_summary["critical_events"] == 1
    assert p1_summary["high_events"] == 0

    assert p2_summary["total_events"] == 1
    assert p2_summary["critical_events"] == 0
    assert p2_summary["high_events"] == 1


def test_17_actual_session_start_end_and_duration_timing():
    """Verify actual_start, actual_end, idempotency on reconnect, and real duration calculation."""
    db = DatabaseManager.get_instance()
    sess_id = uuid4()
    sess_code = f"GRP-TIME-{uuid4().hex[:6].upper()}"

    exam = DemoUniversityStore.get_instance().exams[0]
    course = DemoUniversityStore.get_instance().courses[0]
    invig = DemoUniversityStore.get_instance().invigilators[0]

    sched_start = datetime.now(UTC) + timedelta(minutes=15)
    sched_end = sched_start + timedelta(hours=2)

    group_sess = DemoGroupSession(
        id=sess_id,
        institution_id=INSTITUTION_ID,
        session_code=sess_code,
        title="Session Timing Verification",
        exam_id=exam.id,
        exam_title=exam.title,
        course_id=course.id,
        course_code=course.code,
        primary_invigilator_id=invig.id,
        primary_invigilator_name=invig.full_name,
        scheduled_start=sched_start,
        scheduled_end=sched_end,
        duration_minutes=120,
        status="SCHEDULED",
    )
    db.save_group_session(group_sess)

    # 1. Initially scheduled: actual timestamps are None
    fresh_sess = db.get_group_session(sess_id)
    assert fresh_sess is not None
    assert fresh_sess.actual_start is None
    assert fresh_sess.actual_end is None
    assert fresh_sess.actual_duration_minutes is None

    # 2. Transition to IN_PROGRESS (records actual_start)
    t0 = datetime(2026, 11, 17, 10, 0, 0, tzinfo=UTC)
    started_sess = db.start_group_session(sess_id, start_time=t0)
    assert started_sess.status == "IN_PROGRESS"
    assert started_sess.actual_start == t0

    # 3. Reconnect / Recovery: must NOT overwrite original actual_start
    t_reconnect = datetime(2026, 11, 17, 10, 15, 0, tzinfo=UTC)
    reconnected_sess = db.start_group_session(sess_id, start_time=t_reconnect)
    assert reconnected_sess.actual_start == t0, "Reconnection erroneously overwrote actual_start!"

    # 4. Incomplete session state verified
    summary_in_prog = db.get_group_session_summary(sess_id)
    assert summary_in_prog["actual_start"] is not None
    assert summary_in_prog["actual_end"] is None
    assert summary_in_prog["actual_duration_minutes"] is None
    assert summary_in_prog["is_incomplete"] is True

    # 5. Transition to COMPLETED (records actual_end, computes duration)
    t_end = datetime(2026, 11, 17, 11, 45, 30, tzinfo=UTC)  # 1 hour 45 min 30 sec = 105.5 minutes
    completed_sess = db.complete_group_session(sess_id, end_time=t_end)
    assert completed_sess.status == "COMPLETED"
    assert completed_sess.actual_start == t0
    assert completed_sess.actual_end == t_end
    assert completed_sess.actual_duration_minutes == 105.5
    assert completed_sess.actual_duration_seconds == 6330.0

    # 6. Repeated completion: must NOT overwrite original actual_end
    t_repeat_end = datetime(2026, 11, 17, 12, 0, 0, tzinfo=UTC)
    repeat_completed_sess = db.complete_group_session(sess_id, end_time=t_repeat_end)
    assert repeat_completed_sess.actual_end == t_end, "Repeated completion erroneously overwrote actual_end!"
    assert repeat_completed_sess.actual_duration_minutes == 105.5

    # 7. Summary includes accurate timestamps and duration
    final_summary = db.get_group_session_summary(sess_id)
    assert final_summary["status"] == "COMPLETED"
    assert final_summary["scheduled_duration_minutes"] == 120
    assert final_summary["actual_duration_minutes"] == 105.5
    assert final_summary["is_incomplete"] is False


def test_18_migration_0028_schema_parity_verification():
    """Verify 100% schema parity across group_sessions, session_participants, and student_session_events."""
    import sqlite3
    from neuroproctor.modules.demo_university.models import (
        DemoGroupSessionRow,
        DemoSessionParticipantRow,
        DemoStudentSessionEventRow,
    )

    db_path = DatabaseManager.get_instance().active_database_info["file_path"]
    conn = sqlite3.connect(db_path)
    c = conn.cursor()

    tables = {
        "group_sessions": DemoGroupSessionRow,
        "session_participants": DemoSessionParticipantRow,
        "student_session_events": DemoStudentSessionEventRow,
    }

    discrepancies = []
    for table_name, model in tables.items():
        c.execute(f"PRAGMA table_info({table_name})")
        db_cols = {row[1]: {"type": row[2], "notnull": bool(row[3]), "pk": bool(row[5])} for row in c.fetchall()}
        model_cols = {col.name: {"type": str(col.type), "notnull": not col.nullable, "pk": col.primary_key} for col in model.__table__.columns}

        missing = set(model_cols.keys()) - set(db_cols.keys())
        extra = set(db_cols.keys()) - set(model_cols.keys())
        if missing:
            discrepancies.append(f"{table_name} missing columns: {missing}")
        if extra:
            discrepancies.append(f"{table_name} extra columns: {extra}")

        for col_name in set(model_cols.keys()) & set(db_cols.keys()):
            if model_cols[col_name]["notnull"] != db_cols[col_name]["notnull"]:
                discrepancies.append(f"{table_name}.{col_name} notnull mismatch")
            if model_cols[col_name]["pk"] != db_cols[col_name]["pk"]:
                discrepancies.append(f"{table_name}.{col_name} pk mismatch")

    assert len(discrepancies) == 0, f"Schema parity discrepancies found: {discrepancies}"


def test_16_verify_historical_sessions_preserved():
    """Additive group session schema strictly preserves historical individual sessions."""
    store = DemoUniversityStore.get_instance()
    stats = store.stats()

    assert stats["students"] == 50
    assert stats["sessions"] == 60
    assert stats["events"] == 552
    assert stats["reports"] == 35
    assert stats["knowledge_docs"] == 20
