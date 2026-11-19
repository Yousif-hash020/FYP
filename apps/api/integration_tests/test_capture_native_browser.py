"""Controlled Chromium media APIs against disposable PostgreSQL/API/SFU fixtures."""

import asyncio
import json
import logging
import os
import shutil
import subprocess
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs
from uuid import UUID, uuid4

import httpx
import uvicorn
from fastapi import HTTPException, Request
from sqlalchemy.ext.asyncio import async_sessionmaker
from starlette.types import Message, Receive, Scope, Send
from starlette.websockets import WebSocket

from integration_tests.native_capture_evidence import GROUP_CASES, validate_matrix
from integration_tests.test_attempts_database import request as attempt_request
from integration_tests.test_directory_database import seed_profiles
from integration_tests.test_exams_database import exam_body, request, revision
from integration_tests.test_media_database import media_stack
from neuroproctor.modules.exams.models import ExamRow


def test_native_capture_browser_matrix() -> None:
    class SafeMediaObserver(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            text = record.getMessage()
            if text.startswith(
                (
                    "media_private_signaling_ready",
                    "media_first_signal",
                    "media_signaling_peer_closed",
                    "media_connection_ended code=",
                )
            ):
                print("Native gateway event: " + text, flush=True)

    async def scenario() -> None:
        # Separate expendable attempts prevent lease reuse after navigation or
        # terminal actions. This does not widen production deadlines or retries.
        async with media_stack(timeout_seconds=1800) as s:
            await seed_profiles(s)

            async def paced_request(
                method: str, path: str, body: dict[str, object]
            ) -> httpx.Response:
                for retry in range(3):
                    response = await request(s, "exam_admin", method, path, body)
                    if response.status_code != 429:
                        return response
                    assert response.json()["code"] == "ACTION_RATE_LIMITED"
                    if retry == 2:
                        raise AssertionError("Synthetic fixture action budget did not recover")
                    print(
                        "Synthetic fixture reached API budget; waiting61s before retry", flush=True
                    )
                    await asyncio.sleep(61)
                raise AssertionError("Unreachable fixture retry")

            fixtures: dict[str, dict[str, str]] = {}
            names: tuple[str, ...] = (
                "permissions",
                "screen",
                "screen-cancel",
                "recovery",
                "navigation",
                "submit",
                "logout",
                "deadline",
            )
            diagnostic = set(filter(None, os.environ.get("NP_NATIVE_SCENARIOS", "").split(",")))
            if diagnostic:
                assert diagnostic <= set(names), "Unknown diagnostic native scenario"
                names = tuple(name for name in names if name in diagnostic)
            for name in names:
                label = "other_student" if name == "logout" else "student"
                created = await paced_request("POST", "", exam_body())
                assert created.status_code == 201
                exam = dict(created.json())
                changed = await paced_request(
                    "PUT",
                    f"/{exam['id']}/policy",
                    {
                        "policy": {
                            "camera_required": True,
                            "screen_required": True,
                            "coverage_notice": "Controlled test only. No recording or analysis.",
                        },
                        **revision(exam),
                    },
                )
                assert changed.status_code == 200
                exam = dict(changed.json())
                for category, principal in (
                    ("enrollments", label),
                    ("invigilators", "invigilator"),
                ):
                    enrolled = await paced_request(
                        "PUT", f"/{exam['id']}/{category}/{s.ids[principal]}", revision(exam)
                    )
                    assert enrolled.status_code == 200
                    exam = dict(enrolled.json())
                published = await paced_request("POST", f"/{exam['id']}/publish", revision(exam))
                assert published.status_code == 200
                async with async_sessionmaker(s.admin)() as db, db.begin():
                    row = await db.get(ExamRow, UUID(str(exam["id"])))
                    assert row is not None
                    row.start_at = datetime.now(UTC) - timedelta(minutes=1)
                    row.end_at = datetime.now(UTC) + timedelta(seconds=1800)
                joined = await attempt_request(s, label, "POST", f"/exams/{exam['id']}/join", {})
                assert joined.status_code == 200
                fixtures[name] = {
                    "session": s.sessions[label].session_id,
                    "attemptId": str(joined.json()["id"]),
                    "examId": str(exam["id"]),
                }

            @s.app.post("/api/__test/native-deadline")
            async def arm_synthetic_deadline(incoming: Request) -> dict[str, str]:
                # Only this disposable fixture app owns this route. A fixed
                # synthetic exam is armed before its UI opens/acquires tracks.
                if (
                    incoming.cookies.get("np_session") != s.sessions["student"].session_id
                    or incoming.headers.get("origin") != "http://127.0.0.1:4175"
                ):
                    raise HTTPException(status_code=403)
                if "deadline" not in fixtures:
                    raise HTTPException(status_code=404)
                async with async_sessionmaker(s.admin)() as db, db.begin():
                    row = await db.get(ExamRow, UUID(fixtures["deadline"]["examId"]))
                    assert row is not None
                    row.end_at = datetime.now(UTC) + timedelta(seconds=120)
                return {"scope": "DISPOSABLE_SYNTHETIC_EXAM_ONLY"}

            async def observed_app(scope: Scope, receive: Receive, send: Send) -> None:
                first_frame = True
                observed_http = scope["type"] == "http" and (
                    scope["path"].endswith("/grants") or scope["path"].endswith("/auth/csrf")
                )
                started = time.monotonic()
                if observed_http:
                    print(
                        "Native HTTP start: "
                        + json.dumps(
                            {
                                "method": scope["method"],
                                "endpoint": "grants"
                                if scope["path"].endswith("/grants")
                                else "csrf",
                            }
                        ),
                        flush=True,
                    )
                if scope["type"] == "websocket":
                    socket = WebSocket(scope, receive, send)
                    print(
                        "Native signaling input: "
                        + json.dumps(
                            {
                                "origin": socket.headers.get("origin"),
                                "fixture_cookie_matches": socket.cookies.get("np_session")
                                in {
                                    s.sessions["student"].session_id,
                                    s.sessions["other_student"].session_id,
                                },
                                "query_keys": sorted(
                                    parse_qs(scope.get("query_string", b"").decode())
                                ),
                            }
                        ),
                        flush=True,
                    )

                async def observed_send(message: Message) -> None:
                    nonlocal first_frame
                    if message["type"] == "websocket.send" and first_frame:
                        first_frame = False
                        print(
                            "Native first signal delivered: "
                            + json.dumps(
                                {
                                    "elapsed": round(time.monotonic() - started, 3),
                                    "format": "binary"
                                    if message.get("bytes") is not None
                                    else "text",
                                }
                            ),
                            flush=True,
                        )
                    if message["type"] == "websocket.accept":
                        print(
                            "Native signaling accepted: "
                            + json.dumps({"elapsed": round(time.monotonic() - started, 3)}),
                            flush=True,
                        )
                    if observed_http and message["type"] == "http.response.start":
                        print(
                            "Native HTTP response: "
                            + json.dumps(
                                {
                                    "method": scope["method"],
                                    "status": message["status"],
                                    "elapsed": round(time.monotonic() - started, 3),
                                }
                            ),
                            flush=True,
                        )
                    if message["type"] == "websocket.close":
                        print(
                            "Native signaling close: "
                            + json.dumps(
                                {
                                    "code": message.get("code"),
                                    "reason": message.get("reason"),
                                }
                            ),
                            flush=True,
                        )
                    await send(message)

                try:
                    await s.app(scope, receive, observed_send)
                finally:
                    if scope["type"] == "websocket":
                        print(
                            "Native signaling ended: "
                            + json.dumps({"elapsed": round(time.monotonic() - started, 3)}),
                            flush=True,
                        )

            server = uvicorn.Server(
                uvicorn.Config(
                    observed_app, host="127.0.0.1", port=8010, access_log=False, log_level="warning"
                )
            )
            serving = asyncio.create_task(server.serve())
            try:
                for _ in range(100):
                    if server.started:
                        break
                    if serving.done():
                        await serving
                        raise RuntimeError("Native fixture API exited before readiness")
                    await asyncio.sleep(0.05)
                assert server.started, "Native fixture API readiness failed"
                npm = shutil.which("npm")
                assert npm is not None, "Pinned npm/Playwright required"
                project = Path(__file__).resolve().parents[3]
                git = shutil.which("git")
                assert git is not None, "Git source binding required"
                source_commit = subprocess.check_output(  # noqa: S603 - fixed args, resolved Git
                    [git, "rev-parse", "HEAD"], cwd=project, text=True
                ).strip()
                run_id = uuid4().hex
                browser_command = [
                    npm,
                    "exec",
                    "--",
                    "playwright",
                    "test",
                    "--config",
                    "playwright.capture-native.config.ts",
                ]
                if diagnostic:
                    assert len(diagnostic) == 1, "Run one diagnostic scenario at a time"
                    selected = next(iter(diagnostic))
                    browser_command.extend(
                        [
                            "--project",
                            "native-picker-reject"
                            if selected == "screen-cancel"
                            else "native-media",
                            "--grep",
                            selected,
                        ]
                    )
                completed = await asyncio.to_thread(
                    subprocess.run,
                    browser_command,
                    cwd=Path(__file__).resolve().parents[2] / "web",
                    env={
                        **os.environ,
                        "NP_NATIVE_FIXTURES": json.dumps(fixtures),
                        "NP_NATIVE_RUN_ID": run_id,
                        "NP_NATIVE_SOURCE_COMMIT": source_commit,
                        "NP_MEDIA_STAFF_SESSION": s.sessions["invigilator"].session_id,
                    },
                )
                assert completed.returncode == 0, "Controlled native browser matrix failed"
                if diagnostic:
                    print(
                        "DIAGNOSTIC SCENARIO PASS ONLY; no complete matrix acceptance", flush=True
                    )
                    return
                reports = project / "artifacts" / "test-results"
                records = {
                    group: json.loads(
                        (reports / "capture-native-auto-cases" / f"{group}.json").read_text(
                            encoding="utf-8"
                        )
                    )
                    for group in GROUP_CASES
                }
                matrix = validate_matrix(records, run_id, source_commit)
                (reports / "capture-native-auto-matrix.json").write_text(
                    json.dumps(matrix, indent=2) + "\n", encoding="utf-8"
                )
            finally:
                server.should_exit = True
                try:
                    await asyncio.wait_for(serving, timeout=10)
                except TimeoutError:
                    serving.cancel()
                    await asyncio.gather(serving, return_exceptions=True)
                    raise RuntimeError("Native fixture API did not stop") from None

    observer = SafeMediaObserver()
    logger = logging.getLogger("neuroproctor.media")
    previous_level = logger.level
    logger.addHandler(observer)
    logger.setLevel(logging.INFO)
    try:
        asyncio.run(scenario())
    finally:
        logger.removeHandler(observer)
        logger.setLevel(previous_level)
