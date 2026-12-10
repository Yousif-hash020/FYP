"""Atomic repository for observation sessions and immutable frame receipts."""

from collections.abc import Awaitable, Callable
from uuid import UUID, uuid4

from sqlalchemy import func, select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.analysis.registry_contracts import AcceptedModelCatalog
from neuroproctor.modules.attempts.observation_access import AttemptObservationAccess
from neuroproctor.modules.authorization.repository import (
    AuthorizationRepository,
    AuthorizationTransaction,
)
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.observations.adapters import (
    SyntheticObservationAdapter,
    VisualInferenceAdapter,
)
from neuroproctor.modules.observations.contracts import (
    BatchIngestRequest,
    CreateSessionRequest,
    FrameObservation,
    ObservationQuery,
    ObservationSessionView,
    ObservationSummaryView,
)
from neuroproctor.modules.observations.models import (
    ObservationFrameRow,
    ObservationSessionRow,
    now,
)


class ObservationRepository:
    """Manages proctoring observation sessions and tamper-resistant frame storage."""

    def __init__(
        self,
        access: AuthorizationRepository,
        attempts: AttemptObservationAccess,
        catalog: AcceptedModelCatalog | None = None,
        inference: VisualInferenceAdapter | None = None,
    ):
        self.access = access
        self.attempts = attempts
        self.catalog = catalog
        self.inference = inference or SyntheticObservationAdapter()

    async def create_session(
        self,
        current: UserSession,
        attempt_id: UUID,
        request: CreateSessionRequest,
        *,
        worker_id: UUID | None = None,
    ) -> ObservationSessionView:
        async with self.access.transaction(current, write=True) as tx:
            admission = await self.attempts.authorize(tx, current, attempt_id)
            if admission.status not in {"READY", "ACTIVE"}:
                raise ApiError(
                    "ATTEMPT_NOT_ACTIVE",
                    "Observation session requires attempt in READY or ACTIVE state",
                    409,
                )
            # Ensure unique active session per attempt/recording
            existing = await tx.session.scalar(
                select(ObservationSessionRow).where(
                    ObservationSessionRow.institution_id == tx.principal.institution_id,
                    ObservationSessionRow.attempt_id == attempt_id,
                    ObservationSessionRow.recording_id == request.recording_id,
                    ObservationSessionRow.status == "ACTIVE",
                )
            )
            if existing is not None:
                if worker_id is not None and existing.worker_id != worker_id:
                    raise ApiError(
                        "WORKER_SESSION_EXISTS", "A fresh camera recording is required", 409
                    )
                return ObservationSessionView(
                    id=existing.id,
                    institution_id=existing.institution_id,
                    attempt_id=existing.attempt_id,
                    exam_id=existing.exam_id,
                    recording_id=existing.recording_id,
                    source=existing.source,
                    status=existing.status,
                    last_pts=existing.last_pts,
                    frame_count=existing.frame_count,
                    created_at=existing.created_at,
                    completed_at=existing.completed_at,
                )

            session_id = uuid4()
            created_at = now()
            row = ObservationSessionRow(
                id=session_id,
                institution_id=tx.principal.institution_id,
                attempt_id=admission.attempt_id,
                exam_id=admission.exam_id,
                recording_id=request.recording_id,
                source=request.source,
                status="ACTIVE",
                last_pts=0,
                frame_count=0,
                created_at=created_at,
                worker_id=worker_id,
            )
            tx.session.add(row)
            await tx.session.flush()

            return ObservationSessionView(
                id=row.id,
                institution_id=row.institution_id,
                attempt_id=row.attempt_id,
                exam_id=row.exam_id,
                recording_id=row.recording_id,
                source=row.source,
                status=row.status,
                last_pts=row.last_pts,
                frame_count=row.frame_count,
                created_at=row.created_at,
                completed_at=row.completed_at,
            )

    async def get_session(
        self,
        current: UserSession,
        session_id: UUID,
    ) -> ObservationSessionView | None:
        async with self.access.transaction(current) as tx:
            row = await tx.session.get(ObservationSessionRow, session_id)
            if row is None or row.institution_id != tx.principal.institution_id:
                return None
            return ObservationSessionView(
                id=row.id,
                institution_id=row.institution_id,
                attempt_id=row.attempt_id,
                exam_id=row.exam_id,
                recording_id=row.recording_id,
                source=row.source,
                status=row.status,
                last_pts=row.last_pts,
                frame_count=row.frame_count,
                created_at=row.created_at,
                completed_at=row.completed_at,
            )

    async def ingest_frames(
        self,
        current: UserSession,
        attempt_id: UUID,
        request: BatchIngestRequest,
        *,
        worker_id: UUID | None = None,
        worker_guard: Callable[[AuthorizationTransaction], Awaitable[None]] | None = None,
    ) -> tuple[int, int]:
        """Ingest batch of frame observations with monotonic PTS verification."""
        async with self.access.transaction(current, write=True) as tx:
            admission = await self.attempts.authorize(tx, current, attempt_id)
            session = await tx.session.get(
                ObservationSessionRow, request.session_id, with_for_update=True
            )
            if admission.status not in {"READY", "ACTIVE"}:
                raise ApiError("ATTEMPT_NOT_ACTIVE", "Observation attempt is no longer active", 409)
            if session is None or session.institution_id != tx.principal.institution_id:
                raise ApiError("SESSION_NOT_FOUND", "Observation session not found", 404)
            if session.attempt_id != attempt_id:
                raise ApiError("SESSION_MISMATCH", "Session does not match attempt", 403)
            if session.status != "ACTIVE":
                raise ApiError("SESSION_CLOSED", "Observation session is not active", 409)
            if session.worker_id != worker_id or (worker_id is not None and worker_guard is None):
                raise ApiError(
                    "WORKER_PUBLISH_DENIED", "Protected observation writer required", 403
                )
            if worker_guard is not None:
                if worker_id is None:
                    raise ApiError(
                        "WORKER_PUBLISH_DENIED", "Protected observation writer required", 403
                    )
                await worker_guard(tx)

            first_pts = request.frames[0].pts
            if session.frame_count > 0 and first_pts <= session.last_pts:
                raise ApiError(
                    "PTS_NOT_MONOTONIC",
                    f"Frame PTS {first_pts} does not exceed session last_pts {session.last_pts}",
                    422,
                )

            for frame in request.frames:
                # Check for primary person presence
                primary_present = any(p.is_primary for p in frame.persons)
                multiple_persons = frame.person_count > 1
                phone_detected = any(obj.label == "phone" for obj in frame.objects)
                phone_ownership = "NONE"
                for obj in frame.objects:
                    if obj.label == "phone":
                        phone_ownership = obj.association.status
                        break

                gaze = frame.pose.gaze if frame.pose is not None else "UNKNOWN"
                yaw = frame.pose.yaw if frame.pose is not None else None
                pitch = frame.pose.pitch if frame.pose is not None else None
                roll = frame.pose.roll if frame.pose is not None else None

                frame_row = ObservationFrameRow(
                    session_id=session.id,
                    institution_id=tx.principal.institution_id,
                    attempt_id=attempt_id,
                    segment_id=frame.segment_id,
                    pts=frame.pts,
                    timebase_num=frame.timebase_num,
                    timebase_den=frame.timebase_den,
                    frame_sha256=frame.frame_sha256,
                    person_count=frame.person_count,
                    primary_present=primary_present,
                    multiple_persons=multiple_persons,
                    phone_detected=phone_detected,
                    phone_ownership=phone_ownership,
                    gaze_direction=gaze,
                    pose_yaw=yaw,
                    pose_pitch=pitch,
                    pose_roll=roll,
                    uncertainty=frame.uncertainty,
                    status=frame.status,
                    model_revision=frame.model_revision,
                    details=frame.model_dump(mode="json"),
                    created_at=now(),
                )
                tx.session.add(frame_row)

            new_last_pts = request.frames[-1].pts
            new_frame_count = session.frame_count + len(request.frames)
            session.last_pts = new_last_pts
            session.frame_count = new_frame_count
            await tx.session.flush()

            return (len(request.frames), new_last_pts)

    async def list_frames(
        self,
        current: UserSession,
        attempt_id: UUID,
        query: ObservationQuery,
    ) -> tuple[FrameObservation, ...]:
        """List frame observations with tenant scoping and PTS filtering."""
        async with self.access.transaction(current) as tx:
            await self.attempts.authorize(tx, current, attempt_id)
            stmt = (
                select(ObservationFrameRow)
                .where(
                    ObservationFrameRow.institution_id == tx.principal.institution_id,
                    ObservationFrameRow.attempt_id == attempt_id,
                )
                .order_by(
                    ObservationFrameRow.created_at.desc()
                    if query.latest
                    else ObservationFrameRow.pts.asc(),
                    ObservationFrameRow.pts.desc()
                    if query.latest
                    else ObservationFrameRow.created_at.asc(),
                    ObservationFrameRow.id.desc() if query.latest else ObservationFrameRow.id.asc(),
                )
            )
            if query.start_pts is not None:
                stmt = stmt.where(ObservationFrameRow.pts >= query.start_pts)
            if query.source is not None or query.worker_only:
                stmt = stmt.join(
                    ObservationSessionRow,
                    ObservationSessionRow.id == ObservationFrameRow.session_id,
                ).where(
                    ObservationSessionRow.institution_id == tx.principal.institution_id,
                )
                if query.source is not None:
                    stmt = stmt.where(ObservationSessionRow.source == query.source)
                if query.worker_only:
                    stmt = stmt.where(ObservationSessionRow.worker_id.is_not(None))
            if query.end_pts is not None:
                stmt = stmt.where(ObservationFrameRow.pts <= query.end_pts)
            if query.min_uncertainty is not None:
                stmt = stmt.where(ObservationFrameRow.uncertainty >= query.min_uncertainty)

            stmt = stmt.limit(query.limit)
            rows = list(await tx.session.scalars(stmt))

            results: list[FrameObservation] = []
            for r in rows:
                frame = FrameObservation.model_validate(r.details)
                results.append(frame)

            return tuple(results)

    async def get_summary(
        self,
        current: UserSession,
        attempt_id: UUID,
    ) -> ObservationSummaryView:
        """Compute aggregate observation statistics for attempt."""
        async with self.access.transaction(current) as tx:
            await self.attempts.authorize(tx, current, attempt_id)
            # Find active or latest session
            session = await tx.session.scalar(
                select(ObservationSessionRow)
                .where(
                    ObservationSessionRow.institution_id == tx.principal.institution_id,
                    ObservationSessionRow.attempt_id == attempt_id,
                )
                .order_by(ObservationSessionRow.created_at.desc())
            )
            session_id = session.id if session is not None else uuid4()

            total_frames = (
                await tx.session.scalar(
                    select(func.count(ObservationFrameRow.id)).where(
                        ObservationFrameRow.institution_id == tx.principal.institution_id,
                        ObservationFrameRow.attempt_id == attempt_id,
                    )
                )
                or 0
            )

            multiple_person_frames = (
                await tx.session.scalar(
                    select(func.count(ObservationFrameRow.id)).where(
                        ObservationFrameRow.institution_id == tx.principal.institution_id,
                        ObservationFrameRow.attempt_id == attempt_id,
                        ObservationFrameRow.multiple_persons == True,  # noqa: E712
                    )
                )
                or 0
            )

            phone_frames = (
                await tx.session.scalar(
                    select(func.count(ObservationFrameRow.id)).where(
                        ObservationFrameRow.institution_id == tx.principal.institution_id,
                        ObservationFrameRow.attempt_id == attempt_id,
                        ObservationFrameRow.phone_detected == True,  # noqa: E712
                    )
                )
                or 0
            )

            looking_away_frames = (
                await tx.session.scalar(
                    select(func.count(ObservationFrameRow.id)).where(
                        ObservationFrameRow.institution_id == tx.principal.institution_id,
                        ObservationFrameRow.attempt_id == attempt_id,
                        ObservationFrameRow.gaze_direction.in_(
                            ("LOOKING_LEFT", "LOOKING_RIGHT", "LOOKING_UP", "LOOKING_DOWN", "AWAY")
                        ),
                    )
                )
                or 0
            )

            uncertain_frames = (
                await tx.session.scalar(
                    select(func.count(ObservationFrameRow.id)).where(
                        ObservationFrameRow.institution_id == tx.principal.institution_id,
                        ObservationFrameRow.attempt_id == attempt_id,
                        ObservationFrameRow.uncertainty >= 0.5,
                    )
                )
                or 0
            )

            min_pts = await tx.session.scalar(
                select(func.min(ObservationFrameRow.pts)).where(
                    ObservationFrameRow.institution_id == tx.principal.institution_id,
                    ObservationFrameRow.attempt_id == attempt_id,
                )
            )
            max_pts = await tx.session.scalar(
                select(func.max(ObservationFrameRow.pts)).where(
                    ObservationFrameRow.institution_id == tx.principal.institution_id,
                    ObservationFrameRow.attempt_id == attempt_id,
                )
            )
            tb_row = (
                await tx.session.execute(
                    select(ObservationFrameRow.timebase_num, ObservationFrameRow.timebase_den)
                    .where(
                        ObservationFrameRow.institution_id == tx.principal.institution_id,
                        ObservationFrameRow.attempt_id == attempt_id,
                    )
                    .limit(1)
                )
            ).first()

            duration = 0.0
            if min_pts is not None and max_pts is not None and max_pts > min_pts:
                tb_num = tb_row[0] if tb_row and tb_row[0] else 1
                tb_den = tb_row[1] if tb_row and tb_row[1] else 1000
                duration = round(float(max_pts - min_pts) * float(tb_num) / float(tb_den), 6)

            return ObservationSummaryView(
                session_id=session_id,
                attempt_id=attempt_id,
                total_frames=total_frames,
                multiple_person_frames=multiple_person_frames,
                phone_detected_frames=phone_frames,
                looking_away_frames=looking_away_frames,
                uncertain_frames=uncertain_frames,
                duration_seconds=duration,
            )
