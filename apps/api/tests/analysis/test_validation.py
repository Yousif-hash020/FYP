import hashlib
import json
import os
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest

from neuroproctor.modules.analysis.contracts import ModelManifest
from neuroproctor.modules.analysis.quarantine import QuarantinedBundle, quarantine_bundle
from neuroproctor.modules.analysis.validation import MAX_HEADER_BYTES, validate_quarantined_bundle


def bundle(root: Path, payload: bytes, *, onnx: bool = False) -> QuarantinedBundle:
    manifest = ModelManifest(
        schema_version="1",
        revision=uuid4(),
        task="person_objects",
        format="onnx" if onnx else "safetensors",
        artifact_sha256=hashlib.sha256(payload).hexdigest(),
        artifact_bytes=len(payload),
        config_sha256="a" * 64,
        dataset_manifest_sha256="b" * 64,
        license_expression="Apache-2.0",
        provenance_sha256="c" * 64,
        labels=("person",),
    )
    return quarantine_bundle(root, manifest, BytesIO(payload))


def tensor_file(header: object, data: bytes = b"\x00" * 8) -> bytes:
    encoded = json.dumps(header, separators=(",", ":")).encode()
    return len(encoded).to_bytes(8, "little") + encoded + data


def descriptor(
    dtype: str = "F32", shape: object = None, offsets: object = None
) -> dict[str, object]:
    return {
        "dtype": dtype,
        "shape": [2] if shape is None else shape,
        "data_offsets": [0, 8] if offsets is None else offsets,
    }


def test_saved_tensor_bytes_receive_exact_structural_receipt_without_acceptance(
    tmp_path: Path,
) -> None:
    payload = tensor_file(
        {
            "weights": descriptor(),
            "empty": descriptor("U8", [0, 2], [8, 8]),
            "scalar": descriptor("I16", [], [8, 10]),
            "__metadata__": {"description": "local fixture"},
        },
        b"\x00" * 10,
    )
    imported = bundle(tmp_path, payload)
    result = validate_quarantined_bundle(tmp_path, imported)
    assert result.bundle_id == imported.id and result.manifest == imported.manifest
    assert result.format_validation == "STRUCTURE_VALID"
    assert result.state == "QUARANTINED" and result.model_acceptance == "NOT_EVALUATED"
    assert result.artifact_sha256 == hashlib.sha256(payload).hexdigest()
    assert result.manifest_sha256 == imported.manifest_sha256
    stored = (tmp_path / imported.id.hex / "manifest.json").read_bytes()
    assert result.stored_receipt_sha256 == hashlib.sha256(stored).hexdigest()
    header_size = int.from_bytes(payload[:8], "little")
    assert result.header_sha256 == hashlib.sha256(payload[8 : 8 + header_size]).hexdigest()
    assert result.tensor_data_bytes == 10
    assert [tensor.name for tensor in result.tensors] == ["weights", "empty", "scalar"]
    assert imported.format_validation == "NOT_PERFORMED"
    assert len(list((tmp_path / imported.id.hex).iterdir())) == 2


@pytest.mark.parametrize(
    "header,data",
    [
        ({"weights": descriptor("PICKLE")}, b"\x00" * 8),
        ({"weights": descriptor(shape=[True, 2])}, b"\x00" * 8),
        ({"weights": descriptor(shape=[-2])}, b"\x00" * 8),
        ({"weights": descriptor(shape=[1] * 17)}, b"\x00" * 8),
        ({"weights": descriptor(shape=[268_435_457])}, b"\x00" * 8),
        ({"weights": descriptor(shape=[3])}, b"\x00" * 8),
        ({"weights": descriptor(offsets=[False, 8])}, b"\x00" * 8),
        ({"weights": descriptor(offsets=[0, 9])}, b"\x00" * 8),
        ({"weights": descriptor(offsets=[8, 0])}, b"\x00" * 8),
        ({"weights": descriptor(offsets=[1, 9])}, b"\x00" * 9),
        ({"weights": descriptor()}, b"\x00" * 9),
        ({"a": descriptor(), "b": descriptor()}, b"\x00" * 8),
        ({"weights": descriptor(), "__metadata__": {"untrusted": {"nested": 1}}}, b"\x00" * 8),
        ({"weights": {**descriptor(), "python_module": "untrusted"}}, b"\x00" * 8),
        ({"": descriptor()}, b"\x00" * 8),
        ({"bad\x00name": descriptor()}, b"\x00" * 8),
        ({"__metadata__": {"empty": "no tensors"}}, b""),
        ([], b""),
    ],
)
def test_inconsistent_or_unsupported_tensor_structures_are_rejected(
    tmp_path: Path, header: object, data: bytes
) -> None:
    imported = bundle(tmp_path, tensor_file(header, data))
    with pytest.raises(ValueError):
        validate_quarantined_bundle(tmp_path, imported)


