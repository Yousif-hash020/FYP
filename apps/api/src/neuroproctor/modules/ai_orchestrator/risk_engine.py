"""Candidate Risk Scoring Management and Reliable Alert Ingestion Queue.

NP-INTELLIGENCE-01:
1. Provides non-punitive, auditable, event-driven Candidate Review Priority Scores (0-100).
2. Manages candidate risk profiles with transparent event breakdowns.
3. Automatically discounts DISMISSED false positives upon human review.
4. Provides a reliable, bounded background ingestion queue for alert persistence with retry.
5. Asynchronously compresses evidence frames without stalling the active inference pipeline.
"""

from __future__ import annotations

import asyncio
import base64
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
import logging
import time
from typing import Any
from uuid import UUID, uuid4

import cv2
import numpy as np

logger = logging.getLogger("neuroproctor.ai.risk_engine")

SCORING_POLICY_VERSION = "v1.0-preliminary"

# Configurable preliminary policy weights (Illustrative only, non-punitive review priority)
DEFAULT_EVENT_WEIGHTS: dict[str, int] = {
    "looking_left": 5,
    "looking_right": 5,
    "sustained_look_away": 5,
    "repeated_look_away": 5,
    "sustained_offscreen_gaze": 5,
    "phone_detected_candidate": 20,
    "phone_detected": 20,
    "identity_mismatch": 15,
    "unexpected_person_in_candidate_zone": 10,
    "collusion_proximity": 10,
}


@dataclass
class CandidateRiskEvent:
    event_id: str
    group_session_id: str
    student_id: str
    roll_number: str
    track_id: int | None
    event_type: str
    severity: str
    status: str  # NEW, ACKNOWLEDGED, UNDER_REVIEW, RESOLVED, DISMISSED
    score_contribution: int
    timestamp: str
    duration_seconds: float = 0.0
    details: str = ""
    evidence_ref: str | None = None
    signals: dict[str, Any] = field(default_factory=dict)
    is_persisted: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "group_session_id": self.group_session_id,
            "student_id": self.student_id,
            "roll_number": self.roll_number,
            "track_id": self.track_id,
            "event_type": self.event_type,
            "severity": self.severity,
            "status": self.status,
            "score_contribution": self.score_contribution,
            "timestamp": self.timestamp,
            "duration_seconds": round(self.duration_seconds, 2),
            "details": self.details,
            "evidence_ref": self.evidence_ref,
            "signals": self.signals,
            "is_persisted": self.is_persisted,
        }


@dataclass
class CandidateRiskProfile:
    student_id: str
    roll_number: str
    student_name: str | None = None
    track_id: int | None = None
    identity_status: str = "PENDING_VERIFICATION"
    attendance_status: str = "PENDING_REVIEW"
    provisional_risk_score: int = 0
    max_score: int = 100
    human_review_status: str = "LOW REVIEW PRIORITY"
    active_event_count: int = 0
    dismissed_event_count: int = 0
    resolved_event_count: int = 0
    event_categories: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    events: list[dict[str, Any]] = field(default_factory=list)
    last_updated_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    policy_version: str = SCORING_POLICY_VERSION

    @property
    def review_priority_band(self) -> str:
        """Non-punitive operational triage priority band."""
        if self.identity_status not in ("MATCH_VERIFIED", "VERIFIED") and self.provisional_risk_score == 0:
            return "Insufficient Evidence / Not Assessable"
        if self.provisional_risk_score >= 40:
            return "High Review Priority"
        if self.provisional_risk_score >= 20:
            return "Review Recommended"
        return "Low Review Priority"

    def to_dict(self) -> dict[str, Any]:
        return {
            "student_id": self.student_id,
            "roll_number": self.roll_number,
            "student_name": self.student_name,
            "track_id": self.track_id,
            "identity_status": self.identity_status,
            "attendance_status": self.attendance_status,
            "provisional_risk_score": self.provisional_risk_score,
            "max_score": self.max_score,
            "review_priority_band": self.review_priority_band,
            "human_review_status": self.human_review_status,
            "active_event_count": self.active_event_count,
            "dismissed_event_count": self.dismissed_event_count,
            "resolved_event_count": self.resolved_event_count,
            "event_categories": dict(self.event_categories),
            "events": self.events,
            "last_updated_at": self.last_updated_at,
            "policy_version": self.policy_version,
        }


