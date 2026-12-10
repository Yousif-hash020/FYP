"""Optional official LiveKit RTC camera subscriber; no audio/screen subscription.

An owning private authority supplies a short-lived, subscribe-only token after
checking the attempt. This adapter never obtains a public invigilator grant or
invents an authenticated principal. No automatic reconnect with stale authority.
"""

import asyncio
import time
from dataclasses import dataclass
from uuid import uuid4

import numpy as np

from monitoring.worker import CameraFrame, WebcamWorker


@dataclass(frozen=True)
class CameraTransportReceipt:
    requested_camera_tracks: tuple[str, ...]
    excluded_tracks: tuple[str, ...]
    decoded_camera_frames: int


async def receive_camera(url: str, token: str, worker: WebcamWorker):
    from livekit import rtc

    if not url.startswith(("ws://127.0.0.1:", "ws://localhost:", "wss://")):
        raise ValueError("LiveKit URL requires TLS or explicit local development loopback")
    if time.time() >= worker.lease.expires_at or not await worker.authorize(worker.lease):
        raise PermissionError("Camera worker authority is unavailable or expired")
    room = rtc.Room()
    readers = set()
    streams = set()
    ready = False
    requested, excluded = set(), set()
    decoded_frames = 0
    worker_task = asyncio.create_task(worker.run())

    def allowed(publication, participant):
        return (
            ready
            and not worker.closed
            and participant.identity == worker.lease.key.participant_id
            and publication.sid == worker.lease.track_id
            and publication.kind == rtc.TrackKind.KIND_VIDEO
            and publication.source == rtc.TrackSource.SOURCE_CAMERA
        )

    @room.on("track_published")
    def published(publication, participant):
        subscribe = allowed(publication, participant)
        publication.set_subscribed(subscribe)
        (requested if subscribe else excluded).add(publication.sid)

    async def read(track, publication, participant):
        nonlocal decoded_frames
        stream = rtc.VideoStream(track, capacity=1, format=rtc.VideoBufferType.RGB24)
        streams.add(stream)
        segment = uuid4()
        try:
            async for event in stream:
                if worker.closed or not allowed(publication, participant):
                    break
                if not 16 <= event.frame.width <= 3840 or not 16 <= event.frame.height <= 2160:
                    continue
                rgb = np.frombuffer(event.frame.data, dtype=np.uint8).reshape(
                    (event.frame.height, event.frame.width, 3)
                )
                decoded_frames += 1
                worker.submit(
                    CameraFrame(
                        participant.identity,
                        publication.sid,
                        "camera",
                        "video",
                        rgb,
                        int(event.timestamp_us),
                        1,
                        1_000_000,
                        segment,
                    )
                )
        finally:
            await stream.aclose()
            streams.discard(stream)

    @room.on("track_subscribed")
    def subscribed(track, publication, participant):
        if not allowed(publication, participant):
            publication.set_subscribed(False)
            return
        task = asyncio.create_task(read(track, publication, participant))
        readers.add(task)

        def completed(finished):
            readers.discard(finished)
            if not finished.cancelled() and finished.exception() is not None:
                worker.errors += 1
                worker.stop()

        task.add_done_callback(completed)

    @room.on("disconnected")
    def disconnected(*_):
        worker.stop()

    @room.on("reconnecting")
    def reconnecting(*_):
        # A fresh owning-authority lease is required to resume a stream.
        worker.stop()

    try:
        await asyncio.wait_for(
            room.connect(url, token, options=rtc.RoomOptions(auto_subscribe=False)),
            timeout=min(10, max(0.1, worker.lease.expires_at - time.time())),
        )
        if room.name != worker.lease.room_id:
            raise PermissionError("LiveKit room is outside the authorized attempt")
        ready = True
        for participant in room.remote_participants.values():
            for publication in participant.track_publications.values():
                published(publication, participant)
        await worker_task
        return CameraTransportReceipt(
            tuple(sorted(requested)), tuple(sorted(excluded)), decoded_frames
        )
    finally:
        worker.stop()
        for task in tuple(readers):
            task.cancel()
        await asyncio.gather(*readers, return_exceptions=True)
        await asyncio.gather(*(s.aclose() for s in tuple(streams)), return_exceptions=True)
        await room.disconnect()
        await worker_task