@pytest.mark.parametrize(
    "header",
    [
        b'{"w":{"dtype":"F32","dtype":"I64","shape":[1],"data_offsets":[0,8]}}',
        b'{"w":{"dtype":"I64","shape":[1],"data_offsets":[0,8]},"w":{}}',
        b'{"w":{"dtype":"I64","shape":[NaN],"data_offsets":[0,8]}}',
        b'{"w":{"dtype":"I64","shape":[1],"data_offsets":[0,8]},"__metadata__":{"k":"a","k":"b"}}',
        b'{"w":{"dtype":"I64","shape":[1],"data_offsets":[0,8]}}\n',
        b'{"w":"\xff"}',
        b'{"\\ud800":{"dtype":"I64","shape":[1],"data_offsets":[0,8]}}',
        b" " + b"{}",
    ],
)
def test_duplicate_non_finite_and_invalid_utf8_headers_are_rejected(
    tmp_path: Path, header: bytes
) -> None:
    imported = bundle(tmp_path, len(header).to_bytes(8, "little") + header + b"\x00" * 8)
    with pytest.raises(ValueError):
        validate_quarantined_bundle(tmp_path, imported)


@pytest.mark.parametrize(
    "payload",
    [
        b"\x80\x04pickle fixture never loaded",
        b"PK\x03\x04archive never extracted",
        b"MZexecutable never executed",
        b"import os; untrusted()",
        b"x" * 7,
        (MAX_HEADER_BYTES + 1).to_bytes(8, "little") + b"{}",
        (100).to_bytes(8, "little") + b"{}",
    ],
)
def test_non_tensor_formats_and_truncated_or_oversized_headers_are_rejected(
    tmp_path: Path, payload: bytes
) -> None:
    imported = bundle(tmp_path, payload)
    with pytest.raises(ValueError):
        validate_quarantined_bundle(tmp_path, imported)


def test_post_quarantine_tampering_and_substituted_manifest_are_rejected(tmp_path: Path) -> None:
    imported = bundle(tmp_path, tensor_file({"weights": descriptor()}))
    artifact = tmp_path / imported.id.hex / "artifact.safetensors"
    payload = artifact.read_bytes()
    artifact.write_bytes(payload[:-1] + b"\x01")
    with pytest.raises(ValueError, match="checksum"):
        validate_quarantined_bundle(tmp_path, imported)
    artifact.write_bytes(payload)
    receipt = tmp_path / imported.id.hex / "manifest.json"
    substituted = imported.model_copy(update={"id": uuid4()})
    receipt.write_text(substituted.model_dump_json(), encoding="utf-8")
    with pytest.raises(ValueError, match="trusted quarantine"):
        validate_quarantined_bundle(tmp_path, imported)


def test_extra_executable_path_is_not_imported_or_executed(tmp_path: Path) -> None:
    imported = bundle(tmp_path, tensor_file({"weights": descriptor()}))
    (tmp_path / imported.id.hex / "model.py").write_text("raise RuntimeError('never import')")
    with pytest.raises(ValueError, match="Unexpected files"):
        validate_quarantined_bundle(tmp_path, imported)


def test_hard_link_to_external_artifact_is_rejected(tmp_path: Path) -> None:
    imported = bundle(tmp_path, tensor_file({"weights": descriptor()}))
    artifact = tmp_path / imported.id.hex / "artifact.safetensors"
    external = tmp_path / "external.safetensors"
    os.link(artifact, external)
    with pytest.raises(ValueError, match="without hard links"):
        validate_quarantined_bundle(tmp_path, imported)


def test_symbolic_link_traversal_to_bundle_is_rejected(tmp_path: Path) -> None:
    private = tmp_path / "private"
    private.mkdir()
    imported = bundle(private, tensor_file({"weights": descriptor()}))
    alias = tmp_path / "alias"
    try:
        alias.symlink_to(private, target_is_directory=True)
    except OSError as exc:
        if getattr(exc, "winerror", None) == 1314:
            pytest.skip("Host account cannot create symlinks; reparse check remains unverified")
        raise
    with pytest.raises(ValueError, match="Symlink or reparse-point"):
        validate_quarantined_bundle(alias, imported)


def test_onnx_remains_explicitly_unvalidated_even_with_matching_saved_checksum(
    tmp_path: Path,
) -> None:
    imported = bundle(tmp_path, b"not a valid ONNX graph", onnx=True)
    result = validate_quarantined_bundle(tmp_path, imported)
    assert result.format_validation == "UNAVAILABLE"
    assert result.reason == "ONNX_PARSER_NOT_INSTALLED"
    assert result.model_acceptance == "NOT_EVALUATED"
    assert result.tensors == () and result.header_sha256 is None
    assert result.tensor_data_bytes is None


def test_metadata_strings_are_never_interpreted_as_imports_paths_or_commands(
    tmp_path: Path,
) -> None:
    payload = tensor_file(
        {
            "weights": descriptor(),
            "__metadata__": {"command": "__import__('untrusted')", "path": "../../model.py"},
        }
    )
    imported = bundle(tmp_path, payload)
    assert validate_quarantined_bundle(tmp_path, imported).format_validation == "STRUCTURE_VALID"
