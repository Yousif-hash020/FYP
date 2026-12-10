"""Operator-only structural checks; no model loading, execution or acceptance.

Safetensors layout follows https://github.com/safetensors/safetensors#format.
This bounded profile supports byte-aligned standard dtypes only. A successful
receipt says nothing about task compatibility, provenance rights, numeric tensor
values, model quality or runtime safety. ONNX parsing is explicitly unavailable.
"""

import hashlib
import json
import os
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO, Literal
from uuid import UUID

from neuroproctor.modules.analysis.contracts import Contract, ModelManifest
from neuroproctor.modules.analysis.quarantine import QuarantinedBundle

MAX_HEADER_BYTES = 1_048_576
MAX_RECEIPT_BYTES = 65_536
MAX_TENSORS = 4096
MAX_RANK = 16
MAX_DIMENSION = 268_435_456
DTYPE_BYTES = {
    "BOOL": 1,
    "U8": 1,
    "I8": 1,
    "U16": 2,
    "I16": 2,
    "F16": 2,
    "BF16": 2,
    "U32": 4,
    "I32": 4,
    "F32": 4,
    "U64": 8,
    "I64": 8,
    "F64": 8,
}


class TensorStructure(Contract):
    name: str
    dtype: str
    shape: tuple[int, ...]
    start: int
    end: int


class StructuralValidationReceipt(Contract):
    validator_version: Literal["safetensors-structure-v1"] = "safetensors-structure-v1"
    bundle_id: UUID
    state: Literal["QUARANTINED"] = "QUARANTINED"
    model_acceptance: Literal["NOT_EVALUATED"] = "NOT_EVALUATED"
    format_validation: Literal["STRUCTURE_VALID", "UNAVAILABLE"]
    reason: Literal["BOUNDED_SAFETENSORS_STRUCTURE", "ONNX_PARSER_NOT_INSTALLED"]
    validated_at: datetime
    manifest: ModelManifest
    manifest_sha256: str
    stored_receipt_sha256: str
    artifact_sha256: str
    artifact_bytes: int
    header_sha256: str | None
    tensor_data_bytes: int | None
    tensors: tuple[TensorStructure, ...]


def _plain_path(path: Path, *, directory: bool) -> None:
    """Reject symlinks and Windows reparse points in every path component."""
    if not path.is_absolute():
        raise ValueError("An absolute operator path is required")
    for current in (path, *path.parents):
        details = current.lstat()
        if stat.S_ISLNK(details.st_mode) or getattr(details, "st_file_attributes", 0) & getattr(
            stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0
        ):
            raise ValueError("Symlink or reparse-point traversal is forbidden")
    details = path.lstat()
    if directory and not stat.S_ISDIR(details.st_mode):
        raise ValueError("An existing operator directory is required")
    if not directory and (not stat.S_ISREG(details.st_mode) or details.st_nlink != 1):
        raise ValueError("Only ordinary private files without hard links are supported")


@contextmanager
def _private_file(path: Path, maximum: int) -> Iterator[BinaryIO]:
    _plain_path(path, directory=False)
    before = path.lstat()
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    with os.fdopen(descriptor, "rb") as stream:
        opened = os.fstat(stream.fileno())
        if (
            not stat.S_ISREG(opened.st_mode)
            or opened.st_nlink != 1
            or (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino)
            or opened.st_size > maximum
        ):
            raise ValueError("Private file changed or exceeds its bounded size")
        yield stream
        after = os.fstat(stream.fileno())
        _plain_path(path, directory=False)
        current = path.lstat()
        if (after.st_size, after.st_mtime_ns, after.st_ctime_ns) != (
            opened.st_size,
            opened.st_mtime_ns,
            opened.st_ctime_ns,
        ) or (current.st_dev, current.st_ino) != (opened.st_dev, opened.st_ino):
            raise ValueError("Private file changed during validation")


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON keys are forbidden")
        result[key] = value
    return result


def _reject_constant(value: str) -> object:
    raise ValueError("Non-finite JSON constants are forbidden")


