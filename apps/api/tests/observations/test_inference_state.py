"""Availability is distinct from negative detections and camera source filtering."""

from uuid import uuid4

import pytest
from pydantic import ValidationError

from neuroproctor.modules.observations.contracts import FrameObservation, ObservationQuery


def test_partial_capabilities_survive_contract_roundtrip() -> None:
    frame = FrameObservation(
        pts=0,
        timebase_num=1,
        timebase_den=1000,
        segment_id=uuid4(),
        frame_sha256="a" * 64,
        person_count=0,
        uncertainty=1,
        status="NOT_ANALYZED",
        capabilities={"person": "NOT_ANALYZED", "phone": "UNCERTAIN"},
    )
    assert FrameObservation.model_validate_json(frame.model_dump_json()) == frame


def test_camera_latest_query_preserves_boundaries() -> None:
    query = ObservationQuery(latest=True, source="camera", limit=1)
    assert query.source == "camera" and query.latest and query.limit == 1
    with pytest.raises(ValidationError):
        ObservationQuery(source="microphone")


def test_unrecognized_capability_or_bad_model_digest_is_rejected() -> None:
    args = dict(
        pts=0,
        timebase_num=1,
        timebase_den=1000,
        segment_id=uuid4(),
        frame_sha256="a" * 64,
        person_count=0,
        uncertainty=1,
        status="NOT_ANALYZED",
    )
    with pytest.raises(ValidationError):
        FrameObservation(**args, capabilities={"audio": "OBSERVED"})
    with pytest.raises(ValidationError):
        FrameObservation(**args, capability_models={"person": "invalid"})
