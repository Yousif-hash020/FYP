"""Bounded webcam frame worker with authority rechecks and protected publisher port.

No JWT is minted here. Owning media/attempt services must grant the exact tenant,
attempt, participant and track. The LiveKit transport invokes submit only for an
authorized camera track; screen/audio are rejected before frame conversion.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from uuid import UUID

import numpy as np
from neuroproctor.modules.observations.contracts import FrameObservation

from monitoring.pipeline import SessionKey, UnifiedInferenceService


class CameraAuthorityEnded(PermissionError):
    """The owning authority rejected publication after a concurrent revocation."""


@dataclass(frozen=True)
class CameraLease:
    key: SessionKey
    room_id: str
    track_id: str
    expires_at: float


@dataclass(frozen=True)
class CameraFrame:
    participant_id: str
    track_id: str
    source: str
    kind: str
    rgb: np.ndarray
    pts: int
    timebase_num: int
    timebase_den: int
    segment_id: UUID


class WebcamWorker:
    def __init__(
        self,
        lease: CameraLease,
        service: UnifiedInferenceService,
        authorize: Callable[[CameraLease], Awaitable[bool]],
        publish: Callable[[CameraLease, FrameObservation], Awaitable[None]],
        *,
        sample_interval_seconds=0.5,
    ):
        if not 0.1 <= sample_interval_seconds <= 10 or not lease.room_id or not lease.track_id:
            raise ValueError("Invalid worker configuration")
        self.lease, self.service, self.authorize, self.publish = lease, service, authorize, publish
        self.interval = sample_interval_seconds
        self.queue = asyncio.Queue(maxsize=1)
        self.closed = False
        self.last_sample = None
        self.dropped_frames = 0
        self.published_frames = 0
        self.errors = 0
        self.terminal = False

    def submit(self, frame: CameraFrame):
        if self.closed:
            return False
        if (
            frame.source != "camera"
            or frame.kind != "video"
            or frame.participant_id != self.lease.key.participant_id
            or frame.track_id != self.lease.track_id
        ):
            raise PermissionError("Frame is outside authorized camera-track scope")
        if (
            not isinstance(frame.rgb, np.ndarray)
            or frame.rgb.dtype != np.uint8
            or frame.rgb.ndim != 3
            or frame.rgb.shape[2] != 3
            or not 16 <= frame.rgb.shape[0] <= 2160
            or not 16 <= frame.rgb.shape[1] <= 3840
        ):
            raise ValueError("Invalid or excessive camera frame")
        tick = time.monotonic()
        if self.last_sample is not None and tick - self.last_sample < self.interval:
            self.dropped_frames += 1
            return False
        self.last_sample = tick
        if self.queue.full():
            self.queue.get_nowait()
            self.queue.task_done()
            self.dropped_frames += 1
        # Copy only the selected frame: transport buffers may be reused by SDK.
        self.queue.put_nowait(replace(frame, rgb=np.ascontiguousarray(frame.rgb).copy()))
        return True

    async def run(self):
        try:
            while not self.closed:
                remaining = self.lease.expires_at - time.time()
                if remaining <= 0 or not await self.authorize(self.lease):
                    self.terminal = True
                    break
                try:
                    frame = await asyncio.wait_for(self.queue.get(), min(remaining, 0.5))
                except TimeoutError:
                    continue
                try:
                    inference = asyncio.create_task(
                        asyncio.to_thread(
                            self.service.process,
                            self.lease.key,
                            frame.rgb,
                            pts=frame.pts,
                            timebase_num=frame.timebase_num,
                            timebase_den=frame.timebase_den,
                            segment_id=frame.segment_id,
                            authorized=True,
                            source="camera",
                        )
                    )
                    try:
                        result = await asyncio.shield(inference)
                    except asyncio.CancelledError:
                        # to_thread cannot kill native inference. Drain it before
                        # deleting session state so no abandoned thread recreates it.
                        await inference
                        raise
                    # Revoked/expired work cannot publish late results.
                    if (
                        self.closed
                        or time.time() >= self.lease.expires_at
                        or not await self.authorize(self.lease)
                    ):
                        self.terminal = True
                        break
                    await self.publish(self.lease, result)
                    self.published_frames += 1
                except CameraAuthorityEnded:
                    self.terminal = True
                    break
                except Exception:
                    self.errors += 1
                finally:
                    self.queue.task_done()
        finally:
            self.closed = True
            self.service.close(self.lease.key)
            while not self.queue.empty():
                self.queue.get_nowait()
                self.queue.task_done()

    def stop(self):
        self.closed = True
