import hashlib
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest

from neuroproctor.modules.analysis.contracts import ModelManifest
from neuroproctor.modules.analysis.quarantine import quarantine_bundle


def manifest(payload: bytes) -> ModelManifest:
    return ModelManifest(
        schema_version="1",
        revision=uuid4(),
        task="person_objects",
        format="safetensors",
        artifact_sha256=hashlib.sha256(payload).hexdigest(),
        artifact_bytes=len(payload),
        config_sha256="a" * 64,
        dataset_manifest_sha256="b" * 64,
        license_expression="Apache-2.0",
        provenance_sha256="c" * 64,
        labels=("person",),
    )


def test_quarantine_preserves_bytes_without_claiming_format_validity_or_model_acceptance(
    tmp_path: Path,
) -> None:
    # Deliberately not a real tensor: matching bytes may enter quarantine but never a loader.
    payload = b"untrusted non-executable test fixture"
    first = quarantine_bundle(tmp_path, manifest(payload), BytesIO(payload))
    second = quarantine_bundle(tmp_path, manifest(payload), BytesIO(payload))
    assert first.id != second.id
    assert first.state == "QUARANTINED" and first.format_validation == "NOT_PERFORMED"
    directory = tmp_path / first.id.hex
    assert (directory / "artifact.safetensors").read_bytes() == payload
    assert (directory / "manifest.json").is_file()
    assert len(first.manifest_sha256) == 64


@pytest.mark.parametrize("actual", [b"", b"x" * 16, b"x" * 18, b"z" * 17])
def test_corrupt_truncated_and_oversized_bundles_leave_no_import(
    tmp_path: Path, actual: bytes
) -> None:
    with pytest.raises(ValueError):
        quarantine_bundle(tmp_path, manifest(b"x" * 17), BytesIO(actual))
    assert list(tmp_path.iterdir()) == []


def test_missing_operator_directory_is_not_created(tmp_path: Path) -> None:
    missing = tmp_path / "not-provisioned"
    with pytest.raises(FileNotFoundError):
        quarantine_bundle(missing, manifest(b"x"), BytesIO(b"x"))
    assert not missing.exists()
