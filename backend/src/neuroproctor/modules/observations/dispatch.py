"""Bounded private camera jobs after an authorized recorder accepts its command.

No caller chooses a worker, publisher, room, track or model. The owning authority
selects and revalidates those values. Native dependencies remain an explicitly
injected runtime adapter, never imports in the ordinary API environment.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from uuid import UUID

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.evidence.models import Recording
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.observations.camera_authority import CameraAuthority, CameraJob

CameraJobRunner = Callable[[str, CameraAuthority, CameraJob], Awaitable[object]]


class CameraDispatcher:
    def __init__(self, authority: CameraAuthority, url: str, runner: CameraJobRunner) -> None:
        self.authority, self.url, self.runner = authority, url, runner
        self.tasks: dict[UUID, asyncio.Task[None]] = {}
        self._admission = asyncio.Lock()
        self._closed = False
        self.failed_jobs = 0
        self.rejected_jobs = 0

    async def start(self, current: UserSession, recording: Recording) -> bool:
        if recording.source != "camera" or recording.state not in {"REQUESTED", "RECORDING"}:
            return False
        async with self._admission:
            if self._closed or (recording.id not in self.tasks and len(self.tasks) >= 2):
                self.rejected_jobs += 1
                logging.getLogger("neuroproctor.camera").warning("camera_dispatch_capacity")
                return False
            if recording.id in self.tasks:
                return True
            task = asyncio.create_task(
                self._run(current, recording), name="private-camera-observation"
            )
            self.tasks[recording.id] = task

            def finished(completed: asyncio.Task[None]) -> None:
                # A task cancelled before its first step never enters _run's finally.
                if self.tasks.get(recording.id) is completed:
                    self.tasks.pop(recording.id)

            task.add_done_callback(finished)
            return True

    async def _run(self, current: UserSession, recording: Recording) -> None:
        job = None
        try:
            # Includes SQL/SFU admission and the existing <=30s capability lease.
            async with asyncio.timeout(35):
                job = await self.authority.issue_for_recording(
                    current.session_id, recording.attempt_id, recording.id
                )
                await self.runner(self.url, self.authority, job)
        except ApiError as error:
            self.rejected_jobs += 1
            logging.getLogger("neuroproctor.camera").warning(
                "camera_dispatch_denied code=%s", error.code
            )
        except Exception as error:
            self.failed_jobs += 1
            # No exception text: it can contain URLs, tokens or frame content.
            logging.getLogger("neuroproctor.camera").warning(
                "camera_dispatch_failed kind=%s", type(error).__name__
            )
        finally:
            try:
                if job is not None:
                    await asyncio.wait_for(self.authority.release(job), timeout=3)
            except Exception:
                # release() requests durable guard eviction before SFU removal.
                self.failed_jobs += 1
                logging.getLogger("neuroproctor.camera").warning("camera_dispatch_cleanup_pending")

    async def stop(self, recording_id: UUID) -> None:
        task = self.tasks.get(recording_id)
        if task is not None:
            task.cancel()
            await self._drain((task,))

    async def _drain(self, tasks: tuple[asyncio.Task[None], ...]) -> None:
        if not tasks:
            return
        _, pending = await asyncio.wait(tasks, timeout=5)
        if pending:
            self.failed_jobs += 1
            logging.getLogger("neuroproctor.camera").warning("camera_dispatch_shutdown_pending")

    async def close(self) -> None:
        async with self._admission:
            self._closed = True
            tasks = tuple(self.tasks.values())
            for task in tasks:
                task.cancel()
        await self._drain(tasks)
