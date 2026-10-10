"""Trusted synthetic server sessions against actual local API/PostgreSQL, not mock OIDC."""

import asyncio
import os
import shutil
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import uvicorn
from sqlalchemy.ext.asyncio import async_sessionmaker

from integration_tests.test_authorization_database import stack
from integration_tests.test_directory_database import seed_profiles
from integration_tests.test_exams_database import create, member, request, revision
from neuroproctor.modules.exams.models import ExamRow


def test_browser_uses_actual_attempts_api_and_database() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            exam = await create(s)
            exam = await member(s, exam, "student")
            exam = await member(s, exam, "other_student")
            exam = await member(s, exam, "invigilator", invigilator=True)
            response = await request(
                s, "exam_admin", "POST", f"/{exam['id']}/publish", revision(exam)
            )
            assert response.status_code == 200
            async with async_sessionmaker(s.admin)() as db, db.begin():
                row = await db.get(ExamRow, UUID(str(exam["id"])))
                assert row is not None
                row.title = "Synthetic Browser Attempt Exam"
                row.start_at = datetime.now(UTC) - timedelta(minutes=1)
                row.end_at = row.start_at + timedelta(hours=1)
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
                        raise RuntimeError("Synthetic Attempts API stopped before readiness")
                    await asyncio.sleep(0.05)
                if not server.started:
                    raise RuntimeError("Synthetic Attempts API startup timed out")
                npm = shutil.which("npm")
                if npm is None:
                    raise RuntimeError("npm is required for browser gate")
                result = await asyncio.to_thread(
                    subprocess.run,
                    [
                        npm,
                        "exec",
                        "--",
                        "playwright",
                        "test",
                        "--config",
                        "playwright.attempts.config.ts",
                    ],
                    cwd=Path(__file__).resolve().parents[2] / "web",
                    env={
                        **os.environ,
                        "NP_ATTEMPTS_STUDENT_SESSION": s.sessions["student"].session_id,
                        "NP_ATTEMPTS_MOBILE_STUDENT_SESSION": s.sessions[
                            "other_student"
                        ].session_id,
                        "NP_ATTEMPTS_INVIGILATOR_SESSION": s.sessions["invigilator"].session_id,
                        "NP_ATTEMPTS_REVIEWER_SESSION": s.sessions["reviewer"].session_id,
                        "NP_ATTEMPTS_EXAM_ID": str(exam["id"]),
                        "NP_ATTEMPTS_FOREIGN_TENANT": str(s.foreign_tenant),
                    },
                )
                assert result.returncode == 0, "Actual Attempts browser/API gate failed"
            finally:
                server.should_exit = True
                try:
                    await asyncio.wait_for(task, timeout=10)
                except TimeoutError:
                    task.cancel()
                    raise RuntimeError("Synthetic Attempts API did not stop") from None

    asyncio.run(scenario())
