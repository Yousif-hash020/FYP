from uuid import uuid4

import pytest
from pydantic import ValidationError

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.evidence.models import RecordingCreate, RecordingRow
from neuroproctor.modules.evidence.repository import RecordingRepository
from neuroproctor.modules.evidence.video_container import require_video_webm


def element(identifier: str, payload: bytes) -> bytes:
    if len(payload) >= 127:
        raise ValueError("Test helper only supports short elements")
    return bytes.fromhex(identifier) + bytes([0x80 | len(payload)]) + payload


def container(*, audio: bool = False, wrong_block: bool = False) -> bytes:
    entry = (
        element("D7", b"\x01")
        + element("83", b"\x02" if audio else b"\x01")
        + element("86", b"A_OPUS" if audio else b"V_VP8")
    )
    tracks = element("1654AE6B", element("AE", entry))
    block = element("A3", b"\x82\x00\x00\x80" if wrong_block else b"\x81\x00\x00\x80")
    # Unknown Segment/Cluster sizes are used by streaming MediaRecorder output.
    segment = bytes.fromhex("18538067FF") + tracks + bytes.fromhex("1F43B675FF") + block
    return element("1A45DFA3", element("4282", b"webm")) + segment


def test_video_container_accepts_video_and_rejects_audio_tracks_and_invalid_bindings() -> None:
    require_video_webm(container())
    for payload in (
        container(audio=True),
        container(wrong_block=True),
        b"video/webm" + container(),
        b"\x1a\x45\xdf\xa3",
        container()[:-1],
    ):
        with pytest.raises(ValueError):
            require_video_webm(payload)


def test_removed_recording_source_is_rejected_without_erasing_historical_rows() -> None:
    for source in ("microphone", "screen_share_audio", "audio"):
        with pytest.raises(ValidationError):
            RecordingCreate(command_id=uuid4(), policy_version=1, source=source)
        row = RecordingRow(source=source)
        with pytest.raises(ApiError, match="historical source"):
            RecordingRepository.current_source(None, row)  # type: ignore[arg-type]
        assert row.source == source
