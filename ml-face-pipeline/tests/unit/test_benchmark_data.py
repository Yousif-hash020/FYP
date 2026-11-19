import io
import zipfile

import pytest

from neuroproctor_face.benchmark_data import RemoteZip


class InMemoryTransfer:
    def __init__(self, value):
        self.value = value

    def fetch(self, url, *, maximum, byte_range):
        start, end = byte_range
        assert start >= 0 and end < len(self.value)
        value = self.value[start : end + 1]
        assert len(value) <= maximum
        return value


@pytest.mark.parametrize("compression", [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED])
def test_sparse_zip_reads_original_members_with_crc_and_bounds(compression):
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w", compression=compression) as archive:
        archive.writestr("nested/image.jpg", b"test-independent-media-bytes")
    value = content.getvalue()
    remote = RemoteZip(InMemoryTransfer(value), "memory://only-unit-fixture", len(value))
    assert remote.read("nested/image.jpg") == b"test-independent-media-bytes"
    with pytest.raises(ValueError):
        remote.read("nested/image.jpg", maximum=4)


def test_sparse_zip_rejects_corruption_instead_of_admitting_changed_media():
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w") as archive:
        archive.writestr("a", b"original")
    value = content.getvalue().replace(b"original", b"changed!")
    remote = RemoteZip(InMemoryTransfer(value), "memory://only-unit-fixture", len(value))
    with pytest.raises(ValueError, match="CRC"):
        remote.read("a")
