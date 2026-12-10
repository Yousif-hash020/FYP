"""Bounded WebM track admission before the private recorder persists bytes.

This validates container declarations and block track bindings, not codec content
or source authenticity. Only one VP8/VP9/AV1 video track is admitted.
"""

from collections.abc import Iterator

from neuroproctor.modules.evidence.sealing import MAX_SEGMENT_BYTES

EBML = 0x1A45DFA3
SEGMENT = 0x18538067
TRACKS = 0x1654AE6B
CLUSTER = 0x1F43B675


def vint(payload: bytes, at: int, *, identifier: bool = False) -> tuple[int, int, bool]:
    if at >= len(payload) or payload[at] == 0:
        raise ValueError("Invalid WebM integer")
    mask, width = 0x80, 1
    while not payload[at] & mask:
        mask >>= 1
        width += 1
    if width > (4 if identifier else 8) or at + width > len(payload):
        raise ValueError("Invalid WebM integer width")
    value = int.from_bytes(payload[at : at + width], "big")
    if not identifier:
        value &= (1 << (width * 7)) - 1
    return value, width, not identifier and value == (1 << (width * 7)) - 1


def elements(payload: bytes, start: int, end: int) -> Iterator[tuple[int, int, int]]:
    at, count = start, 0
    while at < end:
        count += 1
        if count > 8192:
            raise ValueError("WebM element bound exceeded")
        identifier, width, _ = vint(payload, at, identifier=True)
        size, size_width, unknown = vint(payload, at + width)
        content = at + width + size_width
        stop = end if unknown else content + size
        if content > end or stop > end or (unknown and identifier not in {SEGMENT, CLUSTER}):
            raise ValueError("Invalid WebM element size")
        yield identifier, content, stop
        at = stop


def track(payload: bytes, start: int, end: int) -> int:
    fields: dict[int, bytes] = {}
    entries = list(elements(payload, start, end))
    entries = [entry for entry in entries if entry[0] not in {0xEC, 0xBF}]
    if len(entries) != 1 or entries[0][0] != 0xAE:
        raise ValueError("Only one declared video track is permitted")
    for key, first, last in elements(payload, entries[0][1], entries[0][2]):
        if key in {0xD7, 0x83, 0x86}:
            if key in fields:
                raise ValueError("Duplicate WebM track declaration")
            fields[key] = payload[first:last]
    number = int.from_bytes(fields.get(0xD7, b""), "big")
    if (
        not 1 <= number <= 127
        or fields.get(0x83) != b"\x01"
        or fields.get(0x86) not in {b"V_VP8", b"V_VP9", b"V_AV1"}
    ):
        raise ValueError("A declared video track is required")
    return number


def cluster(payload: bytes, start: int, end: int, number: int, depth: int = 0) -> None:
    if depth > 16:
        raise ValueError("WebM nesting bound exceeded")
    for key, first, last in elements(payload, start, end):
        if key in {0xA3, 0xA1}:
            block_number, _, unknown = vint(payload, first)
            if unknown or block_number != number:
                raise ValueError("An undeclared recording track is prohibited")
        elif key in {0xA0, 0x75A1, 0xA6, CLUSTER}:
            cluster(payload, first, last, number, depth + 1)
        elif key not in {0xE7, 0xA7, 0xAB, 0xEC, 0xBF, 0x9B, 0xFB, 0x75A2, 0xA4, 0xEE, 0xA5}:
            raise ValueError("Unsupported WebM cluster declaration")


def require_video_webm(payload: bytes) -> None:
    if not 4 < len(payload) <= MAX_SEGMENT_BYTES:
        raise ValueError("Recording container is outside its byte limit")
    top = list(elements(payload, 0, len(payload)))
    if len(top) != 2 or top[0][0] != EBML or top[1][0] != SEGMENT:
        raise ValueError("A bounded WebM container is required")
    if not any(
        key == 0x4282 and payload[first:last] == b"webm"
        for key, first, last in elements(payload, top[0][1], top[0][2])
    ):
        raise ValueError("The recording container must declare WebM")
    number: int | None = None
    seen_cluster = False
    for key, first, last in elements(payload, top[1][1], top[1][2]):
        if key == TRACKS:
            if number is not None or seen_cluster:
                raise ValueError("Unexpected additional WebM tracks")
            number = track(payload, first, last)
        elif key == CLUSTER:
            if number is None:
                raise ValueError("WebM tracks must precede recorded blocks")
            cluster(payload, first, last, number)
            seen_cluster = True
        elif key not in {0x114D9B74, 0x1549A966, 0x1C53BB6B, 0x1254C367, 0xEC, 0xBF}:
            raise ValueError("Unsupported WebM segment declaration")
    if number is None or not seen_cluster:
        raise ValueError("A video track and recorded cluster are required")
