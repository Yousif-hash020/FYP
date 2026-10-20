import importlib.util
import json
from pathlib import Path
from types import ModuleType
from uuid import uuid4

import pytest

from neuroproctor.modules.analysis.attestations import report_signature
from neuroproctor.modules.analysis.registry_contracts import SubmitReport


def operator() -> ModuleType:
    path = Path(__file__).resolve().parents[4] / "scripts" / "import_model_bundle.py"
    spec = importlib.util.spec_from_file_location("operator_bundle_import", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_operator_import_emits_only_quarantined_metadata_and_signed_validation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from pydantic import SecretStr

    from tests.analysis.test_validation import bundle, tensor_file

    source_root, target_root = tmp_path / "source", tmp_path / "quarantine"
    source_root.mkdir()
    target_root.mkdir()
    original = bundle(
        source_root,
        tensor_file(
            {
                "fixture": {
                    "dtype": "F32",
                    "shape": [2],
                    "data_offsets": [0, 8],
                }
            }
        ),
    )
    manifest = tmp_path / "manifest.json"
    manifest.write_text(original.manifest.model_dump_json(), encoding="utf-8")
    key = SecretStr("operator-test-only-" * 3)
    monkeypatch.setenv("NEUROPROCTOR_MODEL_ATTESTATION_KEY", key.get_secret_value())
    result = operator().main(
        [
            "--manifest",
            str(manifest),
            "--weights",
            str(source_root / original.id.hex / "artifact.safetensors"),
            "--quarantine-root",
            str(target_root),
            "--institution",
            str(uuid4()),
        ]
    )
    assert result == 0
    payload = json.loads(capsys.readouterr().out)
    signed = SubmitReport.model_validate(payload["validation_attestation"])
    assert signed.signature == report_signature(key, signed.report)
    assert payload["state"] == "QUARANTINED" and payload["model_acceptance"] == "NOT_EVALUATED"
    assert payload["network_requests"] == 0 and payload["model_execution"] is False
