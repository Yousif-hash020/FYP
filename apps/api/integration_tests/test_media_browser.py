"""Actual SFU/browser media gate: canvas fixtures only, never a physical camera."""

import asyncio
import json
import logging
import os
import shutil
import subprocess
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
import uvicorn
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from integration_tests.test_attempts_database import command
from integration_tests.test_attempts_database import request as attempt_request
from integration_tests.test_directory_database import seed_profiles
from integration_tests.test_exams_database import create, member, request, revision
from integration_tests.test_media_database import media_stack
from neuroproctor.modules.authorization.models import AssignmentRow
from neuroproctor.modules.exams.models import ExamRow


def test_two_student_actual_sfu_isolation_revocation_and_turn(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="neuroproctor.media")

    async def scenario() -> None:
        async with media_stack() as s:
            await seed_profiles(s)
            exam = await create(s)
            for label in ("student", "other_student"):
                exam = await member(s, exam, label)
            exam = await member(s, exam, "invigilator", invigilator=True)
            result = await request(
                s, "exam_admin", "POST", f"/{exam['id']}/publish", revision(exam)
            )
            assert result.status_code == 200, result.text
            async with async_sessionmaker(s.admin)() as db, db.begin():
                row = await db.get(ExamRow, UUID(str(exam["id"])))
                assert row is not None
                row.start_at = datetime.now(UTC) - timedelta(minutes=1)
                row.end_at = row.start_at + timedelta(hours=1)
                scope = await db.scalar(
                    select(AssignmentRow.id).where(
                        AssignmentRow.principal_id == s.ids["invigilator"],
                        AssignmentRow.scope_type == "exam",
                        AssignmentRow.scope_id == row.id,
                        AssignmentRow.revoked.is_(False),
                    )
                )
                assert scope is not None
            students: list[dict[str, object]] = []
            attempts: list[tuple[str, dict[str, object], UUID]] = []
            for label in ("student", "other_student"):
                joined = await attempt_request(s, label, "POST", f"/exams/{exam['id']}/join", {})
                assert joined.status_code == 200
                attempt, device = dict(joined.json()), uuid4()
                for action, extras in (
                    ("check_in", {"path": "standard"}),
                    ("acknowledge", {"policy_version": 1}),
                    ("ready", {}),
                    ("start", {}),
                ):
                    started = await attempt_request(
                        s,
                        label,
                        "POST",
                        f"/{attempt['id']}/student-actions/{action}",
                        command(attempt, device, **extras),
                    )
                    assert started.status_code == 200, started.text
                    attempt = dict(started.json())
                students.append(
                    {
                        "attemptId": str(attempt["id"]),
                        "deviceId": str(device),
                        "generation": attempt["lease_generation"],
                        "session": s.sessions[label].session_id,
                    }
                )
                attempts.append((label, attempt, device))

            async def heartbeat_fixture() -> None:
                while True:
                    await asyncio.sleep(20)
                    for label, attempt, device in attempts:
                        tick = await attempt_request(
                            s,
                            label,
                            "POST",
                            f"/{attempt['id']}/student-actions/heartbeat",
                            command(attempt, device),
                        )
                        assert tick.status_code == 200, "Synthetic fixture heartbeat failed"
                        attempt.clear()
                        attempt.update(tick.json())

            server = uvicorn.Server(
                uvicorn.Config(
                    s.app,
                    host="127.0.0.1",
                    port=8010,
                    access_log=False,
                    log_level="warning",
                    ws_max_size=65536,
                    ws_max_queue=4,
                )
            )
            serving = asyncio.create_task(server.serve())
            heartbeat = asyncio.create_task(heartbeat_fixture())
            resources: list[dict[str, object]] = []
            resource_started = time.perf_counter()

            async def measure_resources() -> None:
                docker = shutil.which("docker")
                if docker is None:
                    raise RuntimeError("Docker required for actual SFU resource measurements")
                while True:
                    sample = await asyncio.to_thread(
                        subprocess.run,
                        [
                            docker,
                            "stats",
                            "--no-stream",
                            "--format",
                            "{{json .}}",
                            "neuroproctor-enterprise-livekit-1",
                        ],
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        timeout=10,
                    )
                    if sample.returncode:
                        raise RuntimeError("Actual SFU resource measurement failed")
                    report = json.loads(sample.stdout)
                    resources.append(
                        {
                            "elapsed_seconds": round(time.perf_counter() - resource_started, 3),
                            **{
                                key: report[key]
                                for key in (
                                    "CPUPerc",
                                    "MemUsage",
                                    "MemPerc",
                                    "NetIO",
                                    "BlockIO",
                                    "PIDs",
                                )
                            },
                        }
                    )
                    await asyncio.sleep(1)

            measuring = asyncio.create_task(measure_resources())
            try:
                for _ in range(100):
                    if server.started:
                        break
                    if serving.done():
                        await serving
                        raise RuntimeError("Synthetic media API stopped before readiness")
                    await asyncio.sleep(0.05)
                if not server.started:
                    raise RuntimeError("Synthetic media API startup timed out")
                npm = shutil.which("npm")
                if npm is None:
                    raise RuntimeError("npm required for actual media browser gate")
                completed = await asyncio.to_thread(
                    subprocess.run,
                    [
                        npm,
                        "exec",
                        "--",
                        "playwright",
                        "test",
                        "--config",
                        "playwright.media.config.ts",
                    ],
                    cwd=Path(__file__).resolve().parents[2] / "web",
                    env={
                        **os.environ,
                        "NP_MEDIA_STUDENTS": json.dumps(students),
                        "NP_MEDIA_STAFF_SESSION": s.sessions["invigilator"].session_id,
                        "NP_MEDIA_ADMIN_SESSION": s.sessions["university_admin"].session_id,
                        "NP_MEDIA_SCOPE_ID": str(scope),
                    },
                )
                assert completed.returncode == 0, "Actual SFU/media/relay browser gate failed"
                if heartbeat.done():
                    await heartbeat
                if measuring.done():
                    await measuring
                assert resources, "No actual SFU resource samples captured"
                evidence = (
                    Path(__file__).resolve().parents[3]
                    / "artifacts"
                    / "test-results"
                    / "media-resource-measurement.json"
                )
                evidence.write_text(
                    json.dumps(
                        {
                            "scope": "LOCAL_SYNTHETIC_TWO_STUDENT_TWO_VIEWER_BROWSER_RUN",
                            "limits": {"memory_mib": 512, "cpus": 2},
                            "capacity_30": "UNVERIFIED",
                            "samples": resources,
                            "note": (
                                "Docker cumulative network counters; snapshots include browser "
                                "startup/active media; not a production SLO or capacity benchmark."
                            ),
                        },
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
            finally:
                measuring.cancel()
                await asyncio.gather(measuring, return_exceptions=True)
                heartbeat.cancel()
                await asyncio.gather(heartbeat, return_exceptions=True)
                server.should_exit = True
                try:
                    await asyncio.wait_for(serving, timeout=10)
                except TimeoutError:
                    serving.cancel()
                    raise RuntimeError("Synthetic media API did not stop") from None

    asyncio.run(scenario())
