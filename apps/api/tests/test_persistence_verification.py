"""Targeted verification suite for database persistence, idempotent seeding,
restart recovery, and demo/production isolation in NeuroProctor.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select

from neuroproctor.modules.demo_university.generator import (
    INSTITUTION_ID,
    INSTITUTION_NAME,
)
from neuroproctor.modules.demo_university.models import (
    DemoInstitutionRow,
    DemoStudentRow,
)
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.demo_university.store import DemoUniversityStore
from neuroproctor.modules.rag.hybrid_retriever import HybridRAGRetriever


@pytest.fixture(autouse=True)
def ensure_clean_instances():
    """Ensure tests run against consistent database instance."""
    yield


def test_01_seed_demo_university():
    """Check 1: Seed Demo University into persistent database."""
    db = DatabaseManager.get_instance()
    store = DemoUniversityStore.get_instance(db)
    stats = store.stats()

    assert store.is_seeded is True
    assert stats["students"] == 50
    assert stats["sessions"] == 60


def test_02_verify_generated_entity_counts():
    """Check 2: Verify exact generated entity counts in persistent storage."""
    store = DemoUniversityStore.get_instance()
    stats = store.stats()

    assert stats["students"] == 50, f"Expected 50 students, got {stats['students']}"
    assert stats["invigilators"] == 10, f"Expected 10 invigilators, got {stats['invigilators']}"
    assert stats["admins"] == 5, f"Expected 5 admins, got {stats['admins']}"
    assert stats["courses"] == 15, f"Expected 15 courses, got {stats['courses']}"
    assert stats["exams"] >= 12, f"Expected at least 12 exams, got {stats['exams']}"
    assert stats["sessions"] == 60, f"Expected 60 sessions, got {stats['sessions']}"
    assert stats["events"] == 552, f"Expected 552 events, got {stats['events']}"
    assert stats["reports"] == 35, f"Expected 35 reports, got {stats['reports']}"
    assert stats["knowledge_docs"] == 20, f"Expected 20 knowledge docs, got {stats['knowledge_docs']}"


def test_03_restart_backend_and_verify_records_exist():
    """Check 3 & 4: Restart backend (clear memory) and confirm all records still exist."""
    # Simulate full process shutdown by clearing singletons
    DemoUniversityStore.reset_instance()
    DatabaseManager.reset_instance()

    # Re-instantiate as if backend just booted up
    new_store = DemoUniversityStore.get_instance()
    stats = new_store.stats()

    assert stats["students"] == 50
    assert stats["invigilators"] == 10
    assert stats["admins"] == 5
    assert stats["courses"] == 15
    assert stats["exams"] >= 12
    assert stats["sessions"] >= 60
    assert stats["events"] == 552
    assert stats["reports"] == 35
    assert stats["knowledge_docs"] == 20


def test_04_restart_again_confirm_no_duplicate_records():
    """Check 5: Restart again, re-run seed, and confirm strictly zero duplicate records."""
    DemoUniversityStore.reset_instance()
    DatabaseManager.reset_instance()

    store = DemoUniversityStore.get_instance()
    # Explicitly call seed again to test idempotency
    stats_after_reseed = store.seed(seed=42)

    assert stats_after_reseed["students"] == 50
    assert stats_after_reseed["invigilators"] == 10
    assert stats_after_reseed["courses"] == 15
    assert stats_after_reseed["exams"] == 12
    assert stats_after_reseed["sessions"] == 60
    assert stats_after_reseed["events"] == 552
    assert stats_after_reseed["reports"] == 35
    assert stats_after_reseed["knowledge_docs"] == 20


def test_05_verify_session_event_relationships():
    """Check 6: Verify foreign key integrity between sessions and AI events."""
    store = DemoUniversityStore.get_instance()
    session_1 = store.get_session_by_code("SESS-2026-001")
    assert session_1 is not None

    events_1 = store.get_events_for_session(session_1.id)
    assert len(events_1) > 0

    # Verify every event references session_1.id
    for ev in events_1:
        assert ev.session_id == session_1.id
        assert ev.is_demo is True
        assert ev.confidence >= 0.0

    # Verify chronological ordering
    offsets = [e.timestamp_offset_seconds for e in events_1]
    assert offsets == sorted(offsets), "Events must be chronologically ordered"


def test_06_verify_reports_remain_accessible():
    """Check 7: Verify session integrity reports remain accessible across restarts."""
    DemoUniversityStore.reset_instance()
    DatabaseManager.reset_instance()

    store = DemoUniversityStore.get_instance()
    session_1 = store.get_session_by_code("SESS-2026-001")
    assert session_1 is not None

    report_1 = store.get_report_for_session(session_1.id)
    assert report_1 is not None
    assert report_1.report_code.startswith("REP-")
    assert "student_info" in report_1.sections
    assert len(report_1.ai_summary) > 20


@pytest.mark.anyio
async def test_07_verify_rag_persistence_and_retrieval_after_restart():
    """Check 8: Verify RAG documents, chunks, and retrieval survive restarts."""
    store = DemoUniversityStore.get_instance()
    retriever = HybridRAGRetriever()

    # Ingest / ensure chunks are persisted
    chunk_count = await retriever.ingest_knowledge_docs(store.knowledge_docs, INSTITUTION_ID)
    assert chunk_count > 0

    # Simulate restart by clearing retriever indexes
    new_retriever = HybridRAGRetriever()
    loaded_count = new_retriever.load_persisted_chunks(INSTITUTION_ID)
    assert loaded_count == chunk_count, "Expected persisted chunks to be loaded from database"

    # Query the recovered index
    result = await new_retriever.retrieve(
        query="What is the policy for cell phones and academic integrity violations?",
        user_role="admin",
        institution_id=INSTITUTION_ID,
    )
    assert len(result.citations) > 0
    assert any(
        "phone" in c.snippet.lower()
        or "integrity" in c.snippet.lower()
        or "device" in c.snippet.lower()
        or "violation" in c.snippet.lower()
        for c in result.citations
    )


def test_08_verify_embeddings_loaded_correctly():
    """Check 9: Verify 3072-dimensional embeddings are loaded correctly from database."""
    db = DatabaseManager.get_instance()
    chunks = db.load_rag_chunks(INSTITUTION_ID)
    assert len(chunks) > 0

    for chunk in chunks:
        assert chunk.embedding is not None, f"Chunk {chunk.id} has null embedding"
        assert len(chunk.embedding) == 3072, f"Expected 3072 dimensions, got {len(chunk.embedding)}"
        assert isinstance(chunk.embedding[0], float)


def test_09_verify_demo_reset_cannot_affect_production_records():
    """Check 10: Verify demo reset deletes ONLY demo records, preserving production records."""
    db = DatabaseManager.get_instance()
    store = DemoUniversityStore.get_instance(db)

    # 1. Insert an actual "production" institution and student record
    prod_institution_id = uuid4()
    prod_student_id = uuid4()

    with db.session_scope() as session:
        # Create production institution
        prod_inst = DemoInstitutionRow(
            id=prod_institution_id,
            code="PROD_UNIV",
            display_name="Genuine Production University",
            is_demo=False,  # <--- CRITICAL: Production Record
            created_at=datetime.now(UTC),
        )
        session.add(prod_inst)

        # Create production student
        prod_student = DemoStudentRow(
            id=prod_student_id,
            institution_id=prod_institution_id,
            student_number="PROD-STU-9999",
            full_name="Dr. Real Production Student",
            email="real.student@production.edu",
            department="Medicine",
            program="Doctor of Medicine",
            year_of_study=4,
            biometric_enrolled=True,
            compliance_rating=0.99,
            enrolled_at=datetime.now(UTC),
            is_demo=False,  # <--- CRITICAL: Production Record
        )
        session.add(prod_student)

    # 2. Execute full demo reset
    store.reset()

    # 3. Assert production record still exists completely intact!
    with db.session_scope() as session:
        preserved_student = session.get(DemoStudentRow, prod_student_id)
        assert preserved_student is not None, "Production student was erroneously wiped by demo reset!"
        assert preserved_student.is_demo is False
        assert preserved_student.full_name == "Dr. Real Production Student"

        preserved_inst = session.get(DemoInstitutionRow, prod_institution_id)
        assert preserved_inst is not None, "Production institution was erroneously wiped by demo reset!"
        assert preserved_inst.is_demo is False

        # Cleanup test production record
        session.delete(preserved_student)
        session.delete(preserved_inst)


def test_10_verify_store_integrity_validation():
    """Verification helper: store.verify() passes with 0 errors."""
    store = DemoUniversityStore.get_instance()
    res = store.verify()
    assert res["is_valid"] is True, f"Store validation failed with errors: {res['errors']}"
    assert len(res["errors"]) == 0


def test_11_demo_reset_security_unauthenticated_and_unauthorized():
    """Check 11: Demo reset endpoint rejects unauthenticated and non-admin requests."""
    from unittest.mock import MagicMock
    from fastapi.testclient import TestClient
    from neuroproctor.common.config import Settings
    from neuroproctor.main import create_app
    from neuroproctor.modules.identity.models import UserSession
    from neuroproctor.modules.identity.service import IdentityService
    from neuroproctor.modules.identity.store import InMemoryIdentityStore, _key

    # 1. Unauthenticated reset (no role or credentials)
    app = create_app(Settings(environment="test"))
    store = InMemoryIdentityStore()
    mock_provider = MagicMock()
    app.state.identity_service = IdentityService(store, mock_provider, transaction_ttl=300, session_ttl=3600)
    client = TestClient(app, raise_server_exceptions=False)

    res_no_auth = client.post("/api/v1/demo/reset")
    assert res_no_auth.status_code == 401
    assert res_no_auth.json()["code"] == "AUTHENTICATION_REQUIRED"

    # 2. Student role attempting reset with authentic student session
    now = int(datetime.now(UTC).timestamp())
    student_sess = UserSession(
        session_id="token_student_123",
        csrf_token="csrf_safe",
        issuer="https://auth.univ.edu",
        subject="student_123",
        display_name="Student",
        email="student@univ.edu",
        authenticated_at=now - 100,
        expires_at=now + 3600,
    )
    store._sessions[_key("session", student_sess.session_id)] = student_sess
    res_student = client.post(
        "/api/v1/demo/reset",
        headers={"Authorization": f"Bearer {student_sess.session_id}"},
    )
    assert res_student.status_code == 403
    assert res_student.json()["code"] == "ACCESS_DENIED"

    # 3. Invigilator role attempting reset with authentic invigilator session
    invig_sess = UserSession(
        session_id="token_invigilator_123",
        csrf_token="csrf_safe",
        issuer="https://auth.univ.edu",
        subject="invigilator_123",
        display_name="Invigilator",
        email="invigilator@univ.edu",
        authenticated_at=now - 100,
        expires_at=now + 3600,
    )
    store._sessions[_key("session", invig_sess.session_id)] = invig_sess
    res_invig = client.post(
        "/api/v1/demo/reset",
        headers={"Authorization": f"Bearer {invig_sess.session_id}"},
    )
    assert res_invig.status_code == 403
    assert res_invig.json()["code"] == "ACCESS_DENIED"


def test_12_demo_reset_security_cross_institution_protection():
    """Check 12: Demo reset blocks cross-institution reset attempts."""
    from unittest.mock import MagicMock
    from fastapi.testclient import TestClient
    from neuroproctor.common.config import Settings
    from neuroproctor.main import create_app
    from neuroproctor.modules.identity.models import UserSession
    from neuroproctor.modules.identity.service import IdentityService
    from neuroproctor.modules.identity.store import InMemoryIdentityStore, _key

    app = create_app(Settings(environment="test"))
    store = InMemoryIdentityStore()
    now = int(datetime.now(UTC).timestamp())
    admin_sess = UserSession(
        session_id="token_admin_cross",
        csrf_token="csrf_safe",
        issuer="https://auth.univ.edu",
        subject="admin_cross",
        display_name="Admin",
        email="admin@univ.edu",
        authenticated_at=now - 100,
        expires_at=now + 3600,
    )
    store._sessions[_key("session", admin_sess.session_id)] = admin_sess
    app.state.identity_service = IdentityService(store, MagicMock(), transaction_ttl=300, session_ttl=3600)
    client = TestClient(app, raise_server_exceptions=False)
    foreign_institution = str(uuid4())

    res = client.post(
        f"/api/v1/demo/reset?institution_id={foreign_institution}",
        headers={"Authorization": f"Bearer {admin_sess.session_id}"},
    )
    assert res.status_code == 403
    assert res.json()["code"] == "CROSS_TENANT_DENIED"


def test_13_demo_reset_production_environment_gate(monkeypatch):
    """Check 13: Demo reset is completely rejected when environment is production."""
    from unittest.mock import MagicMock
    from fastapi.testclient import TestClient
    from neuroproctor.common.config import Settings
    from neuroproctor.main import create_app
    from neuroproctor.modules.identity.models import UserSession
    from neuroproctor.modules.identity.service import IdentityService
    from neuroproctor.modules.identity.store import InMemoryIdentityStore, _key

    app = create_app(Settings(environment="test"))
    store = InMemoryIdentityStore()
    now = int(datetime.now(UTC).timestamp())
    admin_sess = UserSession(
        session_id="token_admin_prod",
        csrf_token="csrf_safe",
        issuer="https://auth.univ.edu",
        subject="admin_prod",
        display_name="Admin",
        email="admin@univ.edu",
        authenticated_at=now - 100,
        expires_at=now + 3600,
    )
    store._sessions[_key("session", admin_sess.session_id)] = admin_sess
    app.state.identity_service = IdentityService(store, MagicMock(), transaction_ttl=300, session_ttl=3600)

    monkeypatch.setenv("NEUROPROCTOR_ENVIRONMENT", "production")
    client = TestClient(app, raise_server_exceptions=False)

    res = client.post(
        "/api/v1/demo/reset",
        headers={"Authorization": f"Bearer {admin_sess.session_id}"},
    )
    assert res.status_code == 403
    assert res.json()["code"] == "PRODUCTION_FORBIDDEN"
    assert "DEMO_RESET_DISABLED_IN_PRODUCTION" in res.json()["message"]


def test_14_demo_reset_authorized_admin_succeeds():
    """Check 14: Authorized administrator can reset demo university successfully."""
    from unittest.mock import MagicMock
    from fastapi.testclient import TestClient
    from neuroproctor.common.config import Settings
    from neuroproctor.main import create_app
    from neuroproctor.modules.identity.models import UserSession
    from neuroproctor.modules.identity.service import IdentityService
    from neuroproctor.modules.identity.store import InMemoryIdentityStore, _key

    app = create_app(Settings(environment="test"))
    store = InMemoryIdentityStore()
    now = int(datetime.now(UTC).timestamp())
    admin_sess = UserSession(
        session_id="token_admin_success",
        csrf_token="csrf_safe",
        issuer="https://auth.univ.edu",
        subject="admin_success",
        display_name="Admin",
        email="admin@univ.edu",
        authenticated_at=now - 100,
        expires_at=now + 3600,
    )
    store._sessions[_key("session", admin_sess.session_id)] = admin_sess
    app.state.identity_service = IdentityService(store, MagicMock(), transaction_ttl=300, session_ttl=3600)
    client = TestClient(app, raise_server_exceptions=False)

    res = client.post(
        "/api/v1/demo/reset",
        headers={"Authorization": f"Bearer {admin_sess.session_id}"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "SUCCESS"
    assert data["stats"]["students"] == 50
    assert data["stats"]["sessions"] == 60


@pytest.mark.anyio
async def test_15_rag_cross_institution_isolation():
    """Check 15: Cross-institution RAG retrieval returns zero results."""
    store = DemoUniversityStore.get_instance()
    retriever = HybridRAGRetriever()
    await retriever.ingest_knowledge_docs(store.knowledge_docs, INSTITUTION_ID)

    # 1. Query with legitimate demo institution ID -> returns results
    legit_result = await retriever.retrieve(
        query="What is the policy for cell phones and academic integrity violations?",
        user_role="admin",
        institution_id=INSTITUTION_ID,
    )
    assert len(legit_result.citations) > 0

    # 2. Query with completely different foreign institution ID -> returns 0 results
    foreign_inst_id = uuid4()
    foreign_result = await retriever.retrieve(
        query="What is the policy for cell phones and academic integrity violations?",
        user_role="admin",
        institution_id=foreign_inst_id,
    )
    assert len(foreign_result.citations) == 0, "Cross-institution leakage detected in RAG retriever!"

