"""Bounded, non-executing artifact import, separate from validation and promotion.

Only an operator-owned private directory and an already-open input stream enter
this boundary. No URL fetching, archive extraction, pickle or framework loader.
"""

import hashlib
import os
from pathlib import Path
from typing import BinaryIO, Literal
from uuid import UUID, uuid4

from neuroproctor.modules.analysis.contracts import Contract, ModelManifest


class QuarantinedBundle(Contract):
    id: UUID
    state: Literal["QUARANTINED"] = "QUARANTINED"
    format_validation: Literal["NOT_PERFORMED"] = "NOT_PERFORMED"
    manifest_sha256: str
    manifest: ModelManifest


def quarantine_bundle(root: Path, manifest: ModelManifest, source: BinaryIO) -> QuarantinedBundle:
    """Copy bounded bytes and verify their exact digest; never declare a valid model.

    Root must already exist without symlink traversal. Host ACL provisioning is
    the operator's responsibility, particularly on Windows. Quarantine IDs are
    generated internally; manifest revisions and labels cannot select paths.
    A caller must persist this receipt in the owning registry before later use.
    """
    absolute = root.absolute()
    if absolute.resolve(strict=True) != absolute or not absolute.is_dir():
        raise ValueError("An existing private directory without symlinks is required")
    identifier = uuid4()
    directory = absolute / identifier.hex
    directory.mkdir(mode=0o700)
    artifact = directory / ("artifact." + manifest.format)
    receipt = directory / "manifest.json"
    try:
        digest = hashlib.sha256()
        size = 0
        descriptor = os.open(artifact, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as output:
            while True:
                chunk = source.read(min(65_536, manifest.artifact_bytes - size + 1))
                if not chunk:
                    break
                size += len(chunk)
                if size > manifest.artifact_bytes:
                    raise ValueError("Artifact exceeds its declared bounded size")
                digest.update(chunk)
                output.write(chunk)
            output.flush()
            os.fsync(output.fileno())
        if size != manifest.artifact_bytes or digest.hexdigest() != manifest.artifact_sha256:
            raise ValueError("Artifact size or checksum does not match the manifest")
        canonical = manifest.model_dump_json().encode()
        result = QuarantinedBundle(
            id=identifier, manifest_sha256=hashlib.sha256(canonical).hexdigest(), manifest=manifest
        )
        descriptor = os.open(receipt, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as output:
            output.write(result.model_dump_json().encode())
            output.flush()
            os.fsync(output.fileno())
        return result
    except BaseException:
        # Remove only this function's newly created UUID directory and exact files.
        # Resolve the boundary first; no recursive delete or preexisting data removal.
        if directory.resolve().parent == absolute:
            artifact.unlink(missing_ok=True)
            receipt.unlink(missing_ok=True)
            directory.rmdir()
        raise
