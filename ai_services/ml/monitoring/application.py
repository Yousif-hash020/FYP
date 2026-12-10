"""Connect a private application-owned job to the bounded native RTC worker."""

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.observations.camera_authority import CameraAuthority, CameraJob

from monitoring.livekit_transport import receive_camera
from monitoring.pipeline import SessionKey, UnifiedInferenceService
from monitoring.worker import CameraAuthorityEnded, CameraLease, WebcamWorker


async def run_camera_job(url: str, authority: CameraAuthority, job: CameraJob) -> None:
    key = SessionKey(
        job.scope.institution_id,
        job.scope.attempt_id,
        str(job.scope.publisher_grant_id),
        job.observation_session_id,
    )
    lease = CameraLease(key, str(job.scope.room_id), job.track_id, job.expires_at.timestamp())

    async def authorize(current):
        return current == lease and await authority.authorize(job)

    async def publish(current, frame):
        if current != lease:
            raise PermissionError("Camera job scope mismatch")
        try:
            await authority.publish(job, frame)
        except ApiError as error:
            # Revocation can commit between the pre-publication check and the
            # owning SQL transaction. Only a denied write with confirmed ended
            # authority is normal termination; model/runtime errors stay errors.
            if error.status_code in {401, 403, 404} and not await authority.authorize(job):
                raise CameraAuthorityEnded("Camera publication authority ended") from None
            raise

    # Default unavailable runtime; detector admission is deliberately separate.
    worker = WebcamWorker(lease, UnifiedInferenceService(), authorize, publish)
    try:
        receipt = await receive_camera(url, job.token.get_secret_value(), worker)
        if worker.errors:
            raise RuntimeError("Camera worker encountered processing or publishing failures")
        return receipt
    finally:
        await authority.release(job)
