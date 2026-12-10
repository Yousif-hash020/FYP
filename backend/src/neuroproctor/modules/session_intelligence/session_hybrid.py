"""Hybrid Retrieval Engine for Session-Based RAG (Events, Video Timeline, Alerts & Metadata).

Replaces brittle single-branch keyword matching with BM25 lexical scoring, synonym expansion,
typo tolerance, exact category count aggregation, and strict session/tenant isolation.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID, uuid5, NAMESPACE_DNS

from neuroproctor.modules.demo_university.models import DemoAIEvent, DemoSession
from neuroproctor.modules.demo_university.store import DemoUniversityStore
from neuroproctor.modules.rag.bm25 import BM25Index
from neuroproctor.modules.rag.contracts import DocumentChunk
from neuroproctor.modules.rag.query_optimizer import AnalyzedQuery, QueryOptimizer, stem_token
from neuroproctor.modules.session_intelligence.contracts import EventCitation
from neuroproctor.modules.session_intelligence.video_index import (
    VideoSegmentIndexer,
    format_timecode,
)

logger = logging.getLogger("neuroproctor.session_hybrid")

# Map telemetry categories to canonical search aliases and human descriptions.
CATEGORY_LABELS: dict[str, str] = {
    "phone_detected": "Unauthorized Mobile Phone Device phone cell mobile smartphone yolo11n",
    "multiple_persons": "Multiple People Persons Faces Second Person Bystander Crowd",
    "face_presence": "Face Absence Missing Left Desk Unattended Absent Candidate face_presence",
    "face_verification": "Face Identity Biometric Verification Match Mismatch ArcFace face_verification",
    "gaze_deviation": "Eye Gaze Looking Away Diversion Distraction Glancing Screen L2CS gaze_deviation",
    "head_pose_deviation": "Head Pose Movement Turning Yaw Pitch Roll 6DRepNet Distraction head_pose_deviation",
    "presentation_attack": "Anti-Spoofing Liveness Presentation Attack Photo Replay Deepfake PAD presentation_attack",
    "camera_dropout": "Camera Disconnect Dropout Network Webcam Video Feed Drop WebRTC camera_dropout",
}

SUSPICIOUS_CATEGORIES: frozenset[str] = frozenset({
    "phone_detected",
    "multiple_persons",
    "face_presence",
    "gaze_deviation",
    "head_pose_deviation",
    "presentation_attack",
    "camera_dropout",
})


@dataclass
class SessionRetrievalResult:
    """Structured output returned by Session-Based RAG retrieval."""

    status: str  # "FOUND" | "NOT_FOUND" | "OUT_OF_CONTEXT" | "ACCESS_DENIED" | "CROSS_TENANT_DENIED" | "NO_DATA"
    session: DemoSession | None = None
    session_code: str = "NONE"
    student_name: str = "Unknown"
    exam_title: str = "Unknown"
    relevance_score: float = 0.0
    has_relevant_evidence: bool = False
    citations: list[EventCitation] = field(default_factory=list)
    matched_snippets: list[dict] = field(default_factory=list)
    category_counts: dict[str, int] = field(default_factory=dict)
    matched_events_summary: str = ""
    answer_hint: str = ""
    compliance_score: float = 0.0
    human_review_status: str = "PENDING_REVIEW"


def is_purely_conceptual_question(analyzed: AnalyzedQuery) -> bool:
    """Detect general definitional/conceptual questions that do not request session data."""
    if analyzed.is_count_query:
        return False
    q = analyzed.corrected_query
    if re.search(r"\b(gs-[a-z0-9_-]+|sess-[a-z0-9_-]+|session\s+#?:?\s*[a-z0-9_-]*\d+[a-z0-9_-]*)\b", q, re.IGNORECASE):
        return False
    if not re.match(r"^(what is|what are|define|explain|how does|how do|describe|difference between)\b", q):
        return False
    telemetry_indicators = {
        "session", "sessions", "student", "students", "candidate", "candidates",
        "occurred", "flagged", "triggered", "alert", "alerts", "timecode",
        "timestamp", "attendance", "attended", "present", "absent", "canceled",
        "cancelled", "declined", "reassigned", "invigilator", "compliance",
        "yesterday", "today", "tomorrow", "recorded", "logged", "event", "events",
    }
    return not bool(set(analyzed.core_keywords) & telemetry_indicators)


class SessionHybridRetriever:
    """Hybrid BM25 + keyword/synonym/typo-tolerant retriever over examination sessions."""

    def __init__(
        self,
        store: DemoUniversityStore | None = None,
        indexer: VideoSegmentIndexer | None = None,
    ) -> None:
        self.store = store or DemoUniversityStore.get_instance()
        self.indexer = indexer or VideoSegmentIndexer()
        self.query_optimizer = QueryOptimizer()
        self._session_indexes: dict[tuple[UUID, int], tuple[BM25Index, dict[UUID, DemoAIEvent]]] = {}

    def invalidate_cache(self) -> None:
        """Clear cached per-session BM25 indexes after lifecycle transitions."""
        self._session_indexes.clear()

    def _get_or_build_session_index(
        self,
        session: DemoSession,
        events: list[DemoAIEvent],
    ) -> tuple[BM25Index, dict[UUID, DemoAIEvent]]:
        """Build or reuse a cached BM25 index for a single examination session."""
        cache_key = (session.id, len(events))
        cached = self._session_indexes.get(cache_key)
        if cached is not None:
            return cached

        bm25 = BM25Index()
        event_by_chunk_id: dict[UUID, DemoAIEvent] = {}
        chunks: list[DocumentChunk] = []

        # 1. Index individual telemetry events (strictly scoped to this session & student)
        for idx, ev in enumerate(events):
            aliases = CATEGORY_LABELS.get(ev.category, ev.category.replace("_", " "))
            timecode = format_timecode(ev.timestamp_offset_seconds)
            susp_tag = (
                "suspicious anomaly flagged violation alert"
                if (ev.severity in ("MEDIUM", "HIGH", "CRITICAL") or ev.category in SUSPICIOUS_CATEGORIES)
                else "normal routine verification check"
            )
            content = (
                f"Session {session.session_code} telemetry event {ev.event_code} at timecode {timecode}. "
                f"Student {session.student_name} ({session.student_number}) exam {session.exam_title} ({session.course_code}). "
                f"Category: {ev.category} ({aliases}). Severity: {ev.severity}. "
                f"Confidence: {ev.confidence:.2f}. Classification: {susp_tag}. "
                f"Observation: {ev.description}"
            )
            chunk_id = uuid5(NAMESPACE_DNS, f"{session.id}:{ev.event_code}")
            chunks.append(
                DocumentChunk(
                    id=chunk_id,
                    doc_id=ev.event_code,
                    chunk_index=idx,
                    title=f"Event {ev.event_code}: {ev.category} [{ev.severity}] ({timecode})",
                    category=ev.category,
                    scope="invigilator",
                    institution_id=session.institution_id,
                    session_id=session.id,
                    session_code=session.session_code,
                    student_id=session.student_id,
                    student_number=session.student_number,
                    event_code=ev.event_code,
                    content=content,
                )
            )
            event_by_chunk_id[chunk_id] = ev

        # 2. Index 30-second video timeline segments that contain events or anomalies
        timeline = self.indexer.build_video_timeline(session, events)
        for seg in timeline:
            if not seg.event_ids:
                continue
            seg_id = uuid5(NAMESPACE_DNS, f"{session.id}:seg:{seg.segment_index}")
            cats = " ".join(CATEGORY_LABELS.get(cat, cat) for cat in seg.event_categories)
            content = (
                f"Video segment {seg.start_timecode} to {seg.end_timecode} in session {session.session_code} "
                f"for {session.student_name}. Activity level: {seg.activity_level}. "
                f"Categories: {cats}. Events: {', '.join(seg.event_ids)}. Summary: {seg.visual_summary}"
            )
            chunks.append(
                DocumentChunk(
                    id=seg_id,
                    doc_id=f"{session.session_code}-SEG-{seg.segment_index}",
                    chunk_index=seg.segment_index,
                    title=f"Timeline Segment {seg.start_timecode}-{seg.end_timecode} ({seg.activity_level})",
                    category="video_timeline_segment",
                    scope="invigilator",
                    institution_id=session.institution_id,
                    session_id=session.id,
                    session_code=session.session_code,
                    student_id=session.student_id,
                    student_number=session.student_number,
                    content=content,
                )
            )

        # 3. Index session-level summary record
        summary_id = uuid5(NAMESPACE_DNS, f"{session.id}:summary")
        cat_counts: dict[str, int] = {}
        for ev in events:
            cat_counts[ev.category] = cat_counts.get(ev.category, 0) + 1
        counts_str = ", ".join(f"{k}: {v}" for k, v in sorted(cat_counts.items()))
        report = self.store.get_report_for_session(session.id)
        report_snippet = f" Report {report.report_code}: {report.ai_summary}" if report else ""
        summary_text = (
            f"Session {session.session_code} summary for student {session.student_name} ({session.student_number}) "
            f"in {session.exam_title} ({session.course_code}). Status: {session.status}. Scenario: {session.scenario_type}. "
            f"Compliance score: {session.compliance_score*100:.1f}%. Duration: {session.duration_seconds/60:.0f} minutes. "
            f"Total events: {session.total_events}. Critical events: {session.critical_events}. "
            f"Review status: {session.human_review_status}. Event counts: {counts_str}.{report_snippet}"
        )
        chunks.append(
            DocumentChunk(
                id=summary_id,
                doc_id=f"{session.session_code}-SUMMARY",
                chunk_index=0,
                title=f"Session Summary {session.session_code}: {session.student_name} ({session.scenario_type})",
                category="session_summary",
                scope="invigilator",
                institution_id=session.institution_id,
                session_id=session.id,
                session_code=session.session_code,
                student_id=session.student_id,
                student_number=session.student_number,
                content=summary_text,
            )
        )

        bm25.add_chunks(chunks)
        self.query_optimizer.register_vocabulary(bm25.doc_freqs.keys())
        self._session_indexes[cache_key] = (bm25, event_by_chunk_id)
        return bm25, event_by_chunk_id

    def resolve_target_session(
        self,
        analyzed: AnalyzedQuery,
        session_id: UUID | None = None,
        session_code: str | None = None,
        institution_id: UUID | None = None,
        user_role: str = "invigilator",
        invigilator_id: UUID | None = None,
        invigilator_ids: list[UUID] | None = None,
        student_id: UUID | None = None,
    ) -> tuple[str, DemoSession | None, str]:
        """Resolve an authorized session strictly without leaking across students or tenants."""
        eff_inst = institution_id or self.store.institution_id
        explicit_ref = session_code or (str(session_id) if session_id else None) or analyzed.session_reference
        check_invig_ids = list(invigilator_ids or [])
        if invigilator_id and invigilator_id not in check_invig_ids:
            check_invig_ids.append(invigilator_id)

        session: DemoSession | None = None
        if session_id is not None:
            session = self.store.get_session_by_id(session_id)
        elif session_code:
            session = self.store.get_session_by_code(session_code.upper())
        elif analyzed.session_reference:
            ref = analyzed.session_reference.upper()
            session = self.store.get_session_by_code(ref)
            if session is None and ref.isdigit():
                mapped_code = f"SESS-2026-{int(ref):03d}"
                session = self.store.get_session_by_code(mapped_code)
            if session is None:
                try:
                    session = self.store.get_session_by_id(UUID(analyzed.session_reference))
                except Exception:
                    session = None

        if explicit_ref and session is None:
            return "NOT_FOUND", None, str(explicit_ref)

        if session is None:
            candidates = [s for s in self.store.sessions if s.institution_id == eff_inst]
            if user_role == "student":
                if student_id is None:
                    return "ACCESS_DENIED", None, "RESTRICTED"
                candidates = [s for s in candidates if s.student_id == student_id]
            elif user_role == "invigilator" and check_invig_ids:
                candidates = [
                    s for s in candidates
                    if any(self.store.is_invigilator_authorized_for_session(uid, s.id) for uid in check_invig_ids)
                ]
            if not candidates:
                return "NO_DATA", None, "NONE"
            return "MULTI_AUTHORIZED", candidates[0], candidates[0].session_code

        if institution_id is not None and session.institution_id != institution_id:
            return "CROSS_TENANT_DENIED", session, session.session_code
        if user_role == "student":
            if student_id is None or session.student_id != student_id:
                return "ACCESS_DENIED", session, session.session_code
        elif user_role == "invigilator" and check_invig_ids:
            if not any(self.store.is_invigilator_authorized_for_session(uid, session.id) for uid in check_invig_ids):
                return "ACCESS_DENIED", session, session.session_code

        return "FOUND", session, session.session_code

    def _authorized_candidate_sessions(
        self,
        institution_id: UUID,
        user_role: str,
        invigilator_ids: list[UUID],
        student_id: UUID | None,
    ) -> list[DemoSession]:
        sessions = [s for s in self.store.sessions if s.institution_id == institution_id]
        if user_role == "student":
            return [s for s in sessions if student_id is not None and s.student_id == student_id]
        if user_role == "invigilator" and invigilator_ids:
            return [
                s for s in sessions
                if any(self.store.is_invigilator_authorized_for_session(uid, s.id) for uid in invigilator_ids)
            ]
        return sessions

    def retrieve(
        self,
        question: str,
        analyzed: AnalyzedQuery | None = None,
        session_id: UUID | None = None,
        session_code: str | None = None,
        user_role: str = "invigilator",
        invigilator_id: UUID | None = None,
        invigilator_ids: list[UUID] | None = None,
        student_id: UUID | None = None,
        institution_id: UUID | None = None,
        time_window_start: float | None = None,
        time_window_end: float | None = None,
        top_k: int = 8,
    ) -> SessionRetrievalResult:
        """Execute hybrid session retrieval with strict isolation and calibrated relevance."""
        eff_inst = institution_id or self.store.institution_id
        if analyzed is None:
            analyzed = self.query_optimizer.analyze(question, explicit_session_code=session_code)

        if analyzed.is_aggregate_query:
            return SessionRetrievalResult(
                status="DELEGATE_TO_AGGREGATE",
                session_code="AGGREGATE",
                human_review_status="AGGREGATE_ANALYTICS",
                relevance_score=0.0,
                has_relevant_evidence=False,
            )

        check_invig_ids = list(invigilator_ids or [])
        if invigilator_id and invigilator_id not in check_invig_ids:
            check_invig_ids.append(invigilator_id)

        status, target_sess, resolved_code = self.resolve_target_session(
            analyzed=analyzed,
            session_id=session_id,
            session_code=session_code,
            institution_id=eff_inst,
            user_role=user_role,
            invigilator_id=invigilator_id,
            invigilator_ids=check_invig_ids,
            student_id=student_id,
        )

        if status == "CROSS_TENANT_DENIED":
            return SessionRetrievalResult(
                status="CROSS_TENANT_DENIED",
                session_code=resolved_code,
                student_name="Restricted",
                exam_title="Restricted",
                human_review_status="CROSS_TENANT_DENIED",
                answer_hint=f"Cross-institution access denied: Session '{resolved_code}' belongs to another institution.",
            )

        if status == "ACCESS_DENIED":
            return SessionRetrievalResult(
                status="ACCESS_DENIED",
                session_code=resolved_code,
                student_name="Restricted",
                exam_title=target_sess.exam_title if target_sess else "Restricted",
                human_review_status="ACCESS_DENIED",
                answer_hint=f"Access Denied: You are not authorized to access examination session '{resolved_code}'.",
            )

        if status == "NOT_FOUND":
            return SessionRetrievalResult(
                status="NOT_FOUND",
                session_code=resolved_code,
                student_name="Unknown",
                exam_title="Unknown",
                human_review_status="NOT_FOUND",
                relevance_score=0.0,
                has_relevant_evidence=False,
                answer_hint=f"Examination session '{resolved_code}' was not found in authorized records.",
            )

        if status == "NO_DATA" or target_sess is None:
            return SessionRetrievalResult(
                status="NO_DATA",
                session_code="NONE",
                human_review_status="NO_DATA",
                relevance_score=0.0,
                has_relevant_evidence=False,
                answer_hint="No authorized examination session records are available for analysis.",
            )

        # If conceptual/definitional query ("What is face recognition?") with no session reference,
        # evaluate gently without falsely claiming routine telemetry answers a system question.
        conceptual = is_purely_conceptual_question(analyzed)

        # Determine sessions to search (explicit single session OR authorized scope)
        if status == "FOUND":
            search_sessions = [target_sess]
        else:
            auth_list = self._authorized_candidate_sessions(eff_inst, user_role, check_invig_ids, student_id)
            # Search active/primary session plus top scenario-matching authorized sessions (bounded for speed)
            search_sessions = self._select_candidate_sessions(analyzed, auth_list, max_sessions=5)
            target_sess = search_sessions[0] if search_sessions else target_sess

        weighted_terms = analyzed.build_weighted_terms()
        all_hits: list[tuple[DemoSession, float, DocumentChunk, DemoAIEvent | None, list[str]]] = []

        for sess in search_sessions:
            events = self.store.get_events_for_session(sess.id)
            if time_window_start is not None or time_window_end is not None:
                t_start = time_window_start or 0.0
                t_end = time_window_end or sess.duration_seconds
                events = [e for e in events if t_start <= e.timestamp_offset_seconds <= t_end]

            bm25, ev_map = self._get_or_build_session_index(sess, events)
            hits = bm25.search_with_signals(
                query=question,
                institution_id=sess.institution_id,
                top_k=max(top_k, 10),
                allowed_scopes={"invigilator"},
                session_code=sess.session_code,
                student_id=sess.student_id,
                analyzed=analyzed,
            )
            for hit in hits:
                score = hit.calibrated_score
                ev = ev_map.get(hit.chunk.id)
                # Down-weight routine INFO checks on conceptual or anomaly queries unless explicitly asked
                if ev is not None and ev.severity == "INFO" and any(
                    k in weighted_terms for k in ("suspicious", "anomaly", "critical", "violation", "cheating", "away", "gaze", "phone")
                ):
                    score *= 0.45
                if conceptual:
                    score *= 0.20
                all_hits.append((sess, round(score, 4), hit.chunk, ev, hit.matched_keywords))

        all_hits.sort(key=lambda item: item[1], reverse=True)
        # Keep genuinely relevant hits above calibrated threshold
        min_thresh = 0.17 if not conceptual else 0.35
        relevant_hits = [h for h in all_hits if h[1] >= min_thresh]

        # Re-anchor primary target_sess to best matching authorized session if no explicit session was named
        if status != "FOUND" and relevant_hits:
            target_sess = relevant_hits[0][0]

        target_events = self.store.get_events_for_session(target_sess.id)
        if time_window_start is not None or time_window_end is not None:
            t_start = time_window_start or 0.0
            t_end = time_window_end or target_sess.duration_seconds
            target_events = [e for e in target_events if t_start <= e.timestamp_offset_seconds <= t_end]

        # Exact category aggregation within target session (never fabricates or blends other students)
        cat_counts: dict[str, int] = {}
        for ev in target_events:
            cat_counts[ev.category] = cat_counts.get(ev.category, 0) + 1

        # Also boost relevant matching category events for count queries ("how many times...")
        matched_categories = self._matching_categories_for_query(analyzed)
        citations: list[EventCitation] = []
        seen_ev_codes: set[str] = set()
        snippets: list[dict] = []

        for sess, score, chunk, ev, matched_kw in relevant_hits[:top_k]:
            # Strictly keep citations scoped to target_sess when explicit or single-session scoped
            if status == "FOUND" and sess.id != target_sess.id:
                continue
            snippets.append({
                "doc_id": chunk.doc_id,
                "title": chunk.title,
                "category": chunk.category,
                "session_code": sess.session_code,
                "student_name": sess.student_name,
                "content": chunk.content,
                "score": score,
                "matched_keywords": matched_kw,
            })
            if ev is not None and ev.event_code not in seen_ev_codes:
                seen_ev_codes.add(ev.event_code)
                citations.append(self._to_event_citation(ev))

        # Ensure all matching category events in target_sess are captured on count or explicit-session event queries
        is_general_events_ask = (
            status == "FOUND"
            and not conceptual
            and any(k in weighted_terms for k in ("event", "events", "logged", "occurred", "happened", "timeline"))
        )
        if analyzed.is_count_query and matched_categories and not conceptual:
            for ev in target_events:
                if ev.category in matched_categories and ev.event_code not in seen_ev_codes:
                    seen_ev_codes.add(ev.event_code)
                    citations.append(self._to_event_citation(ev))
        elif is_general_events_ask and len(citations) < len(target_events):
            for ev in target_events:
                if ev.event_code not in seen_ev_codes:
                    seen_ev_codes.add(ev.event_code)
                    citations.append(self._to_event_citation(ev))

        max_score = max((h[1] for h in relevant_hits), default=0.0)
        # If explicit session + count query asks about a tracked category that had 0 occurrences,
        # session evidence IS relevant (to truthfully confirm 0 occurrences in that session).
        zero_count_confirmed = (
            status == "FOUND"
            and analyzed.is_count_query
            and bool(matched_categories)
            and not conceptual
        )
        has_evidence = bool(relevant_hits) or zero_count_confirmed
        if zero_count_confirmed and max_score < 0.45:
            max_score = 0.62

        # Build concise category count & matched event summary
        summary_lines: list[str] = []
        if has_evidence:
            if matched_categories:
                relevant_counts = {c: cat_counts.get(c, 0) for c in matched_categories}
                count_str = ", ".join(f"{c}: {v}" for c, v in relevant_counts.items())
                summary_lines.append(
                    f"Session {target_sess.session_code} ({target_sess.student_name}) counts for matching categories -> {count_str}."
                )
            elif "suspicious" in weighted_terms or "anomaly" in weighted_terms:
                susp_evs = [
                    e for e in target_events
                    if e.severity in ("MEDIUM", "HIGH", "CRITICAL") or e.category in ("phone_detected", "multiple_persons", "presentation_attack")
                ]
                summary_lines.append(
                    f"Session {target_sess.session_code} ({target_sess.student_name}) logged {len(susp_evs)} suspicious/elevated telemetry event(s) out of {len(target_events)} total."
                )
            elif is_general_events_ask and citations:
                ev_list = "; ".join(
                    f"{c.event_code} [{c.category}, {c.severity} at {c.timecode}]: {c.description}"
                    for c in citations[:8]
                )
                summary_lines.append(
                    f"Session {target_sess.session_code} ({target_sess.student_name}) logged {len(target_events)} events: {ev_list}."
                )

        return SessionRetrievalResult(
            status="FOUND" if has_evidence else "OUT_OF_CONTEXT",
            session=target_sess,
            session_code=target_sess.session_code,
            student_name=target_sess.student_name,
            exam_title=target_sess.exam_title,
            relevance_score=round(max_score, 4),
            has_relevant_evidence=has_evidence,
            citations=citations[:10],
            matched_snippets=snippets,
            category_counts=cat_counts,
            matched_events_summary=" ".join(summary_lines),
            compliance_score=target_sess.compliance_score,
            human_review_status=target_sess.human_review_status if has_evidence else "OUT_OF_CONTEXT",
        )

    def _select_candidate_sessions(
        self,
        analyzed: AnalyzedQuery,
        sessions: list[DemoSession],
        max_sessions: int = 5,
    ) -> list[DemoSession]:
        """Rank authorized sessions lightly by metadata fit when no specific session code was given."""
        if not sessions:
            return []
        kw_set = set(analyzed.core_keywords) | set(analyzed.expanded_terms.keys())
        scored: list[tuple[float, int, DemoSession]] = []
        for idx, s in enumerate(sessions):
            text = f"{s.session_code} {s.student_name} {s.course_code} {s.exam_title} {s.scenario_type}".lower()
            overlap = sum(1.0 for kw in kw_set if len(kw) >= 3 and kw in text)
            if s.critical_events > 0 and ("suspicious" in kw_set or "critical" in kw_set or "phone" in kw_set):
                overlap += 1.5
            scored.append((overlap, -idx, s))
        scored.sort(reverse=True)
        return [item[2] for item in scored[:max_sessions]]

    @staticmethod
    def _matching_categories_for_query(analyzed: AnalyzedQuery) -> list[str]:
        """Identify telemetry event categories relevant to the analyzed query terms."""
        weighted = set(analyzed.build_weighted_terms().keys()) | {
            stem_token(t) for t in analyzed.core_keywords
        }
        matched: list[str] = []
        cat_triggers: dict[str, set[str]] = {
            "gaze_deviation": {"gaze", "gaze_deviation", "away", "looking", "look", "eye", "eyes", "diversion", "distraction", "l2cs"},
            "head_pose_deviation": {"head", "head_pose_deviation", "pose", "movement", "yaw", "pitch", "roll", "6drepnet", "distraction"},
            "phone_detected": {"phone", "phone_detected", "cell", "mobile", "smartphone", "device", "yolo11n"},
            "multiple_persons": {"multiple", "multiple_persons", "persons", "person", "people", "bystander"},
            "face_presence": {"absent", "absence", "missing", "face_presence", "leave", "unattended"},
            "face_verification": {"face_verification", "mismatch", "identity", "impostor"},
            "presentation_attack": {"spoofing", "anti-spoofing", "liveness", "presentation_attack", "pad", "replay", "deepfake"},
            "camera_dropout": {"dropout", "camera_dropout", "disconnect", "disconnected", "webrtc"},
        }
        for cat, triggers in cat_triggers.items():
            if weighted & triggers:
                matched.append(cat)
        if ("suspicious" in weighted or "anomaly" in weighted or "violation" in weighted) and not matched:
            matched.extend(["phone_detected", "multiple_persons", "presentation_attack", "gaze_deviation", "head_pose_deviation", "face_presence"])
        return matched

    @staticmethod
    def _to_event_citation(ev: DemoAIEvent) -> EventCitation:
        return EventCitation(
            event_code=ev.event_code,
            category=ev.category,
            severity=ev.severity,
            timestamp_offset_seconds=ev.timestamp_offset_seconds,
            wall_clock_time=ev.wall_clock_time if ev.wall_clock_time.tzinfo else ev.wall_clock_time.replace(tzinfo=timezone.utc),
            timecode=format_timecode(ev.timestamp_offset_seconds),
            confidence=ev.confidence,
            description=ev.description,
            evidence_frame_url=ev.evidence_frame_url,
            video_segment_index=int(ev.timestamp_offset_seconds // 30.0),
        )
