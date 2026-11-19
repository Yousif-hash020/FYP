"""Map unqualified diagnostics to the existing honest unavailable contract only."""

import hashlib


def unavailable_observation(result, rgb, *, segment_id, pts, timebase_num, timebase_den):
    # Lazy import: the independently loadable package does not require the API.
    from neuroproctor.modules.observations.contracts import FrameObservation

    if result.get("production_accepted") is not False:
        raise ValueError("This adapter admits unqualified diagnostics only")
    return FrameObservation(
        pts=pts,
        timebase_num=timebase_num,
        timebase_den=timebase_den,
        frame_sha256=hashlib.sha256(rgb.tobytes()).hexdigest(),
        segment_id=segment_id,
        person_count=0,
        pose=None,
        uncertainty=1.0,
        status="NOT_ANALYZED",
        capabilities={"head_pose": "NOT_ANALYZED"},
    )
