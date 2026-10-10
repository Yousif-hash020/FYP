"""Actual browser/API/Postgres; trusted synthetic sessions, no OIDC claim."""

from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
from pathlib import Path

import uvicorn

from integration_tests.test_authorization_database import stack
from integration_tests.test_directory_database import seed_profiles
from integration_tests.test_exams_database import create, member, request, revision


def test_browser_uses_actual_exams_api_and_database() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            assigned = await create(s, day=8)
            body = {key: assigned[key] for key in ("course", "start_at", "end_at")}
            body.update(title="Synthetic Assigned Exam", **revision(assigned))
            response = await request(s, "exam_admin", "PATCH", f"/{assigned['id']}", body)
            assert response.status_code == 200
            assigned = await member(s, dict(response.json()), "invigilator", invigilator=True)
            foreign = await create(s, label="foreign_admin", day=8)
            server = uvicorn.Server(
                uvicorn.Config(
                    s.app, host="127.0.0.1", port=8010, access_log=False, log_level="warning"
                )
            )
            task = asyncio.create_task(server.serve())
            try:
                for _ in range(100):
                    if server.started:
                        break
                    if task.done():
                        await task
                        raise RuntimeError("Synthetic exam API stopped before readiness")
                    await asyncio.sleep(0.05)
                if not server.started:
                    raise RuntimeError("Synthetic exam API startup timed out")
                npm = shutil.which("npm")
                if npm is None:
                    raise RuntimeError("npm is required for browser integration")
                result = await asyncio.to_thread(
                    subprocess.run,
                    [
                        npm,
                        "exec",
                        "--",
                        "playwright",
                        "test",
                        "--config",
                        "playwright.exams.config.ts",
                    ],
                    cwd=Path(__file__).resolve().parents[2] / "web",
                    env={
                        **os.environ,
                        "NP_EXAMS_ADMIN_SESSION": s.sessions["university_admin"].session_id,
                        "NP_EXAMS_INVIGILATOR_SESSION": s.sessions["invigilator"].session_id,
                        "NP_EXAMS_STUDENT_SESSION": s.sessions["student"].session_id,
                        "NP_EXAMS_STUDENT_ID": str(s.ids["student"]),
                        "NP_EXAMS_INVIGILATOR_ID": str(s.ids["invigilator"]),
                        "NP_EXAMS_FOREIGN_ID": str(foreign["id"]),
                        "NP_EXAMS_ASSIGNED_ID": str(assigned["id"]),
                    },
                )
                assert result.returncode == 0, "Actual exam browser/API gate failed"
            finally:
                server.should_exit = True
                try:
                    await asyncio.wait_for(task, timeout=10)
                except TimeoutError:
                    task.cancel()
                    raise RuntimeError("Synthetic exam API did not stop cleanly") from None

    asyncio.run(scenario())
