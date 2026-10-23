import json
import secrets
from uuid import uuid4

import pytest
from google.protobuf.json_format import MessageToDict
from livekit.protocol import models, rtc

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.media.signaling import (
    COOKIE_AUTH_MARKER,
    SIGNAL_LIMIT,
    sanitize_binary_response,
    sanitize_request,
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


def test_video_only_publication_and_reconnect_reject_audio_by_kind_and_source() -> None:
    for source in (models.CAMERA, models.SCREEN_SHARE):
        valid = rtc.SignalRequest(add_track=rtc.AddTrackRequest(type=models.VIDEO, source=source))
        assert rtc.SignalRequest.FromString(sanitize_request(valid.SerializeToString())) == valid
        wire = json.dumps(MessageToDict(valid))
        assert json.loads(sanitize_request(wire)) == json.loads(wire)
    for kind, source in (
        (models.AUDIO, models.MICROPHONE),
        (models.AUDIO, models.CAMERA),
        (models.AUDIO, models.SCREEN_SHARE),
        (models.VIDEO, models.MICROPHONE),
        (models.VIDEO, models.SCREEN_SHARE_AUDIO),
        (models.VIDEO, models.UNKNOWN),
    ):
        rejected = rtc.SignalRequest(add_track=rtc.AddTrackRequest(type=kind, source=source))
        reconnect = rtc.SignalRequest(
            sync_state=rtc.SyncState(
                publish_tracks=[
                    rtc.TrackPublishedResponse(track=models.TrackInfo(type=kind, source=source))
                ]
            )
        )
        for request in (rejected, reconnect):
            for message in (request.SerializeToString(), json.dumps(MessageToDict(request))):
                with pytest.raises(ApiError, match="Only camera and screen video"):
                    sanitize_request(message)


def test_prohibited_sfu_publication_cannot_reach_viewer_or_recorder() -> None:
    room, participant = uuid4(), uuid4()
    prohibited = models.TrackInfo(type=models.AUDIO, source=models.CAMERA)
    for response in (
        rtc.SignalResponse(track_published=rtc.TrackPublishedResponse(track=prohibited)),
        rtc.SignalResponse(
            update=rtc.ParticipantUpdate(participants=[models.ParticipantInfo(tracks=[prohibited])])
        ),
        rtc.SignalResponse(
            join=rtc.JoinResponse(
                room=models.Room(name=str(room)),
                participant=models.ParticipantInfo(identity=str(participant)),
                other_participants=[models.ParticipantInfo(tracks=[prohibited])],
            )
        ),
    ):
        with pytest.raises(ApiError):
            sanitize_binary_response(response.SerializeToString(), room, participant)
