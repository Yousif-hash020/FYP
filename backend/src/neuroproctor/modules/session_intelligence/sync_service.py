"""Idempotent Session Lifecycle Synchronization Service for Session-Based RAG.

Synchronizes persisted examination session transitions (LIVE, COMPLETED, CANCELLED, attendance reviews)
into the RAG store, updates in-memory indexes deterministically without duplicates, invalidates stale
RAG/LLM caches immediately, and retains safe retry entries if indexing fails.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Callable
from uuid import NAMESPACE_DNS, UUID, uuid5

from sqlalchemy import and_, or_, select

from neuroproctor.modules.alerts.models import InvigilatorAlertRow
from neuroproctor.modules.demo_university.models import DemoGroupSessionRow, RAGKnowledgeChunkRow
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.rag.contracts import DocumentChunk
from neuroproctor.modules.session_intelligence.session_qa_service import ExamSessionIntelligenceService

logger = logging.getLogger("neuroproctor.session_sync")


class SessionRAGSyncService:
    """Synchronizes finalized group examination state into Session RAG safely and idempotently."""

    _instance: SessionRAGSyncService | None = None

    def __init__(self, db_manager: DatabaseManager | None = None) -> None:
        self.db = db_manager or DatabaseManager.get_instance()
        self._qa_helper = ExamSessionIntelligenceService(db_manager=self.db)
        self._system_rag: Any = None
        self._session_hybrid: Any = None
        self._gemini_client: Any = None
        self._pending_retries: dict[UUID, dict[str, Any]] = {}
        self._synced_versions: dict[UUID, str] = {}

    @classmethod
    def get_instance(cls) -> SessionRAGSyncService:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def attach_runtime(
        self,
        system_rag: Any = None,
        session_hybrid: Any = None,
        gemini_client: Any = None,
    ) -> None:
        """Register active RAG/LLM components for automatic cache invalidation and in-memory upsert."""
        if system_rag is not None:
            self._system_rag = system_rag
        if session_hybrid is not None:
            self._session_hybrid = session_hybrid
        if gemini_client is not None:
            self._gemini_client = gemini_client

    def invalidate_all_caches(self) -> None:
        """Clear stale query, session-index, and LLM caches after any session state transition."""
        if self._system_rag is not None:
            try:
                self._system_rag._query_cache.clear()
            except Exception as exc:
                logger.warning("Failed clearing HybridRAG query cache: %s", exc)
        if self._session_hybrid is not None:
            try:
                self._session_hybrid.invalidate_cache()
            except Exception as exc:
                logger.warning("Failed clearing SessionHybridRetriever cache: %s", exc)
        if self._gemini_client is not None:
            try:
                self._gemini_client.clear_cache()
            except Exception as exc:
                logger.warning("Failed clearing GeminiClient response cache: %s", exc)

    def get_pending_retries(self) -> list[dict[str, Any]]:
        """Return sessions whose RAG indexing failed and await retry."""
        return [dict(v) for v in self._pending_retries.values()]

    def sync_group_session(
        self,
        institution_id: UUID,
        session_id: UUID,
        index_hook: Callable[[DocumentChunk], None] | None = None,
    ) -> dict[str, Any]:
        """Synchronize latest persisted DB session state, attendance, and alerts into RAG idempotently.

        Guarantees:
        - Always reads committed/persisted state (COMPLETED sessions never remain LIVE).
        - Invalidates all stale caches unconditionally before returning.
        - Upserts by deterministic (institution_id, doc_id, chunk_index=0) so repeat runs produce 0 duplicates.
        - Retains DB state and queues retry safely if downstream indexing raises an exception.
        """
        self.invalidate_all_caches()

        with self.db.session_scope() as session:
            gs = session.scalar(
                select(DemoGroupSessionRow).where(
                    DemoGroupSessionRow.institution_id == institution_id,
                    DemoGroupSessionRow.id == session_id,
                )
            )
            if gs is None:
                return {"status": "SKIPPED_NOT_FOUND", "session_id": str(session_id)}

            att = self._qa_helper._build_session_attendance_breakdown(session, gs)
            alerts = session.scalars(
                select(InvigilatorAlertRow).where(
                    or_(
                        InvigilatorAlertRow.group_session_id == gs.id,
                        and_(
                            InvigilatorAlertRow.group_session_id.is_(None),
                            InvigilatorAlertRow.exam_id == gs.exam_id,
                        ),
                    )
                )
            ).all()

            phone_cnt = sum(1 for a in alerts if a.alert_type == "PHONE_DETECTED")
            mismatch_cnt = sum(1 for a in alerts if a.alert_type == "IDENTITY_MISMATCH")
            crit_cnt = sum(1 for a in alerts if (a.severity or "").upper() == "CRITICAL")
            high_cnt = sum(1 for a in alerts if (a.severity or "").upper() == "HIGH")

            tz = gs.timezone or "UTC"
            sched_s = self._qa_helper._format_dt(gs.scheduled_start, tz)
            sched_e = self._qa_helper._format_dt(gs.scheduled_end, tz)
            act_s = self._qa_helper._format_dt(gs.actual_start, tz) if gs.actual_start else "Not started"
            act_e = self._qa_helper._format_dt(gs.actual_end, tz) if gs.actual_end else "Not concluded"

            absent_names = ", ".join(f"{r['name']} ({r['roll_number']})" for r in att.confirmed_absent) or "None"
            present_names = ", ".join(f"{r['name']} ({r['roll_number']})" for r in att.present_verified) or "None"
            review_names = ", ".join(f"{r['name']} ({r['roll_number']})" for r in att.present_unverified) or "None"

            doc_id = f"GS-SYNC-{gs.session_code}"
            chunk_uuid = uuid5(NAMESPACE_DNS, f"neuroproctor:gs-sync:{gs.institution_id}:{gs.session_code}")
            title = f"Session Record {gs.session_code}: {gs.title} [{gs.status}]"
            content = (
                f"Session {gs.session_code} ({gs.course_code} - {gs.title}). "
                f"Current status: {gs.status}. Duty assignment: {gs.assignment_status} ({gs.primary_invigilator_name}). "
                f"Scheduled window: {sched_s} to {sched_e}. Actual window: {act_s} to {act_e}. "
                f"Attendance registered: {att.total_registered}; Present verified: {len(att.present_verified)} [{present_names}]; "
                f"Present needs review: {len(att.present_unverified)} [{review_names}]; "
                f"Confirmed absent: {len(att.confirmed_absent)} [{absent_names}]; "
                f"Unverified: {len(att.unknown_unverified)}. "
                f"Alerts: {len(alerts)} total (Critical: {crit_cnt}, High: {high_cnt}, Phone detections: {phone_cnt}, Identity mismatches: {mismatch_cnt})."
            )

            try:
                embedding_vec: list[float] | None = None
                if self._gemini_client is not None and hasattr(self._gemini_client, "mock_provider"):
                    embedding_vec = self._gemini_client.mock_provider.embed_content(content)

                chunk = DocumentChunk(
                    id=chunk_uuid,
                    doc_id=doc_id,
                    chunk_index=0,
                    title=title,
                    category="session_lifecycle_record",
                    scope="invigilator",
                    institution_id=gs.institution_id,
                    session_id=gs.id,
                    session_code=gs.session_code,
                    content=content,
                    embedding=embedding_vec,
                )

                if index_hook is not None:
                    index_hook(chunk)

                # Idempotent UPSERT by unique (institution_id, doc_id, chunk_index=0)
                existing_row = session.scalar(
                    select(RAGKnowledgeChunkRow).where(
                        RAGKnowledgeChunkRow.institution_id == gs.institution_id,
                        RAGKnowledgeChunkRow.doc_id == doc_id,
                        RAGKnowledgeChunkRow.chunk_index == 0,
                    )
                )
                now_utc = datetime.now(timezone.utc)
                if existing_row is not None:
                    existing_row.title = title[:200]
                    existing_row.content = content
                    existing_row.embedding = embedding_vec
                    existing_row.created_at = now_utc
                    chunk.id = existing_row.id
                    upsert_action = "UPDATED"
                else:
                    session.add(
                        RAGKnowledgeChunkRow(
                            id=chunk_uuid,
                            institution_id=gs.institution_id,
                            doc_id=doc_id,
                            chunk_index=0,
                            title=title[:200],
                            category="session_lifecycle_record",
                            scope="invigilator",
                            content=content,
                            embedding=embedding_vec,
                            is_demo=gs.is_demo,
                            created_at=now_utc,
                        )
                    )
                    upsert_action = "INSERTED"

                if self._system_rag is not None:
                    self._system_rag.upsert_chunk(chunk)

                self._pending_retries.pop(gs.id, None)
                self._synced_versions[gs.id] = f"{gs.status}:{act_e}:{att.total_registered}"
                self.invalidate_all_caches()

                logger.info(
                    "SESSION_RAG_SYNC [SUCCESS]: session=%s status=%s action=%s doc_id=%s alerts=%d",
                    gs.session_code,
                    gs.status,
                    upsert_action,
                    doc_id,
                    len(alerts),
                )
                return {
                    "status": "SYNCED",
                    "action": upsert_action,
                    "session_id": str(gs.id),
                    "session_code": gs.session_code,
                    "session_status": gs.status,
                    "doc_id": doc_id,
                    "alerts_count": len(alerts),
                }
            except Exception as exc:
                prev_attempts = self._pending_retries.get(gs.id, {}).get("attempts", 0)
                self._pending_retries[gs.id] = {
                    "session_id": gs.id,
                    "institution_id": gs.institution_id,
                    "session_code": gs.session_code,
                    "session_status": gs.status,
                    "error": str(exc),
                    "attempts": prev_attempts + 1,
                    "failed_at": datetime.now(timezone.utc).isoformat(),
                }
                self.invalidate_all_caches()
                logger.error(
                    "SESSION_RAG_SYNC [FAILED_QUEUED_RETRY]: session=%s status=%s error=%s",
                    gs.session_code,
                    gs.status,
                    exc,
                    exc_info=True,
                )
                return {
                    "status": "RETRY_QUEUED",
                    "session_id": str(gs.id),
                    "session_code": gs.session_code,
                    "session_status": gs.status,
                    "error": str(exc),
                }

    def retry_pending_syncs(self) -> list[dict[str, Any]]:
        """Safely retry all sessions whose RAG indexing previously failed."""
        pending = list(self._pending_retries.values())
        results: list[dict[str, Any]] = []
        for entry in pending:
            res = self.sync_group_session(
                institution_id=entry["institution_id"],
                session_id=entry["session_id"],
            )
            results.append(res)
        return results
