import secrets
from uuid import uuid4

import pytest
from livekit.protocol import models, rtc

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.media.signaling import (
    COOKIE_AUTH_MARKER,
    SIGNAL_LIMIT,
    sanitize_binary_response,
)


def test_official_binary_protocol_redacts_refresh_and_preserves_join() -> None:
    room, participant = uuid4(), uuid4()
    joined = rtc.SignalResponse(
        join=rtc.JoinResponse(
            room=models.Room(name=str(room)),
            participant=models.ParticipantInfo(identity=str(participant)),
        )
    )
    assert (
        rtc.SignalResponse.FromString(
            sanitize_binary_response(joined.SerializeToString(), room, participant)
        )
        == joined
    )
    private = secrets.token_urlsafe(32)
    refresh = rtc.SignalResponse(refresh_token=private)
    result = sanitize_binary_response(refresh.SerializeToString(), room, participant)
    assert private.encode() not in result
    assert rtc.SignalResponse.FromString(result).refresh_token == COOKIE_AUTH_MARKER


def test_invalid_unknown_cross_room_redirect_and_oversized_binary_fail_closed() -> None:
    room, participant = uuid4(), uuid4()
    invalid = [
        b"\xff",
        b"",
        b"x" * (SIGNAL_LIMIT + 1),
        rtc.SignalResponse(
            room_moved=rtc.RoomMovedResponse(token=secrets.token_urlsafe(16))
        ).SerializeToString(),
        rtc.SignalResponse(join=rtc.JoinResponse()).SerializeToString(),
        rtc.SignalResponse(
            join=rtc.JoinResponse(
                room=models.Room(name=str(room)),
                participant=models.ParticipantInfo(identity=str(participant)),
                alternative_url="https://other.invalid",
            )
        ).SerializeToString(),
        # Unknown field 1000 is not forwarded with unreviewed token semantics.
        b"\xc2\x3e\x01x",
    ]
    for message in invalid:
        with pytest.raises(ApiError):
            sanitize_binary_response(message, room, participant)
