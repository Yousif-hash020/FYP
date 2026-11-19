"""Opt-in synthetic lifecycle fixture with a real API process, Redis and SFU.

Uses a retained synthetic PostgreSQL database. No DB deletion/downgrade, physical
capture, model inference or public test-control endpoint. Operator commands are
read only from a local command file. Browser cookies stay in ignored state files.
"""

import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
from uuid import UUID, uuid4

from local_database import ROOT, database_url, local_environment


def backend() -> None:
    import uvicorn

    uvicorn.run(
        "neuroproctor.main:create_app",
        factory=True,
        host="127.0.0.1",
        port=8010,
        access_log=False,
        log_level="warning",
    )


async def run(database: str) -> None:
    if not database.startswith("np_authz_test_") or not database[14:].isalnum():
        raise ValueError("Use only the retained synthetic verification database")
    values = local_environment()
    os.environ.update(
        {
            "NP_TEST_ADMIN_DATABASE_URL": database_url(values, database),
            "NP_TEST_RUNTIME_DATABASE_URL": database_url(
                values, database, runtime=True
            ),
        }
    )
    for path in ("apps/api", "apps/api/src", "ml"):
        sys.path.insert(0, str(ROOT / path))
    import httpx
    from pydantic import SecretStr

    from integration_tests.test_authorization_database import Stack
    from integration_tests.test_evidence_database import recordable, repository
    from integration_tests.test_attempts_database import (
        request as attempt_request,
        command,
    )
    from monitoring.application import run_camera_job
    from neuroproctor.modules.evidence.models import RecordingCreate
    from neuroproctor.modules.identity.service import IdentityService
    from neuroproctor.modules.identity.store import RedisIdentityStore
    from neuroproctor.modules.media.control import LiveKitControl
    from neuroproctor.modules.media.guard import MediaLeaseStore
    from neuroproctor.modules.media.repository import SQLMediaRepository
    from neuroproctor.modules.media.tokens import LiveKitSigner
    from neuroproctor.modules.attempts.media_access import SQLAttemptMediaAccess
    from neuroproctor.modules.exams.attempt_access import SQLAttemptExamAccess
    from neuroproctor.modules.directory.eligibility import SQLDirectoryEligibility
    from neuroproctor.modules.observations.camera_authority import CameraAuthority

    directory = ROOT / "artifacts/test-results/sprint25-browser-fixture"
    directory.mkdir(parents=True, exist_ok=True)
    journal = directory / f"guard-{uuid4().hex}.sqlite"
    redis_name = "np-sprint25-redis-" + uuid4().hex
    subprocess.run(
        [
            "docker",
            "run",
            "-d",
            "--pull",
            "never",
            "--name",
            redis_name,
            "--label",
            "neuroproctor.fixture=sprint25",
            "-p",
            "127.0.0.1:16379:6379",
            "--memory",
            "96m",
            "--cpus",
            "0.5",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges:true",
            "mirror.gcr.io/library/redis:8-alpine@sha256:3811787313eba226a2ef38658c6ccb91cd5e110edc89c37767de373120a0e5a0",
            "redis-server",
            "--save",
            "",
            "--appendonly",
            "no",
            "--maxmemory",
            "48mb",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    s = Stack()
    await s.seed()
    _, attempt, device = await recordable(s)
    store = RedisIdentityStore.from_url("redis://127.0.0.1:16379/0")
    for session in s.sessions.values():
        await store.save_session(session, 3600)
    access = s.app.state.authorization_repository
    identity = IdentityService(
        store,
        s.app.state.identity_service._provider,
        transaction_ttl=300,
        session_ttl=3600,
        current_status=access.identity_is_active,
        issue_epoch=access.identity_epoch,
    )
    s.app.state.identity_service = identity
    signer = LiveKitSigner(
        values["NEUROPROCTOR_LIVEKIT_API_KEY"],
        SecretStr(values["NEUROPROCTOR_LIVEKIT_API_SECRET"]),
    )
    control = LiveKitControl("http://127.0.0.1:7880", signer)
    leases = MediaLeaseStore(journal)
    media = SQLMediaRepository(
        access,
        SQLAttemptMediaAccess(SQLAttemptExamAccess(), SQLDirectoryEligibility()),
        signer,
    )
    authority = CameraAuthority(
        identity,
        media,
        control,
        leases,
        repository(s),
        s.app.state.observation_repository,
    )
    environment = {
        **os.environ,
        **{k: v for k, v in values.items() if k.startswith("NEUROPROCTOR_")},
        "NEUROPROCTOR_ENVIRONMENT": "development",
        "NEUROPROCTOR_AUTHORIZATION_DATABASE_URL": database_url(
            values, database, runtime=True
        ),
        "NEUROPROCTOR_REDIS_URL": "redis://127.0.0.1:16379/0",
        "NEUROPROCTOR_MEDIA_ENABLED": "true",
        "NEUROPROCTOR_LIVEKIT_URL": "http://127.0.0.1:7880",
        "NEUROPROCTOR_MEDIA_GUARD_PATH": str(journal),
        "NEUROPROCTOR_ALLOWED_ORIGINS": '["http://127.0.0.1:4177"]',
        "PYTHONPATH": os.pathsep.join(
            str(ROOT / p) for p in ("apps/api/src", "apps/api", "ml")
        ),
    }
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    logs = []
    processes = []
    worker_task = None
    job = None
    stop = asyncio.Event()
    commands = directory / f"commands-{uuid4().hex}.jsonl"
    commands.touch(exist_ok=False)
    events_path = directory / f"events-{uuid4().hex}.jsonl"

    def emit(item):
        with events_path.open("a", encoding="utf-8") as output:
            output.write(json.dumps(item) + "\n")
        print(json.dumps(item), flush=True)

    def spawn(arguments, name, *, env=environment, cwd=ROOT):
        output = (directory / name).open("ab")
        logs.append(output)
        process = subprocess.Popen(
            arguments,
            cwd=cwd,
            env=env,
            stdout=output,
            stderr=subprocess.STDOUT,
            creationflags=flags,
        )
        processes.append(process)
        return process

    async def ready(url, process):
        async with httpx.AsyncClient(timeout=1, trust_env=False) as client:
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError("Fixture process ended before readiness")
                try:
                    response = await client.get(url)
                    if response.status_code == 200:
                        return
                except httpx.HTTPError:
                    pass
                await asyncio.sleep(0.1)
        raise RuntimeError("Fixture readiness predicate timed out")

    def states():
        for label, role in (("student", "student"), ("invigilator", "invigilator")):
            state = {
                "cookies": [
                    {
                        "name": "np_session",
                        "value": s.sessions[label].session_id,
                        "domain": "127.0.0.1",
                        "path": "/",
                        "expires": -1,
                        "httpOnly": True,
                        "secure": False,
                        "sameSite": "Lax",
                    }
                ],
                "origins": [],
            }
            (directory / f"{role}-state.json").write_text(json.dumps(state))

    async def heartbeat():
        while not stop.is_set():
            await asyncio.sleep(15)
            response = await attempt_request(
                s,
                "student",
                "POST",
                f"/{attempt['id']}/student-actions/heartbeat",
                command(attempt, device),
            )
            if response.status_code != 200:
                raise RuntimeError("Synthetic attempt heartbeat failed")
            attempt.clear()
            attempt.update(response.json())

    try:
        guard = spawn(
            [sys.executable, "-m", "neuroproctor.modules.media.guard"], "guard.log"
        )
        deadline = time.monotonic() + 30
        while True:
            try:
                leases.ready()
                break
            except Exception:
                if guard.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError("Fixture guard readiness failed") from None
                await asyncio.sleep(0.1)
        api = spawn(
            [str(ROOT / "apps/api/.venv/Scripts/python.exe"), __file__, "--backend"],
            "api.log",
        )
        await ready("http://127.0.0.1:8010/health/live", api)
        web = spawn(
            [
                "npm.cmd",
                "run",
                "dev",
                "--",
                "--host",
                "127.0.0.1",
                "--port",
                "4177",
                "--strictPort",
            ],
            "web.log",
            cwd=ROOT / "apps/web",
            env={**environment, "NP_TEST_API_PROXY": "http://127.0.0.1:8010"},
        )
        await ready("http://127.0.0.1:4177", web)
        states()
        ticking = asyncio.create_task(heartbeat())
        initial = {
            "state": "READY",
            "attempt_id": attempt["id"],
            "device_id": str(device),
            "lease_generation": attempt["lease_generation"],
            "database": database,
            "commands": str(commands.relative_to(ROOT)),
            "events": str(events_path.relative_to(ROOT)),
            "state_directory": str(directory.relative_to(ROOT)),
            "test_origin": "http://127.0.0.1:4177",
        }
        (directory / "ready.json").write_text(json.dumps(initial, indent=2))
        emit(initial)
        reader = commands.open(encoding="utf-8")
        while True:
            raw = reader.readline()
            if not raw:
                if ticking.done():
                    await ticking
                await asyncio.sleep(0.1)
                continue
            body = json.loads(raw)
            action = body["action"]
            if action == "quit":
                break
            if action == "backend_restart":
                api.terminate()
                await asyncio.to_thread(api.wait, 5)
                api = spawn(
                    [
                        str(ROOT / "apps/api/.venv/Scripts/python.exe"),
                        __file__,
                        "--backend",
                    ],
                    "api.log",
                )
                await ready("http://127.0.0.1:8010/health/live", api)
            elif action == "sfu_restart":
                await asyncio.to_thread(
                    subprocess.run,
                    [
                        "docker",
                        "restart",
                        "--time",
                        "2",
                        "neuroproctor-enterprise-livekit-1",
                    ],
                    check=True,
                    stdout=subprocess.DEVNULL,
                )
                await control.healthy()
            elif action == "worker_start":
                current = await identity.session(s.sessions["invigilator"].session_id)
                recording = await authority.recordings.create(
                    current,
                    UUID(str(attempt["id"])),
                    RecordingCreate(
                        command_id=uuid4(), policy_version=1, source="camera"
                    ),
                    uuid4(),
                )
                job = await authority.issue(
                    current.session_id, UUID(body["viewer_grant_id"]), recording.id
                )
                worker_task = asyncio.create_task(
                    run_camera_job("ws://127.0.0.1:7880", authority, job)
                )
            elif action == "worker_revoke":
                if job is None:
                    raise ValueError("No worker job")
                await media.revoke(
                    s.sessions["invigilator"], job.scope.viewer_grant_id, uuid4()
                )
                await asyncio.wait_for(worker_task, 5)
                assert not await authority.authorize(job)
            elif action == "participants":
                if "room_id" not in body:
                    scope = await media.camera_scope(
                        s.sessions["invigilator"], UUID(body["viewer_grant_id"])
                    )
                    room_id = scope.room_id
                else:
                    room_id = UUID(body["room_id"])
                response = await control.client.post(
                    control.origin + "/twirp/livekit.RoomService/ListParticipants",
                    headers={
                        "Authorization": "Bearer "
                        + signer.administration(room_id).get_secret_value()
                    },
                    json={"room": str(room_id)},
                )
                assert response.status_code in (200, 404)
                participants = (
                    response.json().get("participants", [])
                    if response.status_code == 200
                    else []
                )
                emit(
                    {
                        "state": "PARTICIPANTS",
                        "room_id": str(room_id),
                        "count": len(participants),
                        "identities": [p["identity"] for p in participants],
                    }
                )
            elif action == "room_recreate":
                room_id = UUID(body["room_id"])
                response = await control.client.post(
                    control.origin + "/twirp/livekit.RoomService/DeleteRoom",
                    headers={
                        "Authorization": "Bearer "
                        + signer.administration(room_id, create=True).get_secret_value()
                    },
                    json={"room": str(room_id)},
                )
                assert response.status_code in (200, 404)
                await control.create(room_id)
            else:
                raise ValueError("Unknown owned-fixture operation")
            if ticking.done():
                await ticking
            emit({"state": "DONE", "action": action})
        reader.close()
        ticking.cancel()
        await asyncio.gather(ticking, return_exceptions=True)
    finally:
        stop.set()
        if worker_task is not None and not worker_task.done():
            await authority.close()
            await asyncio.gather(worker_task, return_exceptions=True)
        for process in reversed(processes):
            if process.poll() is None:
                if os.name == "nt":
                    # Owned subprocess tree, including npm's Vite child.
                    subprocess.run(
                        ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=True,
                    )
                else:
                    process.terminate()
                await asyncio.to_thread(process.wait, 5)
        for output in logs:
            output.close()
        await control.close()
        await store.close()
        await s.client.aclose()
        await s.runtime.dispose()
        await s.admin.dispose()
        subprocess.run(
            ["docker", "rm", "-f", redis_name], check=True, stdout=subprocess.DEVNULL
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", action="store_true")
    parser.add_argument("--database")
    args = parser.parse_args()
    if args.backend:
        backend()
    else:
        asyncio.run(run(args.database))