class CandidateRiskEngine:
    """Session-scoped evidence-driven candidate risk evaluation and scoring engine."""

    _instance: CandidateRiskEngine | None = None

    @classmethod
    def get_instance(cls) -> CandidateRiskEngine:
        if cls._instance is None:
            cls._instance = CandidateRiskEngine()
        return cls._instance

    def __init__(self, weights: dict[str, int] | None = None) -> None:
        self.weights = weights or DEFAULT_EVENT_WEIGHTS
        # (group_session_id, student_identifier) -> list of CandidateRiskEvent
        self._session_events: dict[tuple[str, str], dict[str, CandidateRiskEvent]] = defaultdict(dict)
        # (group_session_id, student_identifier) -> candidate metadata
        self._candidate_metadata: dict[tuple[str, str], dict[str, Any]] = {}
        # Unattributed session events: group_session_id -> dict of event_id -> CandidateRiskEvent
        self._unattributed_events: dict[str, dict[str, CandidateRiskEvent]] = defaultdict(dict)

    def register_candidate(
        self,
        group_session_id: str,
        student_id: str,
        roll_number: str,
        student_name: str | None = None,
        identity_status: str = "MATCH_VERIFIED",
        attendance_status: str = "PRESENT",
        track_id: int | None = None,
    ) -> None:
        key = (str(group_session_id), str(roll_number or student_id))
        cur = self._candidate_metadata.get(key, {})
        cur["student_id"] = str(student_id)
        cur["roll_number"] = str(roll_number or student_id)
        if student_name:
            cur["student_name"] = student_name
        cur["identity_status"] = identity_status
        cur["attendance_status"] = attendance_status
        if track_id is not None:
            cur["track_id"] = track_id
        cur["last_seen"] = time.time()
        self._candidate_metadata[key] = cur

    def record_event(
        self,
        *,
        group_session_id: str,
        event_id: str,
        event_type: str,
        severity: str,
        student_id: str | None = None,
        roll_number: str | None = None,
        track_id: int | None = None,
        duration_seconds: float = 0.0,
        details: str = "",
        evidence_ref: str | None = None,
        signals: dict[str, Any] | None = None,
        status: str = "NEW",
    ) -> CandidateRiskEvent:
        sid_str = str(group_session_id)
        candidate_ident = str(roll_number or student_id or "")

        # Compute point contribution under configured policy
        base_weight = self.weights.get(event_type, 5)

        # Episode-level deduplication (NP-INTELLIGENCE-02 P0):
        # Prevent rapid repetitive score inflation for the same ongoing behavioral episode
        key = (sid_str, candidate_ident)
        if candidate_ident and key in self._session_events:
            existing_evs = self._session_events[key]
            if event_id in existing_evs:
                return existing_evs[event_id]

            # Check for identical event within 12-second window
            now_dt = datetime.now(UTC)
            for ex_ev in reversed(list(existing_evs.values())):
                if ex_ev.event_type == event_type and ex_ev.status != "DISMISSED":
                    try:
                        ex_ts = datetime.fromisoformat(ex_ev.timestamp)
                        if (now_dt - ex_ts).total_seconds() < 12.0:
                            logger.info(
                                "Episode deduplication: skipped duplicate %s score contribution for candidate %s",
                                event_type, candidate_ident
                            )
                            return ex_ev
                    except Exception:
                        pass

        event = CandidateRiskEvent(
            event_id=event_id,
            group_session_id=sid_str,
            student_id=str(student_id or candidate_ident),
            roll_number=str(roll_number or candidate_ident),
            track_id=track_id,
            event_type=event_type,
            severity=severity,
            status=status,
            score_contribution=base_weight,
            timestamp=datetime.now(UTC).isoformat(),
            duration_seconds=duration_seconds,
            details=details,
            evidence_ref=evidence_ref,
            signals=signals or {},
            is_persisted=False,
        )

        if not candidate_ident or candidate_ident.startswith("Track-") or candidate_ident in ("Examination-Desk", "Unknown"):
            # Session-level unattributed event (does NOT affect individual scores)
            self._unattributed_events[sid_str][event_id] = event
            logger.info("Recorded unattributed room-level event %s in session %s", event_type, sid_str)
            return event

        self._session_events[key][event_id] = event
        logger.info("Recorded candidate event %s for %s in session %s (+%d pts)", event_type, candidate_ident, sid_str, base_weight)
        return event

    def reconstruct_session_from_database(self, group_session_id: str) -> None:
        """Durable state recovery: reconstructs candidate profiles, events and scores from database."""
        sid_str = str(group_session_id)
        try:
            from uuid import UUID
            from sqlalchemy import select
            from neuroproctor.modules.demo_university.persistence import DatabaseManager
            from neuroproctor.modules.alerts.models import InvigilatorAlertRow
            from neuroproctor.modules.demo_university.models import DemoSessionParticipantRow

            try:
                gs_uuid = UUID(sid_str)
            except Exception:
                return

            with DatabaseManager.get_instance().session_scope() as session:
                # 1. Hydrate candidate roster
                parts = session.scalars(
                    select(DemoSessionParticipantRow).where(DemoSessionParticipantRow.group_session_id == gs_uuid)
                ).all()
                student_id_to_roll: dict[str, str] = {}
                for p in parts:
                    st_id_str = str(p.student_id)
                    roll_str = str(getattr(p, "student_number", None) or p.student_id)
                    student_id_to_roll[st_id_str] = roll_str
                    is_verified = (
                        getattr(p, "verified_at", None) is not None
                        or str(getattr(p, "attendance_status", "")).upper() in ("PRESENT", "VERIFIED")
                    )
                    self.register_candidate(
                        group_session_id=sid_str,
                        student_id=st_id_str,
                        roll_number=roll_str,
                        student_name=getattr(p, "student_name", None),
                        identity_status="MATCH_VERIFIED" if is_verified else "PENDING_VERIFICATION",
                        attendance_status=str(getattr(p, "attendance_status", None) or "PENDING_REVIEW"),
                    )

                # 2. Hydrate persisted alerts
                alerts = session.scalars(
                    select(InvigilatorAlertRow)
                    .where(InvigilatorAlertRow.group_session_id == gs_uuid)
                    .order_by(InvigilatorAlertRow.created_at.asc())
                ).all()

                for a in alerts:
                    pl = a.payload or {}
                    sig = pl.get("signals", {}) if isinstance(pl, dict) else {}
                    st_id = str(a.student_id) if a.student_id else None
                    roll = sig.get("roll_number") or (pl.get("roll_number") if isinstance(pl, dict) else None)
                    if not roll and st_id and st_id in student_id_to_roll:
                        roll = student_id_to_roll[st_id]

                    contrib = (
                        sig.get("score_contribution")
                        or (pl.get("score_contribution") if isinstance(pl, dict) else None)
                        or self.weights.get(a.alert_type, 5)
                    )

                    event = CandidateRiskEvent(
                        event_id=str(a.id),
                        group_session_id=sid_str,
                        student_id=st_id or str(roll or ""),
                        roll_number=str(roll or st_id or ""),
                        track_id=sig.get("track_id") or (pl.get("track_id") if isinstance(pl, dict) else None),
                        event_type=a.alert_type,
                        severity=a.severity,
                        status=a.status,
                        score_contribution=int(contrib),
                        timestamp=a.created_at.isoformat() if a.created_at else datetime.now(UTC).isoformat(),
                        duration_seconds=float(pl.get("duration_seconds", 0.0) if isinstance(pl, dict) else 0.0),
                        details=a.message or a.title,
                        evidence_ref=a.evidence_data.get("evidence_ref") if (a.evidence_data and isinstance(a.evidence_data, dict)) else None,
                        signals=sig,
                        is_persisted=True,
                    )

                    if a.alert_type == "phone_detected_room" or not roll or roll.startswith("Track-") or roll in ("Examination-Desk", "Unknown"):
                        self._unattributed_events[sid_str][str(a.id)] = event
                    else:
                        key = (sid_str, str(roll))
                        self._session_events[key][str(a.id)] = event

                logger.info("Successfully reconstructed %d alerts for session %s from database", len(alerts), sid_str)
        except Exception as exc:
            logger.debug("Database reconstruction deferred for session %s: %s", sid_str, exc)

    def mark_event_persisted(self, group_session_id: str, event_id: str) -> None:
        sid_str = str(group_session_id)
        for (s, _), ev_map in self._session_events.items():
            if s == sid_str and event_id in ev_map:
                ev_map[event_id].is_persisted = True
                return
        if event_id in self._unattributed_events.get(sid_str, {}):
            self._unattributed_events[sid_str][event_id].is_persisted = True

    def update_event_status(self, group_session_id: str, event_id: str, new_status: str, notes: str | None = None) -> None:
        sid_str = str(group_session_id)
        for (s, _), ev_map in self._session_events.items():
            if s == sid_str and event_id in ev_map:
                ev_map[event_id].status = new_status
                if notes:
                    ev_map[event_id].details = f"{ev_map[event_id].details} (Review Note: {notes})"
                return
        if event_id in self._unattributed_events.get(sid_str, {}):
            self._unattributed_events[sid_str][event_id].status = new_status
            if notes:
                self._unattributed_events[sid_str][event_id].details = f"{self._unattributed_events[sid_str][event_id].details} (Review Note: {notes})"

    def get_candidate_profile(self, group_session_id: str, candidate_ident: str) -> CandidateRiskProfile:
        sid_str = str(group_session_id)
        key = (sid_str, candidate_ident)
        meta = self._candidate_metadata.get(key, {
            "student_id": candidate_ident,
            "roll_number": candidate_ident,
            "student_name": candidate_ident,
            "identity_status": "PENDING_VERIFICATION",
            "attendance_status": "PENDING_REVIEW",
            "track_id": None,
        })

        events_map = self._session_events.get(key, {})
        all_events = list(events_map.values())

        # Scoring Calculation:
        # Sum active (non-dismissed) unique confirmed events, capped at 100
        score = 0
        active_count = 0
        dismissed_count = 0
        resolved_count = 0
        cat_counts: dict[str, int] = defaultdict(int)

        for ev in all_events:
            st = ev.status.upper()
            if st == "DISMISSED":
                dismissed_count += 1
                continue
            if st == "RESOLVED":
                resolved_count += 1
            else:
                active_count += 1

            score += ev.score_contribution

            ev_type_lower = ev.event_type.lower()
            if "phone" in ev_type_lower:
                cat_counts["phone"] += 1
            elif "gaze" in ev_type_lower or "look" in ev_type_lower:
                cat_counts["gaze"] += 1
            elif "identity" in ev_type_lower or "mismatch" in ev_type_lower:
                cat_counts["identity"] += 1
            else:
                cat_counts["other"] += 1

        capped_score = min(100, score)

        # Human Review Status Label (NP-INTELLIGENCE-02)
        if meta.get("identity_status") not in ("MATCH_VERIFIED", "VERIFIED") and active_count == 0:
            human_status = "INSUFFICIENT EVIDENCE / NOT ASSESSABLE"
        elif active_count > 0:
            human_status = "OBSERVATIONS PENDING REVIEW"
        elif active_count == 0 and dismissed_count > 0 and resolved_count == 0:
            human_status = "DISMISSED (BENIGN)"
        elif active_count == 0 and resolved_count > 0:
            human_status = "RESOLVED (INVIGILATOR REVIEW)"
        else:
            human_status = "LOW REVIEW PRIORITY"

        return CandidateRiskProfile(
            student_id=meta.get("student_id", candidate_ident),
            roll_number=meta.get("roll_number", candidate_ident),
            student_name=meta.get("student_name"),
            track_id=meta.get("track_id"),
            identity_status=meta.get("identity_status", "PENDING_VERIFICATION"),
            attendance_status=meta.get("attendance_status", "PENDING_REVIEW"),
            provisional_risk_score=capped_score,
            max_score=100,
            human_review_status=human_status,
            active_event_count=active_count,
            dismissed_event_count=dismissed_count,
            resolved_event_count=resolved_count,
            event_categories=cat_counts,
            events=[ev.to_dict() for ev in sorted(all_events, key=lambda x: x.timestamp, reverse=True)],
            last_updated_at=datetime.now(UTC).isoformat(),
            policy_version=SCORING_POLICY_VERSION,
        )

    def get_session_profiles(self, group_session_id: str) -> list[CandidateRiskProfile]:
        sid_str = str(group_session_id)
        # Automatic DB recovery if session is unhydrated
        if not any(s == sid_str for (s, _) in self._session_events.keys()):
            self.reconstruct_session_from_database(sid_str)

        candidates: set[str] = set()
        for (s, c) in self._candidate_metadata.keys():
            if s == sid_str:
                candidates.add(c)
        for (s, c) in self._session_events.keys():
            if s == sid_str:
                candidates.add(c)

        profiles = [self.get_candidate_profile(sid_str, c) for c in sorted(candidates)]
        return profiles

    def get_unattributed_events(self, group_session_id: str) -> list[dict[str, Any]]:
        sid_str = str(group_session_id)
        if sid_str not in self._unattributed_events:
            self.reconstruct_session_from_database(sid_str)
        evs = list(self._unattributed_events.get(sid_str, {}).values())
        return [ev.to_dict() for ev in sorted(evs, key=lambda x: x.timestamp, reverse=True)]


