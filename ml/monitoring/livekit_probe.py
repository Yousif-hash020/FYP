"""Local synthetic-room RTC probe, not an examination authorization/E2E claim.

Uses only upstream prerecorded demo media. Never opens a webcam or microphone.
Reads local SFU keys privately; never records tokens or credentials in reports.
"""

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from uuid import uuid4

import cv2
import jwt
from livekit import rtc
from neuroproctor.modules.media.control import LiveKitControl
from neuroproctor.modules.media.tokens import LiveKitSigner
from pydantic import SecretStr

from monitoring.livekit_transport import receive_camera
from monitoring.pipeline import SessionKey, UnifiedInferenceService
from monitoring.worker import CameraLease, WebcamWorker


async def main(*, port=7880, output=None):
    sys.path.insert(0, str(Path("scripts").resolve()))
    from local_database import local_environment

    values = local_environment()
    key, secret = values["NEUROPROCTOR_LIVEKIT_API_KEY"], values["NEUROPROCTOR_LIVEKIT_API_SECRET"]
    room_id, publisher_id = uuid4(), str(uuid4())
    signer = LiveKitSigner(key, SecretStr(secret))
    if not 1024 <= port <= 65535:
        raise ValueError("Local probe requires a valid unprivileged loopback port")
    origin = f"ws://127.0.0.1:{port}"
    control = LiveKitControl(f"http://127.0.0.1:{port}", signer)
    publisher = rtc.Room()
    receiver_task = None
    worker = None
    observations = []
    expires = time.time() + 30

    def token(identity, publish):
        now = int(time.time())
        return jwt.encode(
            {
                "iss": key,
                "sub": identity,
                "iat": now,
                "nbf": now,
                "exp": int(expires),
                "video": {
                    "roomJoin": True,
                    "room": str(room_id),
                    "canPublish": publish,
                    "canSubscribe": not publish,
                    "canPublishData": False,
                    "canPublishSources": ["camera", "screen_share"] if publish else [],
                },
            },
            secret,
            algorithm="HS256",
        )

    try:
        await control.create(room_id)
        await asyncio.wait_for(
            publisher.connect(
                origin,
                token(publisher_id, True),
                options=rtc.RoomOptions(auto_subscribe=False),
            ),
            timeout=20,
        )
        camera = rtc.VideoSource(640, 410)
        screen = rtc.VideoSource(640, 410)
        camera_track = rtc.LocalVideoTrack.create_video_track(
            "synthetic-prerecorded-camera", camera
        )
        screen_track = rtc.LocalVideoTrack.create_video_track("synthetic-screen-not-for-ai", screen)
        camera_publication = await publisher.local_participant.publish_track(
            camera_track, rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_CAMERA)
        )
        screen_publication = await publisher.local_participant.publish_track(
            screen_track, rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_SCREENSHARE)
        )
        session = SessionKey(uuid4(), uuid4(), publisher_id, uuid4())
        lease = CameraLease(session, str(room_id), camera_publication.sid, expires)

        async def authorize(current):
            # Fixture authority only: no claim of application attempt-policy proof.
            return current == lease and time.time() < expires

        async def publish(current, observation):
            observations.append(observation)
            if len(observations) >= 4:
                worker.stop()

        worker = WebcamWorker(
            lease, UnifiedInferenceService(), authorize, publish, sample_interval_seconds=0.2
        )
        receiver_task = asyncio.create_task(
            receive_camera(origin, token(str(uuid4()), False), worker)
        )
        cap = cv2.VideoCapture(
            ".local_ai_staging/sania_surveillance/test_videos/Mobile-detection.mp4"
        )
        if not cap.isOpened():
            raise ValueError("Reference video unavailable")
        try:
            for index in range(80):
                if receiver_task.done():
                    break
                ok, image = cap.read()
                if not ok:
                    break
                rgb = cv2.cvtColor(cv2.resize(image, (640, 410)), cv2.COLOR_BGR2RGB)
                frame = rtc.VideoFrame(640, 410, rtc.VideoBufferType.RGB24, rgb.tobytes())
                camera.capture_frame(frame, timestamp_us=index * 100_000)
                screen.capture_frame(frame, timestamp_us=index * 100_000)
                await asyncio.sleep(0.1)
        finally:
            cap.release()
        if not receiver_task.done():
            worker.stop()
        receipt = await asyncio.wait_for(receiver_task, 5)
        if len(observations) < 1:
            raise RuntimeError("No RTC frames reached worker")
        assert all(o.status == "NOT_ANALYZED" for o in observations)
        assert receipt.requested_camera_tracks == (camera_publication.sid,)
        assert screen_publication.sid in receipt.excluded_tracks
        assert receipt.decoded_camera_frames >= len(observations)
        assert not worker.service.sessions
        report = {
            "status": "RTC_CAMERA_TRANSPORT_PASSED",
            "date": "2026-10-28",
            "sdk": "livekit==1.2.0",
            "video_only": True,
            "microphone_opened": False,
            "source": "upstream prerecorded phone demo",
            "published_camera_frames": index + 1,
            "received_worker_observations": len(observations),
            "camera_track_id": camera_publication.sid,
            "screen_track_id_excluded": screen_publication.sid,
            "subscription_requests_exact_camera_only": True,
            "decoded_camera_frames": receipt.decoded_camera_frames,
            "all_observations_not_analyzed": True,
            "session_resources_released": True,
            "worker_errors": worker.errors,
            "qualification_enabled": False,
            "model_accuracy_evaluated": False,
            "application_attempt_authority_tested": False,
            "database_event_persistence_tested": False,
            "complete_application_end_to_end_passed": False,
        }
        Path(output or "ml/reports/livekit-camera-transport-20261028.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(report))
    finally:
        if worker is not None:
            worker.stop()
        if receiver_task is not None:
            await asyncio.gather(receiver_task, return_exceptions=True)
        await publisher.disconnect()
        await control.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=7880)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    asyncio.run(main(port=args.port, output=args.output))
