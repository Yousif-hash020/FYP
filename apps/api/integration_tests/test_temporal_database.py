"""Real PostgreSQL and API integration tests for temporal behavior and monitoring rules."""

from __future__ import annotations

import asyncio
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from integration_tests.test_authorization_database import Stack, stack
from integration_tests.test_evidence_database import recordable
from integration_tests.test_evidence_database import repository as evidence_repo
from neuroproctor.modules.evidence.models import RecordingCreate

DIGEST = "a" * 64


async def api_request(
    s: Stack,
    label: str | None,
    path: str,
    method: str = "GET",
    body: dict[str, Any] | None = None,
    *,
    csrf: bool = True,
    origin: str = "http://localhost:5173",
) -> httpx.Response:
    headers: dict[str, str] = {}
    if label is not None:
        current = s.sessions[label]
        headers = {"Cookie": f"np_session={current.session_id}", "Origin": origin}
        if csrf:
            headers["X-CSRF-Token"] = current.csrf_token
    return await s.client.request(
        method,
        path,
        json=body,
        headers=headers,
    )


async def setup_attempt_and_recording(s: Stack) -> tuple[dict[str, Any], dict[str, Any], UUID]:
    exam, attempt, _ = await recordable(s)
    repo = evidence_repo(s)
    row = await repo.create(
        s.sessions["invigilator"],
        UUID(str(attempt["id"])),
        RecordingCreate(command_id=uuid4(), policy_version=1, source="camera"),
        uuid4(),
    )
    return exam, attempt, row.id


