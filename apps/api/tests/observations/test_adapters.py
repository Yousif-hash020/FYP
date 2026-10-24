"""Unit tests for visual inference adapters and synthetic generation."""

import uuid

import pytest

from neuroproctor.modules.observations.adapters import SyntheticObservationAdapter

DIGEST = "e" * 64
SEGMENT_ID = uuid.uuid4()
REVISION_ID = uuid.uuid4()


@pytest.mark.anyio
async def test_synthetic_adapter_contract_only() -> None:
    adapter = SyntheticObservationAdapter()
    frame = await adapter.infer_frame(
        pts=1000,
        timebase_num=1,
        timebase_den=1000,
        segment_id=SEGMENT_ID,
        frame_sha256=DIGEST,
        model_revision=None,
        scenario="contract_only",
    )
    assert frame.status == "NOT_ANALYZED"
    assert frame.uncertainty == 1.0
    assert frame.person_count == 0
    assert len(frame.persons) == 0
    assert len(frame.objects) == 0
    assert frame.pose is None


@pytest.mark.anyio
async def test_synthetic_adapter_normal_candidate() -> None:
    adapter = SyntheticObservationAdapter()
    frame = await adapter.infer_frame(
        pts=1033,
        timebase_num=1,
        timebase_den=1000,
        segment_id=SEGMENT_ID,
        frame_sha256=DIGEST,
        model_revision=REVISION_ID,
        scenario="normal_candidate",
    )
    assert frame.status == "OBSERVED"
    assert frame.person_count == 1
    assert len(frame.persons) == 1
    assert frame.persons[0].is_primary is True
    assert frame.pose is not None
    assert frame.pose.gaze == "FORWARD"
    assert frame.uncertainty < 0.10


@pytest.mark.anyio
async def test_synthetic_adapter_multi_person() -> None:
    adapter = SyntheticObservationAdapter()
    frame = await adapter.infer_frame(
        pts=1066,
        timebase_num=1,
        timebase_den=1000,
        segment_id=SEGMENT_ID,
        frame_sha256=DIGEST,
        model_revision=REVISION_ID,
        scenario="multi_person",
    )
    assert frame.status == "OBSERVED"
    assert frame.person_count == 2
    assert len(frame.persons) == 2
    assert frame.persons[0].is_primary is True
    assert frame.persons[1].is_primary is False
    assert frame.persons[1].track_id == 2


@pytest.mark.anyio
async def test_synthetic_adapter_phone_visible_unknown_ownership() -> None:
    adapter = SyntheticObservationAdapter()
    frame = await adapter.infer_frame(
        pts=1100,
        timebase_num=1,
        timebase_den=1000,
        segment_id=SEGMENT_ID,
        frame_sha256=DIGEST,
        model_revision=REVISION_ID,
        scenario="phone_visible",
    )
    assert frame.status == "OBSERVED"
    assert len(frame.objects) == 1
    phone = frame.objects[0]
    assert phone.label == "phone"
    # Essential requirement: never assert phone ownership without clear evidence
    assert phone.association.status == "UNKNOWN_OWNERSHIP"
    assert phone.association.associated_track_id is None


@pytest.mark.anyio
async def test_synthetic_adapter_looking_away() -> None:
    adapter = SyntheticObservationAdapter()
    frame = await adapter.infer_frame(
        pts=1133,
        timebase_num=1,
        timebase_den=1000,
        segment_id=SEGMENT_ID,
        frame_sha256=DIGEST,
        model_revision=REVISION_ID,
        scenario="looking_away",
    )
    assert frame.status == "OBSERVED"
    assert frame.pose is not None
    assert frame.pose.gaze == "LOOKING_LEFT"
    assert frame.pose.yaw == -48.0
