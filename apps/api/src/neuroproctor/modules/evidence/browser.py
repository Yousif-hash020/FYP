"""Owned warm browser worker; bounded startup/jobs and structured results only."""

import asyncio
import json
import os
from pathlib import Path
from uuid import UUID

from neuroproctor.common.errors import ApiError


class RecordingBrowser:
    def __init__(self, runner: Path):
        self.runner = runner
        self.process: asyncio.subprocess.Process | None = None
        self.reading: asyncio.Task[None] | None = None
        self.pending: dict[str, asyncio.Future[tuple[str, str]]] = {}
        self.ready = False

    async def start(self) -> None:
        self.process = await asyncio.create_subprocess_exec(
            "node",
            str(self.runner),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            limit=4096,
        )
        try:
            if self.process.stdout is None:
                raise ValueError("Missing browser readiness channel")
            line = await asyncio.wait_for(self.process.stdout.readline(), timeout=45)
            if json.loads(line) != {"ready": True}:
                raise ValueError("Private browser failed readiness")
        except (ValueError, TimeoutError):
            await self.close()
            raise ApiError(
                "RECORDING_WORKER_UNAVAILABLE", "Private browser is not ready", 503
            ) from None
        self.ready = True
        self.reading = asyncio.create_task(self.receive())

    async def receive(self) -> None:
        if self.process is None or self.process.stdout is None:
            return
        try:
            while line := await self.process.stdout.readline():
                value = json.loads(line)
                if not isinstance(value, dict):
                    raise ValueError("Invalid browser result")
                future = self.pending.get(value.get("id", ""))
                if future is None or future.done():
                    continue
                outcome, phase = value.get("outcome"), value.get("phase")
                if outcome not in {"COMPLETE", "PARTIAL", "FAILED"} or phase not in {
                    "RUNNER",
                    "PLAN",
                    "CONNECT",
                    "TRACK",
                    "CODEC",
                    "RECORD",
                    "UPLOAD",
                }:
                    raise ValueError("Invalid browser result")
                future.set_result((outcome, phase))
        except (ValueError, OSError):
            pass
        finally:
            self.ready = False
            for future in self.pending.values():
                if not future.done():
                    future.set_exception(
                        ApiError("RECORDING_WORKER_UNAVAILABLE", "Private browser stopped", 503)
                    )

    async def record(self, origin: str, recording_id: UUID, cookie: str) -> tuple[str, str]:
        if (
            not self.ready
            or self.process is None
            or self.process.stdin is None
            or len(self.pending) >= 2
        ):
            raise ApiError(
                "RECORDING_WORKER_UNAVAILABLE", "Private browser cannot admit the job", 503
            )
        identifier = str(recording_id)
        future: asyncio.Future[tuple[str, str]] = asyncio.get_running_loop().create_future()
        self.pending[identifier] = future
        try:
            self.process.stdin.write(
                (json.dumps({"origin": origin, "id": identifier, "cookie": cookie}) + "\n").encode()
            )
            await self.process.stdin.drain()
            return await asyncio.wait_for(future, timeout=75)
        finally:
            self.pending.pop(identifier, None)

    async def close(self) -> None:
        self.ready = False
        process = self.process
        if process is not None and process.returncode is None:
            if process.stdin is not None:
                try:
                    process.stdin.write(b'{"action":"shutdown"}\n')
                    await process.stdin.drain()
                except (BrokenPipeError, ConnectionError):
                    pass
            try:
                await asyncio.wait_for(process.wait(), timeout=10)
            except TimeoutError:
                if os.name == "nt":
                    # Exact Node process created above and its owned browser children.
                    terminator = await asyncio.create_subprocess_exec(
                        "taskkill",
                        "/PID",
                        str(process.pid),
                        "/T",
                        "/F",
                        stdout=asyncio.subprocess.DEVNULL,
                        stderr=asyncio.subprocess.DEVNULL,
                    )
                    await terminator.wait()
                else:
                    process.kill()
                await process.wait()
        if self.reading is not None:
            self.reading.cancel()
            await asyncio.gather(self.reading, return_exceptions=True)