def test_temporal_database_rls_immutability_and_sliding_window() -> None:
    async def scenario() -> None:
        async with stack() as s:
            exam, attempt, recording_id = await setup_attempt_and_recording(s)
            aid = attempt["id"]
            eid = exam["id"]

            # 1. Verify table RLS enabled and forced
            async with s.admin.connect() as connection:
                for table in ("temporal_policies", "temporal_signals"):
                    row = await connection.execute(
                        text(
                            "SELECT relrowsecurity, relforcerowsecurity "
                            "FROM pg_class WHERE relname=:name"
                        ),
                        {"name": table},
                    )
                    rls = row.fetchone()
                    assert rls is not None and rls[0] is True and rls[1] is True, (
                        f"RLS not forced on {table}"
                    )

            # 2. Put custom versioned temporal monitoring policy
            policy_body = {
                "exam_id": eid,
                "version": 1,
                "gap_tolerance_seconds": 2.0,
                "rules": [
                    {
                        "rule_type": "MULTIPLE_PERSONS",
                        "enabled": True,
                        "min_duration_seconds": 0.5,
                        "min_frame_count": 3,
                        "min_confidence": 0.7,
                        "cooldown_seconds": 5.0,
                        "severity": "HIGH",
                    },
                    {
                        "rule_type": "PHONE_DETECTED",
                        "enabled": True,
                        "min_duration_seconds": 0.5,
                        "min_frame_count": 3,
                        "min_confidence": 0.7,
                        "cooldown_seconds": 5.0,
                        "severity": "HIGH",
                    },
                    {
                        "rule_type": "STREAM_INTERRUPTION",
                        "enabled": True,
                        "min_duration_seconds": 2.0,
                        "min_frame_count": 1,
                        "min_confidence": 1.0,
                        "cooldown_seconds": 5.0,
                        "severity": "INFO",
                    },
                ],
            }
            put_policy_resp = await api_request(
                s,
                "invigilator",
                f"/api/v1/temporal/exams/{eid}/policy",
                method="PUT",
                body=policy_body,
            )
            assert put_policy_resp.status_code == 200, put_policy_resp.text
            saved_policy = put_policy_resp.json()
            assert saved_policy["version"] == 1
            assert saved_policy["gap_tolerance_seconds"] == 2.0

            # 3. Create observation session & ingest frames
            create_obs = await api_request(
                s,
                "student",
                f"/api/v1/observations/attempts/{aid}/sessions",
                method="POST",
                body={"recording_id": str(recording_id), "source": "camera"},
            )
            assert create_obs.status_code == 200, create_obs.text
            session_id = create_obs.json()["id"]

            segment_id = str(uuid4())
            # Ingest 10 frames with multiple persons (PTS 1000 to 1300, duration ~0.3s)
            multi_person_frames = [
                {
                    "pts": 1000 + i * 33,
                    "timebase_num": 1,
                    "timebase_den": 1000,
                    "frame_sha256": DIGEST,
                    "segment_id": segment_id,
                    "person_count": 2,
                    "persons": [
                        {
                            "track_id": 1,
                            "bbox": {"ymin": 0.1, "xmin": 0.2, "ymax": 0.8, "xmax": 0.8},
                            "confidence": 0.95,
                            "is_primary": True,
                        },
                        {
                            "track_id": 2,
                            "bbox": {"ymin": 0.1, "xmin": 0.7, "ymax": 0.7, "xmax": 0.95},
                            "confidence": 0.90,
                            "is_primary": False,
                        },
                    ],
                    "objects": [],
                    "pose": {
                        "yaw": 0.0,
                        "pitch": 0.0,
                        "roll": 0.0,
                        "gaze": "FORWARD",
                        "confidence": 0.9,
                    },
                    "uncertainty": 0.08,
                    "status": "OBSERVED",
                }
                for i in range(20)  # 20 frames * 33ms = 627ms > 0.5s min_duration
            ]

            # Ingest 10 frames with phone detected after a 3.0s stream gap (PTS 4500 to 4800)
            phone_frames = [
                {
                    "pts": 4500 + i * 33,
                    "timebase_num": 1,
                    "timebase_den": 1000,
                    "frame_sha256": DIGEST,
                    "segment_id": segment_id,
                    "person_count": 1,
                    "persons": [
                        {
                            "track_id": 1,
                            "bbox": {"ymin": 0.1, "xmin": 0.2, "ymax": 0.8, "xmax": 0.8},
                            "confidence": 0.95,
                            "is_primary": True,
                        }
                    ],
                    "objects": [
                        {
                            "label": "phone",
                            "bbox": {"ymin": 0.6, "xmin": 0.6, "ymax": 0.8, "xmax": 0.8},
                            "confidence": 0.92,
                            "association": {
                                "status": "UNKNOWN_OWNERSHIP",
                                "associated_track_id": None,
                                "distance_metric": None,
                            },
                        }
                    ],
                    "pose": {
                        "yaw": 0.0,
                        "pitch": 0.0,
                        "roll": 0.0,
                        "gaze": "FORWARD",
                        "confidence": 0.9,
                    },
                    "uncertainty": 0.05,
                    "status": "OBSERVED",
                }
                for i in range(20)
            ]

            all_frames = multi_person_frames + phone_frames
            ingest_resp = await api_request(
                s,
                "student",
                f"/api/v1/observations/attempts/{aid}/sessions/{session_id}/frames",
                method="POST",
                body={"session_id": session_id, "frames": all_frames},
            )
            assert ingest_resp.status_code == 200, ingest_resp.text

            # Browser metadata is not trusted inference. It remains queryable as
            # raw input but cannot generate AI review signals.
            untrusted_eval = await api_request(
                s,
                "invigilator",
                f"/api/v1/temporal/attempts/{aid}/evaluate",
                method="POST",
                body={},
            )
            assert untrusted_eval.status_code == 200
            assert untrusted_eval.json()["frames_evaluated"] == 0
            assert untrusted_eval.json()["signals_generated"] == 0

            # Deliberate operator-seeded rule-engine fixtures, not qualified
            # detector output or a bypass available to a browser/public API.
            from sqlalchemy import select

            from neuroproctor.modules.observations.models import (
                ObservationFrameRow,
                ObservationSessionRow,
            )

            async with async_sessionmaker(s.admin)() as db, db.begin():
                original = await db.get(ObservationSessionRow, UUID(session_id))
                assert original is not None
                fixture_session_id = uuid4()
                db.add(
                    ObservationSessionRow(
                        **{
                            column.key: getattr(original, column.key)
                            for column in ObservationSessionRow.__table__.columns
                            if column.key not in {"id", "worker_id"}
                        },
                        id=fixture_session_id,
                        worker_id=uuid4(),
                    )
                )
                await db.flush()
                frames = (
                    await db.scalars(
                        select(ObservationFrameRow).where(
                            ObservationFrameRow.session_id == UUID(session_id)
                        )
                    )
                ).all()
                for frame in frames:
                    db.add(
                        ObservationFrameRow(
                            **{
                                column.key: getattr(frame, column.key)
                                for column in ObservationFrameRow.__table__.columns
                                if column.key not in {"id", "session_id"}
                            },
                            id=uuid4(),
                            session_id=fixture_session_id,
                        )
                    )

            # 4. Trigger temporal rule evaluation of the protected fixtures.
            eval_resp = await api_request(
                s,
                "invigilator",
                f"/api/v1/temporal/attempts/{aid}/evaluate",
                method="POST",
                body={},
            )
            assert eval_resp.status_code == 200, eval_resp.text
            eval_data = eval_resp.json()
            assert eval_data["frames_evaluated"] == 40
            assert eval_data["signals_generated"] >= 3

            rule_types = [s["rule_type"] for s in eval_data["signals"]]
            assert "MULTIPLE_PERSONS" in rule_types
            assert "STREAM_INTERRUPTION" in rule_types
            assert "PHONE_DETECTED" in rule_types

            # Verify honest phone attribution & no autonomous misconduct verdict
            for sig in eval_data["signals"]:
                assert sig["requires_human_review"] is True
                if sig["rule_type"] == "PHONE_DETECTED":
                    assert "UNKNOWN_OWNERSHIP" in sig["explanation"]
                if sig["rule_type"] == "STREAM_INTERRUPTION":
                    assert "continuity interruption" in sig["explanation"]

            # 5. Verify Signal Immutability: attempt to update or delete a signal raises DB error
            async with async_sessionmaker(s.admin)() as db:
                with pytest.raises(DBAPIError, match="Temporal review signals are immutable"):
                    async with db.begin():
                        await db.execute(text("UPDATE temporal_signals SET status = 'RESOLVED'"))
                with pytest.raises(DBAPIError, match="Temporal review signals are immutable"):
                    async with db.begin():
                        await db.execute(
                            text("DELETE FROM temporal_signals WHERE status = 'ACTIVE'")
                        )

            # 6. Query signals via GET API
            query_resp = await api_request(
                s, "invigilator", f"/api/v1/temporal/attempts/{aid}/signals"
            )
            assert query_resp.status_code == 200, query_resp.text
            signals = query_resp.json()
            assert len(signals) >= 3

            # 7. Query summary metrics via GET API
            summary_resp = await api_request(
                s, "invigilator", f"/api/v1/temporal/attempts/{aid}/summary"
            )
            assert summary_resp.status_code == 200, summary_resp.text
            summary = summary_resp.json()
            assert summary["total_signals"] >= 3
            assert summary["stream_interruptions"] >= 1
            assert summary["max_gap_seconds"] >= 2.0

            # 8. Tenant Isolation: foreign tenant cannot access or evaluate signals
            foreign_resp = await api_request(
                s, "foreign_admin", f"/api/v1/temporal/attempts/{aid}/signals"
            )
            assert foreign_resp.status_code in (403, 404)

    asyncio.run(scenario())
