"""Operator-only bounded quarantine/validation; no network, framework or model execution."""

import argparse
import json
import os
from pathlib import Path
from uuid import UUID, uuid4

from pydantic import SecretStr, ValidationError

from neuroproctor.modules.analysis.attestations import attest_validated_artifact
from neuroproctor.modules.analysis.contracts import ModelManifest
from neuroproctor.modules.analysis.quarantine import quarantine_bundle
from neuroproctor.modules.analysis.registry_contracts import RegisterModel
from neuroproctor.modules.analysis.validation import validate_quarantined_bundle


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--weights", required=True, type=Path)
    parser.add_argument("--quarantine-root", required=True, type=Path)
    parser.add_argument("--institution", required=True, type=UUID)
    args = parser.parse_args(argv)
    try:
        with args.manifest.open("rb") as stream:
            raw = stream.read(32_769)
        if len(raw) > 32_768:
            raise ValueError("Manifest exceeds its input limit")
        manifest = ModelManifest.model_validate_json(raw)
        # Explicit operator-selected local files only; never fetch an external location.
        with args.weights.open("rb") as source:
            quarantined = quarantine_bundle(args.quarantine_root, manifest, source)
        structural = validate_quarantined_bundle(args.quarantine_root, quarantined)
        raw_key = os.environ.get("NEUROPROCTOR_MODEL_ATTESTATION_KEY")
        attestation = (
            attest_validated_artifact(SecretStr(raw_key), args.institution, structural)
            if raw_key and structural.format_validation == "STRUCTURE_VALID"
            else None
        )
        registration = RegisterModel(
            command_id=uuid4(),
            quarantine_id=quarantined.id,
            manifest=manifest,
        )
        print(
            json.dumps(
                {
                    "schema_version": "1",
                    "state": "QUARANTINED",
                    "model_acceptance": "NOT_EVALUATED",
                    "registration": registration.model_dump(mode="json"),
                    "structural_validation": structural.model_dump(mode="json"),
                    "validation_attestation": attestation.model_dump(mode="json")
                    if attestation
                    else None,
                    "network_requests": 0,
                    "model_execution": False,
                },
                indent=2,
            )
        )
        return 0 if attestation is not None else 2
    except (OSError, ValueError, ValidationError) as exc:
        print(
            json.dumps({"status": "IMPORT_REJECTED", "error_type": type(exc).__name__})
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
