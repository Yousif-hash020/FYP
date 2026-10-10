"""Real browser/API/Postgres check with trusted synthetic sessions, not an OIDC claim."""

from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
from pathlib import Path

import uvicorn

from integration_tests.test_authorization_database import stack
from integration_tests.test_directory_database import seed_profiles


def test_browser_uses_actual_directory_api_and_database() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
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
                        raise RuntimeError("Synthetic browser API stopped before readiness")
                    await asyncio.sleep(0.05)
                if not server.started:
                    raise RuntimeError("Synthetic browser API startup timed out")
                npm = shutil.which("npm")
                if npm is None:
                    raise RuntimeError("npm is required for the browser integration gate")
                result = await asyncio.to_thread(
                    subprocess.run,
                    [
                        npm,
                        "exec",
                        "--",
                        "playwright",
                        "test",
                        "--config",
                        "playwright.directory.config.ts",
                    ],
                    cwd=Path(__file__).resolve().parents[2] / "web",
                    env={
                        **os.environ,
                        "NP_DIRECTORY_ADMIN_SESSION": s.sessions["university_admin"].session_id,
                        "NP_DIRECTORY_STUDENT_SESSION": s.sessions["student"].session_id,
                        "NP_DIRECTORY_OTHER_STUDENT_ID": str(s.ids["other_student"]),
                        "NP_DIRECTORY_STUDENT_ID": str(s.ids["student"]),
                    },
                )
                assert result.returncode == 0, "Actual directory browser/API gate failed"
            finally:
                server.should_exit = True
                try:
                    await asyncio.wait_for(task, timeout=10)
                except TimeoutError:
                    task.cancel()
                    raise RuntimeError("Synthetic browser API did not stop cleanly") from None

    asyncio.run(scenario())
