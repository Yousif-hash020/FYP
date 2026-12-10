"""Operator-only attestation helpers. No signing endpoint is exposed."""

import hashlib
import hmac
import json
from datetime import UTC, datetime
from uuid import UUID, uuid4

from pydantic import SecretStr

from neuroproctor.modules.analysis.registry_contracts import (
    EvaluationReport,
    SubmitReport,
    ValidationReport,
)
from neuroproctor.modules.analysis.validation import StructuralValidationReceipt


def report_signature(key: SecretStr, report: ValidationReport | EvaluationReport) -> str:
    if len(key.get_secret_value().encode()) < 32:
        raise ValueError("A separate operator attestation key of at least 32 bytes is required")
    canonical = json.dumps(
        report.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode()
    value = b"neuroproctor:model-attestation:v1\n" + canonical
    return hmac.new(key.get_secret_value().encode(), value, hashlib.sha256).hexdigest()


def attest_validated_artifact(
    key: SecretStr, institution_id: UUID, receipt: StructuralValidationReceipt
) -> SubmitReport:
    """Invoke only after the real non-executing validator returns its exact receipt."""
    if receipt.format_validation != "STRUCTURE_VALID" or receipt.manifest.format != "safetensors":
        raise ValueError("An available, successful structural validator is required")
    report = ValidationReport(
        schema_version="1",
        id=uuid4(),
        institution_id=institution_id,
        model_revision=receipt.manifest.revision,
        manifest_sha256=receipt.manifest_sha256,
        artifact_sha256=receipt.artifact_sha256,
        issued_at=datetime.now(UTC),
        kind="STRUCTURAL_VALIDATION",
        quarantine_id=receipt.bundle_id,
        validator_version="safe-structure.v1",
        format="safetensors",
        structural_receipt_sha256=hashlib.sha256(receipt.model_dump_json().encode()).hexdigest(),
    )
    return SubmitReport(report=report, signature=report_signature(key, report))