# ---------------------------------------------------------------------------
# Reliable Bounded Alert Ingestion Queue with Retry
# ---------------------------------------------------------------------------

@dataclass
class AlertQueueItem:
    alert_repo: Any
    req_group_session_id: UUID
    req_camera_source: str
    req_exam_id: UUID | None
    req_institution_id: UUID | None
    req_student_id: UUID | None
    alert_dict: dict[str, Any]
    base_event_type: str
    raw_frame: np.ndarray | None
    retry_count: int = 0
    enqueued_at: float = field(default_factory=time.time)


class ReliableAlertIngestionQueue:
    """Supervised, bounded, non-blocking background alert ingestion queue with retries."""

    _instance: ReliableAlertIngestionQueue | None = None

    @classmethod
    def get_instance(cls) -> ReliableAlertIngestionQueue:
        if cls._instance is None:
            cls._instance = ReliableAlertIngestionQueue()
        return cls._instance

    def __init__(self, maxsize: int = 150) -> None:
        self._queue: asyncio.Queue[AlertQueueItem] = asyncio.Queue(maxsize=maxsize)
        self._spillover_buffer: list[AlertQueueItem] = []
        self._worker_task: asyncio.Task | None = None
        self._is_running = False
        self._seen_event_ids: set[str] = set()
        self.stats = {
            "total_enqueued": 0,
            "total_persisted": 0,
            "total_retried": 0,
            "total_failed": 0,
            "total_dropped_overflow": 0,
        }

    def start(self) -> None:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return  # No running event loop (e.g. sync unit test or pre-event-loop setup)
        if self._worker_task is None or self._worker_task.done():
            self._is_running = True
            self._worker_task = loop.create_task(self._worker_loop())
            logger.info("ReliableAlertIngestionQueue background worker started.")

    def enqueue(
        self,
        *,
        alert_repo: Any,
        group_session_id: UUID,
        camera_source: str,
        exam_id: UUID | None,
        institution_id: UUID | None,
        student_id: UUID | None,
        alert_dict: dict[str, Any],
        base_event_type: str,
        frame: np.ndarray | None = None,
    ) -> bool:
        self.start()
        event_id = str(alert_dict.get("event_id") or "")
        if event_id and event_id in self._seen_event_ids:
            return True  # Idempotent skip

        if event_id:
            self._seen_event_ids.add(event_id)

        # Clone frame copy for async background encoding
        frame_copy = frame.copy() if (frame is not None and frame.size > 0) else None

        item = AlertQueueItem(
            alert_repo=alert_repo,
            req_group_session_id=group_session_id,
            req_camera_source=camera_source,
            req_exam_id=exam_id,
            req_institution_id=institution_id,
            req_student_id=student_id,
            alert_dict=alert_dict,
            base_event_type=base_event_type,
            raw_frame=frame_copy,
        )

        try:
            self._queue.put_nowait(item)
            self.stats["total_enqueued"] += 1
            return True
        except asyncio.QueueFull:
            # Buffer in spillover rather than silently dropping confirmed evidentiary events
            if len(self._spillover_buffer) < 500:
                self._spillover_buffer.append(item)
                self.stats["total_enqueued"] += 1
                logger.info("ReliableAlertIngestionQueue queued event %s in spillover buffer.", event_id)
                return True
            self.stats["total_dropped_overflow"] += 1
            logger.error("ReliableAlertIngestionQueue capacity exhausted! Dropped alert %s", event_id)
            return False

    async def flush(self, timeout: float = 5.0) -> None:
        """Waits until all pending queued alerts have been persisted."""
        if not self._is_running:
            return
        # Drain spillover buffer into queue if room exists
        while self._spillover_buffer and not self._queue.full():
            try:
                self._queue.put_nowait(self._spillover_buffer.pop(0))
            except Exception:
                break
        try:
            await asyncio.wait_for(self._queue.join(), timeout=timeout)
        except Exception as exc:
            logger.debug("Alert queue flush completed or timed out: %s", exc)

    async def _worker_loop(self) -> None:
        while self._is_running:
            # Drain from spillover buffer into main queue when room is available
            while self._spillover_buffer and self._queue.qsize() < 100:
                try:
                    self._queue.put_nowait(self._spillover_buffer.pop(0))
                except Exception:
                    break

            try:
                item = await self._queue.get()
            except asyncio.CancelledError:
                break
            except Exception:
                await asyncio.sleep(0.1)
                continue

            try:
                await self._persist_item(item)
                self.stats["total_persisted"] += 1
                CandidateRiskEngine.get_instance().mark_event_persisted(
                    str(item.req_group_session_id),
                    str(item.alert_dict.get("event_id") or ""),
                )
            except Exception as exc:
                if item.retry_count < 5:
                    item.retry_count += 1
                    self.stats["total_retried"] += 1
                    is_lock = "locked" in str(exc).lower() or "busy" in str(exc).lower()
                    delay = min(2.0, (0.15 if is_lock else 0.3) * (2 ** (item.retry_count - 1)))
                    logger.warning("Alert persistence failed (%s); retry %d/5 in %.2fs", exc, item.retry_count, delay)
                    await asyncio.sleep(delay)
                    try:
                        self._queue.put_nowait(item)
                    except asyncio.QueueFull:
                        self._spillover_buffer.append(item)
                else:
                    self.stats["total_failed"] += 1
                    logger.error("Alert persistence permanently failed after 5 retries: %s", exc)
            finally:
                self._queue.task_done()

    async def _persist_item(self, item: AlertQueueItem) -> None:
        from neuroproctor.modules.alerts.contracts import UnifiedTelemetryEvent
        from neuroproctor.modules.identity.models import UserSession

        # 1. Check test mode suppression
        is_test_fixture = (
            str(item.req_camera_source).upper() in ("RECORDED_TEST_FIXTURE", "RECORDED_FIXTURE", "RECORDED_MODE")
            or "TEST" in str(item.req_camera_source).upper()
            or item.alert_dict.get("is_test_mode", False)
        )
        if is_test_fixture:
            return

        # 2. Strict Session Lifecycle Guard: No alerts persisted before LIVE or after COMPLETED
        if not is_test_fixture and item.req_group_session_id:
            try:
                from neuroproctor.modules.demo_university.persistence import DatabaseManager
                from neuroproctor.modules.demo_university.models import DemoGroupSessionRow
                from sqlalchemy import select
                with DatabaseManager.get_instance().session_scope() as session:
                    gs = session.scalar(
                        select(DemoGroupSessionRow).where(DemoGroupSessionRow.id == item.req_group_session_id)
                    )
                    if gs and str(gs.status).upper() not in ("LIVE", "IN_PROGRESS"):
                        logger.info("Suppressed alert persistence for non-LIVE session %s (status=%s)", item.req_group_session_id, gs.status)
                        return
            except Exception as e:
                logger.debug("Session lifecycle guard check: %s", e)

        # 3. Asynchronously encode JPEG evidence if not already encoded
        ev_snapshot = item.alert_dict.get("evidence_snapshot")
        if not ev_snapshot and item.raw_frame is not None:
            loop = asyncio.get_running_loop()
            ev_snapshot = await loop.run_in_executor(None, self._encode_jpeg, item.raw_frame)
            item.alert_dict["evidence_snapshot"] = ev_snapshot

        effective_inst_id = item.req_institution_id or UUID("00000000-0000-0000-0000-000000000001")
        system_session = UserSession(
            session_id=str(uuid4()),
            csrf_token="internal-ai",
            issuer="neuroproctor:ai_inference",
            subject="central-face-ai",
            email="ai@neuroproctor.internal",
            display_name="Central Face AI Service",
            authenticated_at=int(time.time()),
            expires_at=int(time.time()) + 3600,
            role="ai_service",
            institution_id=effective_inst_id,
        )

        # Ensure room phone alerts strictly maintain student_id = None end-to-end
        ev_type = str(item.alert_dict.get("event_type") or item.base_event_type or "").lower()
        is_room_alert = (
            ev_type in ("phone_detected_room", "room_phone", "room_phone_detected")
            or item.alert_dict.get("event_type") == "phone_detected_room"
            or (item.alert_dict.get("student_id") is None and "room" in ev_type)
        )

        stud_id = None
        if not is_room_alert:
            if item.alert_dict.get("student_id"):
                try:
                    stud_id = UUID(str(item.alert_dict["student_id"]))
                except Exception:
                    pass
            if not stud_id and item.req_student_id:
                stud_id = item.req_student_id

        conf_val = float(item.alert_dict.get("confidence", 0.88))
        unified_ev = UnifiedTelemetryEvent.from_phase2_dict(
            data={
                "event_type": item.base_event_type,
                "confidence": conf_val,
                "evidence_ref": ev_snapshot,
                "camera_source": item.req_camera_source,
                "phone_detected": "phone" in item.base_event_type,
                "phone_confidence": conf_val if "phone" in item.base_event_type else 0.0,
                "signals": {
                    "severity": item.alert_dict.get("severity"),
                    "title": item.alert_dict.get("title"),
                    "message": item.alert_dict.get("message"),
                    "track_id": item.alert_dict.get("candidate_track_id"),
                    "scoring_policy_version": SCORING_POLICY_VERSION,
                    "score_contribution": item.alert_dict.get("score_contribution", 5),
                    "roll_number": None if is_room_alert else (item.alert_dict.get("roll_number") or item.alert_dict.get("student_id")),
                },
            },
            institution_id=effective_inst_id,
            group_session_id=item.req_group_session_id,
            exam_id=item.req_exam_id,
            student_id=stud_id,
        )

        if hasattr(item.alert_repo, "ingest_telemetry"):
            await item.alert_repo.ingest_telemetry(system_session, unified_ev)
        elif hasattr(item.alert_repo, "create_alert_from_telemetry"):
            await item.alert_repo.create_alert_from_telemetry(system_session, unified_ev)

    @staticmethod
    def _encode_jpeg(frame: np.ndarray) -> str | None:
        try:
            _, enc_buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
            return f"data:image/jpeg;base64,{base64.b64encode(enc_buf.tobytes()).decode('ascii')}"
        except Exception:
            return None