def _bounded_unicode(value: object, depth: int = 0) -> None:
    if depth > 32:
        raise ValueError("JSON structure exceeds its supported depth")
    if isinstance(value, str):
        value.encode("utf-8")  # Reject lone surrogates accepted by Python's JSON decoder.
    elif isinstance(value, dict):
        for key, item in value.items():
            _bounded_unicode(key, depth + 1)
            _bounded_unicode(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            _bounded_unicode(item, depth + 1)


def _json_object(payload: bytes) -> dict[str, object]:
    try:
        value: object = json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
        _bounded_unicode(value)
    except (UnicodeError, RecursionError) as exc:
        raise ValueError("Invalid bounded UTF-8 JSON") from exc
    if not isinstance(value, dict):
        raise ValueError("A JSON object is required")
    return value


def _structure(stream: BinaryIO, total_bytes: int) -> tuple[str, int, tuple[TensorStructure, ...]]:
    prefix = stream.read(8)
    if len(prefix) != 8:
        raise ValueError("Truncated safetensors length prefix")
    header_bytes = int.from_bytes(prefix, "little")
    if not 2 <= header_bytes <= min(MAX_HEADER_BYTES, total_bytes - 8):
        raise ValueError("Safetensors header exceeds its declared bounds")
    header = stream.read(header_bytes)
    if len(header) != header_bytes or not header.startswith(b"{"):
        raise ValueError("Invalid safetensors JSON header")
    # The profile permits only the format's trailing ASCII-space padding.
    decoded = _json_object(header)
    if header.rstrip(b" ").endswith((b"\n", b"\r", b"\t")):
        raise ValueError("Only trailing ASCII-space header padding is supported")
    metadata = decoded.pop("__metadata__", {})
    if (
        not isinstance(metadata, dict)
        or len(metadata) > 128
        or any(
            not isinstance(key, str)
            or not isinstance(value, str)
            or len(key) > 256
            or len(value) > 4096
            for key, value in metadata.items()
        )
    ):
        raise ValueError("Safetensors metadata must be a bounded string map")
    if not 1 <= len(decoded) <= MAX_TENSORS:
        raise ValueError("Tensor count is outside the supported bounds")
    data_bytes = total_bytes - 8 - header_bytes
    tensors: list[TensorStructure] = []
    for name, entry in decoded.items():
        if (
            not name
            or len(name) > 256
            or any(ord(character) < 32 for character in name)
            or not isinstance(entry, dict)
            or set(entry) != {"dtype", "shape", "data_offsets"}
        ):
            raise ValueError("Invalid tensor descriptor")
        dtype, shape, offsets = entry["dtype"], entry["shape"], entry["data_offsets"]
        if not isinstance(dtype, str) or dtype not in DTYPE_BYTES:
            raise ValueError("Unsupported tensor dtype in bounded validation profile")
        if (
            not isinstance(shape, list)
            or len(shape) > MAX_RANK
            or any(type(value) is not int or not 0 <= value <= MAX_DIMENSION for value in shape)
            or not isinstance(offsets, list)
            or len(offsets) != 2
            or any(type(value) is not int for value in offsets)
        ):
            raise ValueError("Invalid bounded tensor shape or offsets")
        start, end = offsets
        if not 0 <= start <= end <= data_bytes:
            raise ValueError("Tensor offsets are outside the artifact")
        count = 1
        for dimension in shape:
            count *= dimension
        if count * DTYPE_BYTES[dtype] != end - start:
            raise ValueError("Tensor dtype, shape and byte size do not match")
        tensors.append(
            TensorStructure(name=name, dtype=dtype, shape=tuple(shape), start=start, end=end)
        )
    # Every byte must be indexed exactly once: no overlap, gaps or trailing payload.
    cursor = 0
    for tensor in sorted(tensors, key=lambda item: (item.start, item.end)):
        if tensor.start != cursor:
            raise ValueError("Tensor data contains an overlap or unindexed bytes")
        cursor = tensor.end
    if cursor != data_bytes:
        raise ValueError("Tensor data contains an unindexed trailing payload")
    return hashlib.sha256(header).hexdigest(), data_bytes, tuple(tensors)


def validate_quarantined_bundle(
    root: Path, expected: QuarantinedBundle
) -> StructuralValidationReceipt:
    """Validate saved bytes against a trusted owning-registry quarantine receipt.

    The operator must provision ACLs and prevent concurrent writes to this root.
    Paths, imports and URLs never come from manifest metadata. This function does
    not persist a receipt or change registry state; callers own audited storage.
    """
    absolute = root.absolute()
    _plain_path(absolute, directory=True)
    directory = absolute / expected.id.hex
    _plain_path(directory, directory=True)
    artifact = directory / ("artifact." + expected.manifest.format)
    receipt = directory / "manifest.json"
    if {entry.name for entry in directory.iterdir()} != {artifact.name, receipt.name}:
        raise ValueError("Unexpected files in the private model bundle")
    with _private_file(receipt, MAX_RECEIPT_BYTES) as stream:
        stored_receipt = stream.read(MAX_RECEIPT_BYTES + 1)
    saved = QuarantinedBundle.model_validate(_json_object(stored_receipt))
    canonical = expected.manifest.model_dump_json().encode()
    manifest_hash = hashlib.sha256(canonical).hexdigest()
    if saved != expected or manifest_hash != expected.manifest_sha256:
        raise ValueError("Saved manifest does not match the trusted quarantine receipt")
    digest = hashlib.sha256()
    size = 0
    with _private_file(artifact, expected.manifest.artifact_bytes) as stream:
        while chunk := stream.read(65_536):
            size += len(chunk)
            if size > expected.manifest.artifact_bytes:
                raise ValueError("Artifact exceeds its declared bounded size")
            digest.update(chunk)
        if (
            size != expected.manifest.artifact_bytes
            or digest.hexdigest() != expected.manifest.artifact_sha256
        ):
            raise ValueError("Saved artifact size or checksum does not match its manifest")
        stream.seek(0)
        header_hash, tensor_bytes, tensors = (
            _structure(stream, size)
            if expected.manifest.format == "safetensors"
            else (None, None, ())
        )
    _plain_path(directory, directory=True)
    available = expected.manifest.format == "safetensors"
    return StructuralValidationReceipt(
        bundle_id=expected.id,
        format_validation="STRUCTURE_VALID" if available else "UNAVAILABLE",
        reason="BOUNDED_SAFETENSORS_STRUCTURE" if available else "ONNX_PARSER_NOT_INSTALLED",
        validated_at=datetime.now(UTC),
        manifest=expected.manifest,
        manifest_sha256=manifest_hash,
        stored_receipt_sha256=hashlib.sha256(stored_receipt).hexdigest(),
        artifact_sha256=digest.hexdigest(),
        artifact_bytes=size,
        header_sha256=header_hash,
        tensor_data_bytes=tensor_bytes,
        tensors=tensors,
    )
