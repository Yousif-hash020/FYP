"""Bounded public benchmark retrieval, with no loader-script execution."""

import concurrent.futures
import hashlib
import io
import struct
import threading
import time
import zipfile
import zlib
from pathlib import Path

import httpx


class Transfer:
    def __init__(self, maximum_bytes=256 * 1024**2, seconds=900, cache_directory=None):
        self.maximum_bytes = maximum_bytes
        self.charged = 0
        self.deadline = time.monotonic() + seconds
        self.lock = threading.Lock()
        self.client = httpx.Client(timeout=30, follow_redirects=True)
        self.cache = None if cache_directory is None else Path(cache_directory)
        if self.cache is not None:
            self.cache.mkdir(exist_ok=True)

    def fetch(self, url, *, maximum, byte_range=None):
        if time.monotonic() > self.deadline:
            raise RuntimeError("Public benchmark time budget exceeded")
        key = hashlib.sha256((url + str(byte_range)).encode()).hexdigest()
        cached = None if self.cache is None or byte_range is None else self.cache / (key + ".bin")
        if cached is not None and cached.is_file():
            data = cached.read_bytes()
            if len(data) == byte_range[1] - byte_range[0] + 1 and len(data) <= maximum:
                return data
        value = None
        for attempt in range(3):
            try:
                value = self._fetch(url, maximum=maximum, byte_range=byte_range)
                break
            except httpx.TransportError:
                if attempt == 2 or time.monotonic() > self.deadline:
                    raise
                time.sleep(0.25)
        if cached is not None:
            cached.write_bytes(value)
        return value

    def _fetch(self, url, *, maximum, byte_range=None):
        if byte_range is not None and byte_range[1] - byte_range[0] + 1 > 64 * 1024:
            start, end = byte_range
            if end - start + 1 > maximum:
                raise ValueError("Requested range exceeds declared maximum")
            spans = [(p, min(end, p + 64 * 1024 - 1)) for p in range(start, end + 1, 64 * 1024)]
            with concurrent.futures.ThreadPoolExecutor(4) as pool:
                parts = list(
                    pool.map(
                        lambda span: self.fetch(url, maximum=64 * 1024, byte_range=span), spans
                    )
                )
            return b"".join(parts)
        headers = {"Accept-Encoding": "identity"}
        if byte_range is not None:
            start, end = byte_range
            headers["Range"] = f"bytes={start}-{end}"
            # Avoid intermediaries reusing a previous response for another Range.
            url += ("&" if "?" in url else "?") + f"np_range={start}-{end}"
        data = bytearray()
        with self.client.stream("GET", url, headers=headers) as response:
            response.raise_for_status()
            if byte_range is not None and (
                response.status_code != 206
                or response.headers.get("content-range", "").split("/")[0] != f"bytes {start}-{end}"
            ):
                raise ValueError("Remote archive does not honor the exact range")
            for block in response.iter_bytes(65536):
                with self.lock:
                    self.charged += len(block)
                    if self.charged > self.maximum_bytes or time.monotonic() > self.deadline:
                        raise RuntimeError("Public benchmark transfer budget exceeded")
                if len(data) + len(block) > maximum:
                    raise ValueError("Response exceeds declared bounded size")
                data.extend(block)
        if byte_range is not None and len(data) != end - start + 1:
            raise ValueError("Incomplete archive range")
        return bytes(data)


class RemoteZip:
    """Read selected ordinary ZIP members; check central-directory sizes and CRC."""

    def __init__(self, transfer, url, size):
        self.transfer, self.url, self.size = transfer, url, size
        if size < 22:
            raise ValueError("Archive too short")
        tail = transfer.fetch(url, maximum=65558, byte_range=(max(0, size - 65558), size - 1))
        index = tail.rfind(b"PK\x05\x06")
        if index < 0:
            raise ValueError("Missing ordinary ZIP end record")
        end = tail[index:]
        fields = struct.unpack("<4s4H2IH", end[:22])
        _, disk, directory_disk, entries_disk, entries, directory_size, offset, comment = fields
        if (
            disk
            or directory_disk
            or entries_disk != entries
            or entries == 65535
            or directory_size > 8 * 1024**2
            or len(end) != 22 + comment
            or offset + directory_size > size - len(end)
        ):
            raise ValueError("Unsupported or oversized ZIP directory")
        directory = transfer.fetch(
            url, maximum=8 * 1024**2, byte_range=(offset, offset + directory_size - 1)
        )
        with zipfile.ZipFile(io.BytesIO(directory + end)) as archive:
            infos = archive.infolist()
        if len(infos) != entries:
            raise ValueError("Inconsistent ZIP entries")
        self.entries = {}
        for info in infos:
            info.header_offset += offset
            if info.filename in self.entries:
                raise ValueError("Duplicate archive member")
            self.entries[info.filename] = info

    def read(self, name, maximum=8 * 1024**2):
        info = self.entries[name]
        if (
            info.is_dir()
            or info.flag_bits & 1
            or info.compress_type not in {0, 8}
            or info.file_size > maximum
            or info.compress_size > maximum
            or info.header_offset < 0
        ):
            raise ValueError("Unsupported benchmark member")
        end = min(self.size - 1, info.header_offset + info.compress_size + len(name) * 4 + 4096)
        value = self.transfer.fetch(
            self.url, maximum=maximum + 65536, byte_range=(info.header_offset, end)
        )
        fields = struct.unpack("<4s5H3I2H", value[:30])
        if fields[0] != b"PK\x03\x04":
            raise ValueError("Invalid ZIP local header")
        begin = 30 + fields[-2] + fields[-1]
        compressed = value[begin : begin + info.compress_size]
        if len(compressed) != info.compress_size:
            raise ValueError("Incomplete compressed benchmark member")
        if info.compress_type == 8:
            decoder = zlib.decompressobj(-15)
            result = decoder.decompress(compressed, info.file_size + 1)
            if not decoder.eof or decoder.unconsumed_tail:
                raise ValueError("Invalid compressed benchmark member")
        else:
            result = compressed
        if len(result) != info.file_size or zlib.crc32(result) & 0xFFFFFFFF != info.CRC:
            raise ValueError("Benchmark member CRC/size mismatch")
        return result
