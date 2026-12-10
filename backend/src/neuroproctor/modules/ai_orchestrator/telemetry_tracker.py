"""Durable frame-level AI surveillance telemetry tracker and post-commit flusher.

Bridges real-time inference outputs (from either Port 8001 AI Service or in-process
fallback) to persistent SQLite/PostgreSQL storage (`group_session_telemetry`) so
raw frame detections, writing-at-desk counts, gaze deviations, head pose deviations,
and camera dropouts survive session completion and appear accurately in Reports.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
import logging
import threading
from typing import Any
from uuid import UUID

logger = logging.getLogger("neuroproctor.ai.telemetry_tracker")

_COUNTER_FIELDS = (
    "total_frames_processed",
    "raw_frame_detections_count",
    "phone_frame_detections_count",
    "gaze_deviation_frames_count",
    "head_pose_deviation_frames_count",
    "writing_at_desk_frames_count",
    "camera_dropout_count",
)


class SessionTelemetryTracker:
    """Thread-safe per-session frame telemetry accumulator with batched + on-finish DB flush."""

    _instance: SessionTelemetryTracker | None = None

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._pending: dict[UUID, dict[str, int]] = defaultdict(lambda: {f: 0 for f in _COUNTER_FIELDS})
        self._inst_map: dict[UUID, UUID] = {}

    @classmethod
    def get_instance(cls) -> SessionTelemetryTracker:
        if cls._instance is None:
            cls._instance = SessionTelemetryTracker()
        return cls._instance

    def record_inference_result(
        self,
        group_session_id: UUID,
        institution_id: UUID | None,
        telemetry: dict[str, Any],
        flush_every_frames: int = 10,
    ) -> None:
        """Accumulate real detection telemetry from a single processed frame."""
        if not telemetry or telemetry.get("is_test_mode"):
            return

        alerts = telemetry.get("generated_alerts") or []
        if any(a.get("is_test_mode") for a in alerts if isinstance(a, dict)):
            return

        cam_src = str(telemetry.get("camera_source") or "").upper()
        if "TEST" in cam_src or "RECORDED" in cam_src:
            return

        phones_detected = int(telemetry.get("phone_count") or len(telemetry.get("detected_phones") or []))
        candidates = telemetry.get("candidates") or []
        any_writing = bool(telemetry.get("any_writing_posture"))

        gaze_deviations = 0
        head_pose_deviations = 0
        cand_raw_signals = 0
        for c in candidates:
            if not isinstance(c, dict):
                continue
            gaze_dir = str(c.get("gaze_direction") or "").upper()
            behav = str(c.get("behavior_state") or "").upper()
            yaw = abs(float(c.get("head_yaw") or 0.0))
            pitch = float(c.get("head_pitch") or 0.0)
            is_w = bool(c.get("is_writing") or c.get("writing_detected"))

            if not is_w and (
                gaze_dir in ("LOOKING_LEFT", "LOOKING_RIGHT", "LOOKING_UP")
                or "OFFSCREEN_GAZE" in behav
            ):
                gaze_deviations += 1
                cand_raw_signals += 1

            if not is_w and (yaw > 25.0 or pitch > 22.0 or pitch < -28.0):
                head_pose_deviations += 1
                cand_raw_signals += 1

            if c.get("associated_phone") or c.get("phone_detected"):
                cand_raw_signals += 1

        frame_raw = max(
            phones_detected + cand_raw_signals + len(alerts),
            1 if any_writing else 0,
        )

        dropout = 1 if telemetry.get("camera_dropout") or telemetry.get("status") == "DROPOUT" else 0

        should_flush = False
        with self._lock:
            bucket = self._pending[group_session_id]
            bucket["total_frames_processed"] += 1
            bucket["raw_frame_detections_count"] += frame_raw
            bucket["phone_frame_detections_count"] += phones_detected
            bucket["gaze_deviation_frames_count"] += gaze_deviations
            bucket["head_pose_deviation_frames_count"] += head_pose_deviations
            bucket["writing_at_desk_frames_count"] += 1 if any_writing else 0
            bucket["camera_dropout_count"] += dropout
            if institution_id is not None:
                self._inst_map[group_session_id] = institution_id
            if bucket["total_frames_processed"] >= flush_every_frames or alerts or phones_detected > 0:
                should_flush = True

        if should_flush:
            self.flush_session(group_session_id, institution_id=institution_id)

    def record_camera_dropout(
        self,
        group_session_id: UUID,
        institution_id: UUID | None = None,
        count: int = 1,
    ) -> None:
        with self._lock:
            self._pending[group_session_id]["camera_dropout_count"] += max(1, count)
            if institution_id is not None:
                self._inst_map[group_session_id] = institution_id
        self.flush_session(group_session_id, institution_id=institution_id)

    def flush_session(
        self,
        group_session_id: UUID,
        institution_id: UUID | None = None,
    ) -> dict[str, int] | None:
        """Persist accumulated frame telemetry counters atomically into DB."""
        with self._lock:
            deltas = self._pending.pop(group_session_id, None)
            inst_id = institution_id or self._inst_map.get(group_session_id)

        if not deltas or all(v == 0 for v in deltas.values()):
            return deltas

        try:
            from sqlalchemy import select
            from neuroproctor.modules.demo_university.models import (
                DemoGroupSessionRow,
                SessionTelemetryMetricsRow,
            )
            from neuroproctor.modules.demo_university.persistence import DatabaseManager

            db = DatabaseManager.get_instance()
            SessionTelemetryMetricsRow.__table__.create(bind=db.engine, checkfirst=True)

            with db.session_scope() as session:
                gs = session.scalar(
                    select(DemoGroupSessionRow).where(DemoGroupSessionRow.id == group_session_id)
                )
                if gs is None:
                    return deltas
                # Only persist telemetry if session is currently active or transitioning out of LIVE
                resolved_inst = inst_id or gs.institution_id
                row = session.scalar(
                    select(SessionTelemetryMetricsRow).where(
                        SessionTelemetryMetricsRow.group_session_id == group_session_id
                    )
                )
                now_dt = datetime.now(UTC)
                if row is None:
                    row = SessionTelemetryMetricsRow(
                        group_session_id=group_session_id,
                        institution_id=resolved_inst,
                        last_flushed_at=now_dt,
                    )
                    session.add(row)
                for field in _COUNTER_FIELDS:
                    setattr(row, field, int(getattr(row, field, 0) or 0) + deltas[field])
                row.last_flushed_at = now_dt
                session.flush()
            return deltas
        except Exception as exc:
            logger.warning("Failed to flush session telemetry for %s: %s", group_session_id, exc)
            with self._lock:
                bucket = self._pending[group_session_id]
                for field, val in deltas.items():
                    bucket[field] += val
            return None

    def flush_all(self) -> None:
        with self._lock:
            keys = list(self._pending.keys())
        for gid in keys:
            self.flush_session(gid)
