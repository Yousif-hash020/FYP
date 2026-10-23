"""Unit tests for typed visual observation contracts."""

import uuid
import pytest
from pydantic import ValidationError

from neuroproctor.modules.observations.contracts import (
    BatchIngestRequest,
    BoundingBox,
    FrameObservation,
    HeadPoseObservation,
    ObjectObservation,
    ObservationQuery,
    ObservationSummaryView,
    PersonObservation,
    PhoneAssociation,
)

DIGEST = "a" * 64
SEGMENT_ID = uuid.uuid4()


def test_bounding_box_valid() -> None:
    box = BoundingBox(ymin=0.1, xmin=0.2, ymax=0.8, xmax=0.9)
    assert box.ymin == 0.1
    assert box.xmax == 0.9


def test_bounding_box_rejects_inverted_extents() -> None:
    with pytest.raises(ValidationError, match="ymin must be strictly less than ymax"):
        BoundingBox(ymin=0.8, xmin=0.2, ymax=0.1, xmax=0.9)
    with pytest.raises(ValidationError, match="xmin must be strictly less than xmax"):
        BoundingBox(ymin=0.1, xmin=0.9, ymax=0.8, xmax=0.2)


def test_bounding_box_rejects_out_of_bounds() -> None:
    with pytest.raises(ValidationError):
        BoundingBox(ymin=-0.1, xmin=0.2, ymax=0.8, xmax=0.9)
    with pytest.raises(ValidationError):
        BoundingBox(ymin=0.1, xmin=0.2, ymax=1.1, xmax=0.9)


def test_person_observation_valid() -> None:
    person = PersonObservation(
        track_id=1,
        bbox=BoundingBox(ymin=0.1, xmin=0.2, ymax=0.8, xmax=0.9),
        confidence=0.95,
        is_primary=True,
    )
    assert person.track_id == 1
    assert person.is_primary is True


def test_phone_association_rules() -> None:
    assoc = PhoneAssociation(
        status="UNKNOWN_OWNERSHIP",
        associated_track_id=None,
        distance_metric=0.5,
    )
    assert assoc.status == "UNKNOWN_OWNERSHIP"

    # Status NONE cannot have associated track ID
    with pytest.raises(ValidationError, match="No track ID may be associated when status is NONE"):
        PhoneAssociation(status="NONE", associated_track_id=1)


def test_object_observation_labels() -> None:
    obj = ObjectObservation(
        label="phone",
        bbox=BoundingBox(ymin=0.6, xmin=0.6, ymax=0.8, xmax=0.8),
        confidence=0.88,
        association=PhoneAssociation(status="UNKNOWN_OWNERSHIP"),
    )
    assert obj.label == "phone"
    assert obj.association.status == "UNKNOWN_OWNERSHIP"

    with pytest.raises(ValidationError):
        ObjectObservation(
            label="unauthorized_invalid_label",  # type: ignore[arg-type]
            bbox=BoundingBox(ymin=0.6, xmin=0.6, ymax=0.8, xmax=0.8),
            confidence=0.88,
        )


def test_head_pose_ranges() -> None:
    pose = HeadPoseObservation(
        yaw=-30.0,
        pitch=15.0,
        roll=-2.0,
        gaze="LOOKING_LEFT",
        confidence=0.92,
    )
    assert pose.gaze == "LOOKING_LEFT"

    with pytest.raises(ValidationError):
        HeadPoseObservation(
            yaw=200.0,  # exceeds 180
            pitch=0.0,
            roll=0.0,
            gaze="FORWARD",
            confidence=0.9,
        )


def test_frame_observation_coherence() -> None:
    primary = PersonObservation(
        track_id=1,
        bbox=BoundingBox(ymin=0.1, xmin=0.2, ymax=0.8, xmax=0.8),
        confidence=0.95,
        is_primary=True,
    )
    frame = FrameObservation(
        pts=1000,
        timebase_num=1,
        timebase_den=1000,
        frame_sha256=DIGEST,
        segment_id=SEGMENT_ID,
        person_count=1,
        persons=(primary,),
        objects=(),
        pose=None,
        uncertainty=0.05,
        status="OBSERVED",
    )
    assert frame.pts == 1000
    assert frame.person_count == 1

    # Incoherent person count
    with pytest.raises(ValidationError, match="Person count must match length of detected persons"):
        FrameObservation(
            pts=1000,
            timebase_num=1,
            timebase_den=1000,
            frame_sha256=DIGEST,
            segment_id=SEGMENT_ID,
            person_count=2,
            persons=(primary,),
            objects=(),
            uncertainty=0.05,
            status="OBSERVED",
        )


def test_batch_ingest_strictly_monotonic_pts() -> None:
    session_id = uuid.uuid4()
    f1 = FrameObservation(
        pts=1000,
        timebase_num=1,
        timebase_den=1000,
        frame_sha256=DIGEST,
        segment_id=SEGMENT_ID,
        person_count=0,
        uncertainty=1.0,
        status="NOT_ANALYZED",
    )
    f2 = FrameObservation(
        pts=1033,
        timebase_num=1,
        timebase_den=1000,
        frame_sha256=DIGEST,
        segment_id=SEGMENT_ID,
        person_count=0,
        uncertainty=1.0,
        status="NOT_ANALYZED",
    )
    valid_batch = BatchIngestRequest(session_id=session_id, frames=(f1, f2))
    assert len(valid_batch.frames) == 2

    # Reject non-monotonic
    f_stale = FrameObservation(
        pts=999,
        timebase_num=1,
        timebase_den=1000,
        frame_sha256=DIGEST,
        segment_id=SEGMENT_ID,
        person_count=0,
        uncertainty=1.0,
        status="NOT_ANALYZED",
    )
    with pytest.raises(ValidationError, match="Frames within a batch must have strictly increasing PTS"):
        BatchIngestRequest(session_id=session_id, frames=(f1, f_stale))


def test_batch_ingest_single_segment_boundary() -> None:
    session_id = uuid.uuid4()
    f1 = FrameObservation(
        pts=1000,
        timebase_num=1,
        timebase_den=1000,
        frame_sha256=DIGEST,
        segment_id=uuid.uuid4(),
        person_count=0,
        uncertainty=1.0,
        status="NOT_ANALYZED",
    )
    f2 = FrameObservation(
        pts=1033,
        timebase_num=1,
        timebase_den=1000,
        frame_sha256=DIGEST,
        segment_id=uuid.uuid4(),  # Different segment ID
        person_count=0,
        uncertainty=1.0,
        status="NOT_ANALYZED",
    )
    with pytest.raises(ValidationError, match="All frames in a single batch must belong to the same segment"):
        BatchIngestRequest(session_id=session_id, frames=(f1, f2))


def test_query_filter_validation() -> None:
    query = ObservationQuery(start_pts=100, end_pts=500, limit=50)
    assert query.start_pts == 100
    assert query.limit == 50

    with pytest.raises(ValidationError, match="start_pts must not exceed end_pts"):
        ObservationQuery(start_pts=500, end_pts=100)
