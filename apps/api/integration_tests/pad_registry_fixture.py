"""Signed tiny software fixture for registry wiring, never PAD training or quality evidence."""

import hashlib
import json
import secrets
import struct
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4

from pydantic import SecretStr

from integration_tests.test_analysis_database import request, second_admin
from integration_tests.test_authorization_database import Stack
from neuroproctor.modules.analysis.attestations import attest_validated_artifact, report_signature
from neuroproctor.modules.analysis.contracts import ModelManifest
from neuroproctor.modules.analysis.quarantine import quarantine_bundle
from neuroproctor.modules.analysis.registry_contracts import EvaluationReport, SubmitReport
from neuroproctor.modules.analysis.repository import ModelRegistry, SQLAcceptedModelCatalog
from neuroproctor.modules.analysis.validation import validate_quarantined_bundle


async def accepted_pad_fixture(s: Stack, root: Path) -> tuple[SQLAcceptedModelCatalog, UUID]:
    """Exercise actual signed gates with one scalar and explicit synthetic test measurements.

    This lives only in a disposable test database, contains no trained architecture,
    images or attack data, and cannot establish APCER/BPCER or real PAD acceptance.
    """
    key = SecretStr(secrets.token_hex(32))
    s.app.state.model_registry = ModelRegistry(s.app.state.authorization_repository, key)
    header = json.dumps(
        {"software_fixture": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}
    ).encode()
    header += b" " * ((-len(header)) % 8)
    payload = struct.pack("<Q", len(header)) + header + struct.pack("<f", 1.0)
    manifest = ModelManifest(
        schema_version="1",
        revision=uuid4(),
        task="presentation_attack",
        format="safetensors",
        artifact_sha256=hashlib.sha256(payload).hexdigest(),
        artifact_bytes=len(payload),
        config_sha256="a" * 64,
        dataset_manifest_sha256="b" * 64,
        license_expression="LicenseRef-Synthetic-Software-Fixture",
        provenance_sha256="c" * 64,
        labels=("synthetic_metadata_fixture",),
    )
    bundle = quarantine_bundle(root, manifest, BytesIO(payload))
    receipt = validate_quarantined_bundle(root, bundle)
    created = await request(
        s,
        "university_admin",
        "POST",
        "",
        {
            "command_id": str(uuid4()),
            "quarantine_id": str(bundle.id),
            "manifest": manifest.model_dump(mode="json"),
        },
    )
    assert created.status_code == 200, created.text
    model = created.json()
    policy = await request(
        s,
        "university_admin",
        "POST",
        "/evaluation-policies",
        {
            "command_id": str(uuid4()),
            "task": "presentation_attack",
            "minimum_samples": 2,
            "rights_review_sha256": "d" * 64,
            "approval_basis_sha256": "e" * 64,
            "requirements": [
                {"metric": name, "comparison": "lte", "threshold": 0.5}
                for name in ("apcer", "bpcer")
            ],
        },
    )
    assert policy.status_code == 200, policy.text
    signed_validation = attest_validated_artifact(key, s.tenant, receipt)
    response = await request(
        s, "university_admin", "POST", "/reports", signed_validation.model_dump(mode="json")
    )
    assert response.status_code == 200, response.text
    instant = datetime.now(UTC)
    evaluation = EvaluationReport(
        schema_version="1",
        id=uuid4(),
        institution_id=s.tenant,
        model_revision=manifest.revision,
        manifest_sha256=model["manifest_sha256"],
        artifact_sha256=manifest.artifact_sha256,
        issued_at=instant,
        kind="INDEPENDENT_EVALUATION",
        gate_id=UUID(policy.json()["id"]),
        run_id=uuid4(),
        run_started_at=instant,
        run_completed_at=instant,
        config_sha256="a" * 64,
        heldout_dataset_sha256="9" * 64,
        split_audit_sha256="8" * 64,
        rights_evidence_sha256="d" * 64,
        evaluation_artifact_sha256="7" * 64,
        sample_count=2,
        metrics={"apcer": 0.25, "bpcer": 0.25},
    )
    signed_evaluation = SubmitReport(report=evaluation, signature=report_signature(key, evaluation))
    response = await request(
        s, "university_admin", "POST", "/reports", signed_evaluation.model_dump(mode="json")
    )
    assert response.status_code == 200, response.text
    await second_admin(s)
    approved = await request(
        s,
        "exam_admin",
        "POST",
        f"/{manifest.revision}/approve",
        {
            "command_id": str(uuid4()),
            "approval_basis_sha256": "e" * 64,
            "validation_report_id": str(signed_validation.report.id),
            "evaluation_report_id": str(evaluation.id),
        },
    )
    assert approved.status_code == 200, approved.text
    promoted = await request(
        s,
        "exam_admin",
        "POST",
        "/tasks/presentation_attack/promote",
        {
            "command_id": str(uuid4()),
            "model_revision": str(manifest.revision),
            "expected_revision": 0,
        },
    )
    assert promoted.status_code == 200, promoted.text
    return SQLAcceptedModelCatalog(s.runtime, key), manifest.revision
