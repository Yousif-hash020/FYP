"""Real PostgreSQL and API integration tests for visual proctoring observations."""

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

DIGEST = "d" * 64


async def request(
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
        f"/api/v1/observations/attempts{path}",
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


def test_observation_database_rls_and_immutability_guards() -> None:
    async def scenario() -> None:
        async with stack() as s:
            _, attempt, recording_id = await setup_attempt_and_recording(s)
            aid = attempt["id"]

            # 1. Verify table RLS enabled and forced
            async with s.admin.connect() as db:
                for table in ("observation_sessions", "observation_frames"):
                    row = await db.execute(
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

            # 2. Create observation session via API
            create_resp = await request(
                s,
                "student",
                f"/{aid}/sessions",
                method="POST",
                body={"recording_id": str(recording_id), "source": "camera"},
            )
            assert create_resp.status_code == 200, create_resp.text
            session_data = create_resp.json()
            session_id = session_data["id"]
            assert session_data["status"] == "ACTIVE"
            assert session_data["last_pts"] == 0
            assert session_data["frame_count"] == 0

            # 3. Test Monotonic Session Guard: cannot decrease last_pts or frame_count
            async with async_sessionmaker(s.admin)() as db:
                with pytest.raises(
                    DBAPIError, match="Observation session progression must be monotonic"
                ):
                    async with db.begin():
                        await db.execute(
                            text("UPDATE observation_sessions SET last_pts = -1 WHERE id = :sid"),
                            {"sid": session_id},
                        )

            # 4. Ingest batch of frames
            segment_id = str(uuid4())
            f1 = {
                "pts": 1000,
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
                "objects": [],
                "pose": {
                    "yaw": 0.0,
                    "pitch": 0.0,
                    "roll": 0.0,
                    "gaze": "FORWARD",
                    "confidence": 0.92,
                },
                "uncertainty": 0.05,
                "status": "OBSERVED",
            }
            f2 = {
                "pts": 1033,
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
                        "confidence": 0.88,
                        "is_primary": False,
                    },
                ],
                "objects": [
                    {
                        "label": "phone",
                        "bbox": {"ymin": 0.6, "xmin": 0.6, "ymax": 0.8, "xmax": 0.8},
                        "confidence": 0.91,
                        "association": {
                            "status": "UNKNOWN_OWNERSHIP",
                            "associated_track_id": None,
                            "distance_metric": None,
                        },
                    }
                ],
                "pose": {
                    "yaw": -35.0,
                    "pitch": 10.0,
                    "roll": -2.0,
                    "gaze": "LOOKING_LEFT",
                    "confidence": 0.90,
                },
                "uncertainty": 0.12,
                "status": "OBSERVED",
            }
            ingest_resp = await request(
                s,
                "student",
                f"/{aid}/sessions/{session_id}/frames",
                method="POST",
                body={"session_id": session_id, "frames": [f1, f2]},
            )
            assert ingest_resp.status_code == 200, ingest_resp.text
            ingest_data = ingest_resp.json()
            assert ingest_data["count"] == 2
            assert ingest_data["last_pts"] == 1033

            # 5. Ingest non-monotonic frame (pts 1010 <= last_pts 1033) is rejected
            f_bad = {**f1, "pts": 1010}
            bad_ingest = await request(
                s,
                "student",
                f"/{aid}/sessions/{session_id}/frames",
                method="POST",
                body={"session_id": session_id, "frames": [f_bad]},
            )
            assert bad_ingest.status_code == 422
            assert "PTS_NOT_MONOTONIC" in bad_ingest.text

            # 6. Verify Frame Immutability: attempt to update or delete a frame row raises exception
            async with async_sessionmaker(s.admin)() as db:
                with pytest.raises(DBAPIError, match="Observation frames are immutable"):
                    async with db.begin():
                        await db.execute(
                            text("UPDATE observation_frames SET pts = 9999 WHERE pts = 1000")
                        )
                with pytest.raises(DBAPIError, match="Observation frames are immutable"):
                    async with db.begin():
                        await db.execute(text("DELETE FROM observation_frames WHERE pts = 1000"))

            # 7. Query observations via GET API
            query_resp = await request(s, "student", f"/{aid}?start_pts=1000&end_pts=1050")
            assert query_resp.status_code == 200, query_resp.text
            frames = query_resp.json()
            assert len(frames) == 2
            assert frames[0]["pts"] == 1000
            assert frames[1]["pts"] == 1033
            assert frames[1]["person_count"] == 2
            assert frames[1]["objects"][0]["label"] == "phone"
            assert frames[1]["objects"][0]["association"]["status"] == "UNKNOWN_OWNERSHIP"
            # New dashboard query returns the latest camera observation, never
            # screen data, and retains the existing tenant authorization check.
            latest = await request(s, "student", f"/{aid}?latest=true&source=camera&limit=1")
            assert latest.status_code == 200 and latest.json()[0]["pts"] == 1033
            screen = await request(s, "student", f"/{aid}?latest=true&source=screen_share")
            assert screen.status_code == 200 and screen.json() == []
            foreign_latest = await request(
                s, "foreign_admin", f"/{aid}?latest=true&source=camera&limit=1"
            )
            assert foreign_latest.status_code in (403, 404)

            # 8. Query summary metrics via GET API
            summary_resp = await request(s, "student", f"/{aid}/summary")
            assert summary_resp.status_code == 200, summary_resp.text
            summary = summary_resp.json()
            assert summary["total_frames"] == 2
            assert summary["multiple_person_frames"] == 1
            assert summary["phone_detected_frames"] == 1
            assert summary["looking_away_frames"] == 1
            assert summary["duration_seconds"] == 0.033

            # 9. Tenant Isolation: foreign admin/student cannot read observations
            foreign_resp = await request(s, "foreign_admin", f"/{aid}")
            assert foreign_resp.status_code in (403, 404)

    asyncio.run(scenario())
