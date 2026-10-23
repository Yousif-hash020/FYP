"""Inference adapters and bounded test synthetics for proctoring observations."""

from datetime import UTC, datetime
from typing import Literal, Protocol
from uuid import UUID

from neuroproctor.modules.observations.contracts import (
    BoundingBox,
    FrameObservation,
    GazeDirection,
    HeadPoseObservation,
    ObjectObservation,
    PersonObservation,
    PhoneAssociation,
)

SimulatedScenario = Literal[
    "contract_only",
    "normal_candidate",
    "multi_person",
    "phone_visible",
    "looking_away",
]


class VisualInferenceAdapter(Protocol):
    """Protocol for executing visual observation inference across frames."""

    async def infer_frame(
        self,
        pts: int,
        timebase_num: int,
        timebase_den: int,
        segment_id: UUID,
        frame_sha256: str,
        model_revision: UUID | None,
        *,
        scenario: SimulatedScenario = "contract_only",
    ) -> FrameObservation: ...


class SyntheticObservationAdapter:
    """Deterministic CPU/test adapter adhering to fail-closed contract-only policies.

    When no accepted model weights exist or scenario is 'contract_only', returns NOT_ANALYZED
    with uncertainty=1.0. In controlled test modes, yields schema-validated observations
    respecting strict spatial constraints and honest ownership attribution.
    """

    async def infer_frame(
        self,
        pts: int,
        timebase_num: int,
        timebase_den: int,
        segment_id: UUID,
        frame_sha256: str,
        model_revision: UUID | None,
        *,
        scenario: SimulatedScenario = "contract_only",
    ) -> FrameObservation:
        if model_revision is None or scenario == "contract_only":
            return FrameObservation(
                pts=pts,
                timebase_num=timebase_num,
                timebase_den=timebase_den,
                frame_sha256=frame_sha256,
                segment_id=segment_id,
                person_count=0,
                persons=(),
                objects=(),
                pose=None,
                uncertainty=1.0,
                status="NOT_ANALYZED",
                model_revision=model_revision,
            )

        if scenario == "multi_person":
            primary = PersonObservation(
                track_id=1,
                bbox=BoundingBox(ymin=0.15, xmin=0.2, ymax=0.85, xmax=0.7),
                confidence=0.96,
                is_primary=True,
            )
            secondary = PersonObservation(
                track_id=2,
                bbox=BoundingBox(ymin=0.1, xmin=0.72, ymax=0.65, xmax=0.98),
                confidence=0.91,
                is_primary=False,
            )
            pose = HeadPoseObservation(
                yaw=3.0, pitch=-1.5, roll=0.0, gaze="FORWARD", confidence=0.94
            )
            return FrameObservation(
                pts=pts,
                timebase_num=timebase_num,
                timebase_den=timebase_den,
                frame_sha256=frame_sha256,
                segment_id=segment_id,
                person_count=2,
                persons=(primary, secondary),
                objects=(),
                pose=pose,
                uncertainty=0.08,
                status="OBSERVED",
                model_revision=model_revision,
            )

        if scenario == "phone_visible":
            primary = PersonObservation(
                track_id=1,
                bbox=BoundingBox(ymin=0.15, xmin=0.2, ymax=0.85, xmax=0.7),
                confidence=0.95,
                is_primary=True,
            )
            # Spatial distance is ambiguous: status must be UNKNOWN_OWNERSHIP
            phone = ObjectObservation(
                label="phone",
                bbox=BoundingBox(ymin=0.68, xmin=0.62, ymax=0.88, xmax=0.78),
                confidence=0.92,
                association=PhoneAssociation(
                    status="UNKNOWN_OWNERSHIP",
                    associated_track_id=None,
                    distance_metric=0.45,
                ),
            )
            pose = HeadPoseObservation(
                yaw=-12.0, pitch=-18.0, roll=-2.0, gaze="LOOKING_DOWN", confidence=0.88
            )
            return FrameObservation(
                pts=pts,
                timebase_num=timebase_num,
                timebase_den=timebase_den,
                frame_sha256=frame_sha256,
                segment_id=segment_id,
                person_count=1,
                persons=(primary,),
                objects=(phone,),
                pose=pose,
                uncertainty=0.12,
                status="OBSERVED",
                model_revision=model_revision,
            )

        if scenario == "looking_away":
            primary = PersonObservation(
                track_id=1,
                bbox=BoundingBox(ymin=0.15, xmin=0.2, ymax=0.85, xmax=0.7),
                confidence=0.94,
                is_primary=True,
            )
            pose = HeadPoseObservation(
                yaw=-48.0, pitch=8.0, roll=-4.0, gaze="LOOKING_LEFT", confidence=0.90
            )
            return FrameObservation(
                pts=pts,
                timebase_num=timebase_num,
                timebase_den=timebase_den,
                frame_sha256=frame_sha256,
                segment_id=segment_id,
                person_count=1,
                persons=(primary,),
                objects=(),
                pose=pose,
                uncertainty=0.10,
                status="OBSERVED",
                model_revision=model_revision,
            )

        # Default normal candidate
        primary = PersonObservation(
            track_id=1,
            bbox=BoundingBox(ymin=0.15, xmin=0.2, ymax=0.85, xmax=0.7),
            confidence=0.97,
            is_primary=True,
        )
        pose = HeadPoseObservation(
            yaw=0.5, pitch=-1.0, roll=0.0, gaze="FORWARD", confidence=0.96
        )
        return FrameObservation(
            pts=pts,
            timebase_num=timebase_num,
            timebase_den=timebase_den,
            frame_sha256=frame_sha256,
            segment_id=segment_id,
            person_count=1,
            persons=(primary,),
            objects=(),
            pose=pose,
            uncertainty=0.04,
            status="OBSERVED",
            model_revision=model_revision,
        )
