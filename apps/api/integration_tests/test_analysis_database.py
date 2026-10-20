"""Real PG registry/security checks; signed test evaluations are NOT real ML metrics."""

import asyncio
import hashlib
import json
import secrets
import struct
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any, cast
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker

from integration_tests.test_authorization_database import Stack, stack
from neuroproctor.modules.analysis.attestations import attest_validated_artifact, report_signature
from neuroproctor.modules.analysis.contracts import AnalysisRequest, ModelManifest
from neuroproctor.modules.analysis.models import ModelRow
from neuroproctor.modules.analysis.quarantine import quarantine_bundle
from neuroproctor.modules.analysis.registry_contracts import EvaluationReport, SubmitReport
from neuroproctor.modules.analysis.repository import ModelRegistry, SQLAcceptedModelCatalog
from neuroproctor.modules.analysis.validation import validate_quarantined_bundle
from neuroproctor.modules.authorization.models import AuditRow


async def request(
    s: Stack,
    label: str | None,
    method: str,
    path: str,
    body: dict[str, Any] | None = None,
    *,
    csrf: bool = True,
) -> httpx.Response:
    headers = {}
    if label:
        current = s.sessions[label]
        headers = {"Cookie": f"np_session={current.session_id}", "Origin": "http://localhost:5173"}
        if csrf:
            headers["X-CSRF-Token"] = current.csrf_token
    return await s.client.request(method, "/api/v1/models" + path, json=body, headers=headers)


def fixture_model(root: Path, value: float = 1.0) -> tuple[dict[str, Any], Any]:
    """A real one-tensor file, not an architecture, trained weight set or quality model."""
    header = json.dumps(
        {"fixture": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}
    ).encode()
    header += b" " * ((-len(header)) % 8)
    payload = struct.pack("<Q", len(header)) + header + struct.pack("<f", value)
    manifest = ModelManifest(
        schema_version="1",
        revision=uuid4(),
        task="person_objects",
        format="safetensors",
        artifact_sha256=hashlib.sha256(payload).hexdigest(),
        artifact_bytes=len(payload),
        config_sha256="a" * 64,
        dataset_manifest_sha256="b" * 64,
        license_expression="LicenseRef-Software-Fixture",
        provenance_sha256="c" * 64,
        labels=("fixture",),
    )
    bundle = quarantine_bundle(root, manifest, BytesIO(payload))
    receipt = validate_quarantined_bundle(root, bundle)
    return {
        "command_id": str(uuid4()),
        "quarantine_id": str(bundle.id),
        "manifest": manifest.model_dump(mode="json"),
    }, receipt


async def second_admin(s: Stack) -> str:
    response = await s.request(
        "university_admin",
        "POST",
        "/assignments",
        body={
            "principal_id": str(s.ids["exam_admin"]),
            "role": "university_admin",
            "scope_type": "institution",
            "scope_id": str(s.tenant),
        },
    )
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


async def gate(s: Stack) -> dict[str, Any]:
    response = await request(
        s,
        "university_admin",
        "POST",
        "/evaluation-policies",
        {
            "command_id": str(uuid4()),
            "task": "person_objects",
            "minimum_samples": 2,
            "rights_review_sha256": "d" * 64,
            "approval_basis_sha256": "e" * 64,
            "requirements": [
                {"metric": name, "comparison": "gte", "threshold": 0.5}
                for name in ("map50", "precision", "recall")
            ],
        },
    )
    assert response.status_code == 200, response.text
    return cast(dict[str, Any], response.json())


def analysis_work(s: Stack, revision: UUID | None = None) -> AnalysisRequest:
    now = datetime.now(UTC)
    return AnalysisRequest(
        schema_version="1",
        request_id=uuid4(),
        institution_id=s.tenant,
        attempt_id=uuid4(),
        recording_id=uuid4(),
        policy_version=1,
        task="person_objects",
        source="camera",
        model_revision=revision,
        captured_at=now,
        deadline=now + timedelta(seconds=5),
        frames=(
            {
                "segment_id": uuid4(),
                "pts": 0,
                "timebase": {"numerator": 1, "denominator": 1000},
                "sha256": "f" * 64,
            },
        ),
    )


async def reports(
    s: Stack,
    key: SecretStr,
    registration: dict[str, Any],
    receipt: Any,
    policy: dict[str, Any],
) -> tuple[str, str]:
    validation = attest_validated_artifact(key, s.tenant, receipt)
    result = await request(
        s, "university_admin", "POST", "/reports", validation.model_dump(mode="json")
    )
    assert result.status_code == 200, result.text
    instant = datetime.now(UTC)
    evaluation = EvaluationReport(
        schema_version="1",
        id=uuid4(),
        institution_id=s.tenant,
        model_revision=UUID(registration["id"]),
        manifest_sha256=registration["manifest_sha256"],
        artifact_sha256=registration["manifest"]["artifact_sha256"],
        issued_at=instant,
        kind="INDEPENDENT_EVALUATION",
        gate_id=UUID(policy["id"]),
        run_id=uuid4(),
        run_started_at=instant,
        run_completed_at=instant,
        config_sha256="a" * 64,
        heldout_dataset_sha256="9" * 64,
        split_audit_sha256="8" * 64,
        rights_evidence_sha256="d" * 64,
        evaluation_artifact_sha256="7" * 64,
        sample_count=2,
        metrics={"map50": 0.75, "precision": 0.75, "recall": 0.75},
    )
    signed = SubmitReport(report=evaluation, signature=report_signature(key, evaluation))
    result = await request(
        s, "university_admin", "POST", "/reports", signed.model_dump(mode="json")
    )
    assert result.status_code == 200, result.text
    return str(validation.report.id), str(evaluation.id)


def test_model_registry_authorization_trust_and_evaluation_gates(tmp_path: Path) -> None:
    async def scenario() -> None:
        async with stack() as s:
            key = SecretStr(secrets.token_hex(32))
            body, receipt = fixture_model(tmp_path)
            for role in ("student", "invigilator", "reviewer", "exam_admin"):
                denied = await request(s, role, "POST", "", body)
                assert denied.status_code == 403, denied.text
            assert (await request(s, None, "POST", "", body)).status_code == 401
            assert (
                await request(s, "university_admin", "POST", "", body, csrf=False)
            ).status_code == 403
            created = await request(s, "university_admin", "POST", "", body)
            assert created.status_code == 200, created.text
            model = created.json()
            mid = model["id"]
            assert model["status"] == "QUARANTINED"
            assert (await request(s, "foreign_admin", "GET", f"/{mid}")).status_code == 404
            assert (await request(s, "student", "GET", f"/{mid}")).status_code == 403
            assert (await request(s, "university_admin", "POST", "", body)).json()["id"] == mid
            changed = dict(body, quarantine_id=str(uuid4()))
            assert (await request(s, "university_admin", "POST", "", changed)).status_code == 409
            command = {"command_id": str(uuid4()), "approval_basis_sha256": "e" * 64}
            denied = await request(s, "university_admin", "POST", f"/{mid}/approve", command)
            assert denied.json()["code"] == "MODEL_ACCEPTANCE_GATES_MISSING"
            deploy = {"command_id": str(uuid4()), "model_revision": mid, "expected_revision": 0}
            assert (
                await request(
                    s, "university_admin", "POST", "/tasks/person_objects/promote", deploy
                )
            ).status_code == 409
            signed = attest_validated_artifact(key, s.tenant, receipt)
            disabled = await request(
                s, "university_admin", "POST", "/reports", signed.model_dump(mode="json")
            )
            assert disabled.status_code == 503
            s.app.state.model_registry = ModelRegistry(s.app.state.authorization_repository, key)
            tampered = signed.model_dump(mode="json")
            tampered["report"]["artifact_sha256"] = "0" * 64
            assert (
                await request(s, "university_admin", "POST", "/reports", tampered)
            ).status_code == 403
            policy = await gate(s)
            validation_id, evaluation_id = await reports(s, key, model, receipt, policy)
            command.update(validation_report_id=validation_id, evaluation_report_id=evaluation_id)
            own = await request(s, "university_admin", "POST", f"/{mid}/approve", command)
            assert own.json()["code"] == "MODEL_INDEPENDENT_APPROVER_REQUIRED"
            role_id = await second_admin(s)
            # Re-sign an intentionally failing software-fixture report; never an ML metric claim.
            async with async_sessionmaker(s.admin)() as db:
                from neuroproctor.modules.analysis.models import ReportRow

                original = await db.get(ReportRow, UUID(evaluation_id))
                assert original is not None
                failed = EvaluationReport.model_validate(original.report).model_copy(
                    update={
                        "id": uuid4(),
                        "metrics": {"map50": 0.1, "precision": 0.1, "recall": 0.1},
                    }
                )
            result = await request(
                s,
                "university_admin",
                "POST",
                "/reports",
                SubmitReport(
                    report=failed,
                    signature=report_signature(key, failed),
                ).model_dump(mode="json"),
            )
            assert result.status_code == 200, result.text
            bad = dict(command, command_id=str(uuid4()), evaluation_report_id=str(failed.id))
            result = await request(s, "exam_admin", "POST", f"/{mid}/approve", bad)
            assert result.json()["code"] == "MODEL_EVALUATION_GATE_FAILED"
            approved = await request(s, "exam_admin", "POST", f"/{mid}/approve", command)
            assert approved.status_code == 200, approved.text
            assert (
                await request(s, "exam_admin", "POST", f"/{mid}/approve", command)
            ).json() == approved.json()
            assert (await request(s, "university_admin", "GET", f"/{mid}")).json()[
                "status"
            ] == "AI_MODEL_ACCEPTED"
            # Actual role revocation immediately removes governance access.
            revoked = await s.request("university_admin", "DELETE", f"/assignments/{role_id}")
            assert revoked.status_code == 204, revoked.text
            assert (await request(s, "exam_admin", "GET", f"/{mid}")).status_code == 403
            async with async_sessionmaker(s.admin)() as db:
                actions = set(
                    (
                        await db.scalars(
                            select(AuditRow.action).where(AuditRow.institution_id == s.tenant)
                        )
                    ).all()
                )
            assert {
                "analysis.register",
                "analysis.read",
                "analysis.gate",
                "analysis.report",
                "analysis.approve",
            } <= actions

    asyncio.run(scenario())


def test_registry_rollback_revocation_forced_rls_and_immutable_history(tmp_path: Path) -> None:
    async def scenario() -> None:
        async with stack() as s:
            key = SecretStr(secrets.token_hex(32))
            s.app.state.model_registry = ModelRegistry(s.app.state.authorization_repository, key)
            await second_admin(s)
            policy = await gate(s)
            accepted: list[tuple[str, str]] = []
            catalog = SQLAcceptedModelCatalog(s.runtime, key)
            assert await catalog.accepted_revision(analysis_work(s)) is None
            for index in (1, 2):
                body, receipt = fixture_model(tmp_path, float(index))
                result = await request(s, "university_admin", "POST", "", body)
                assert result.status_code == 200, result.text
                model = result.json()
                validation_id, evaluation_id = await reports(s, key, model, receipt, policy)
                result = await request(
                    s,
                    "exam_admin",
                    "POST",
                    f"/{model['id']}/approve",
                    {
                        "command_id": str(uuid4()),
                        "validation_report_id": validation_id,
                        "evaluation_report_id": evaluation_id,
                        "approval_basis_sha256": "e" * 64,
                    },
                )
                assert result.status_code == 200, result.text
                accepted.append((model["id"], result.json()["id"]))
                result = await request(
                    s,
                    "exam_admin",
                    "POST",
                    "/tasks/person_objects/promote",
                    {
                        "command_id": str(uuid4()),
                        "model_revision": model["id"],
                        "expected_revision": index - 1,
                    },
                )
                assert result.status_code == 200, result.text
                assert result.json()["revision"] == index
            first, second = accepted[0][0], accepted[1][0]
            assert await catalog.accepted_revision(analysis_work(s)) == UUID(second)
            assert await catalog.accepted_revision(analysis_work(s, UUID(first))) is None
            command = {"command_id": str(uuid4()), "model_revision": first, "expected_revision": 2}
            rollback = await request(
                s, "exam_admin", "POST", "/tasks/person_objects/rollback", command
            )
            assert rollback.status_code == 200, rollback.text
            assert rollback.json()["revision"] == 3
            assert await catalog.accepted_revision(analysis_work(s)) == UUID(first)
            stale = dict(command, command_id=str(uuid4()))
            assert (
                await request(s, "exam_admin", "POST", "/tasks/person_objects/promote", stale)
            ).status_code == 409
            result = await request(
                s,
                "exam_admin",
                "POST",
                f"/{first}/revoke",
                {
                    "command_id": str(uuid4()),
                    "expected_decision_id": accepted[0][1],
                    "approval_basis_sha256": "e" * 64,
                },
            )
            assert result.status_code == 200, result.text
            assert await catalog.accepted_revision(analysis_work(s)) is None
            current = await request(s, "exam_admin", "GET", "/tasks/person_objects/active")
            assert current.json()["model_revision"] is None
            assert current.json()["analysis_status"] == "AI_CONTRACT_ONLY"
            assert (
                await request(
                    s,
                    "exam_admin",
                    "POST",
                    "/tasks/person_objects/rollback",
                    dict(
                        command,
                        command_id=str(uuid4()),
                        expected_revision=3,
                    ),
                )
            ).status_code == 409
            runtime = async_sessionmaker(s.runtime)
            async with runtime() as db, db.begin():
                assert len((await db.scalars(select(ModelRow))).all()) == 0
                await db.execute(
                    text("SELECT set_config('np.institution_id', :tenant, true)"),
                    {"tenant": str(s.foreign_tenant)},
                )
                assert len((await db.scalars(select(ModelRow))).all()) == 0
            async with runtime() as db, db.begin():
                await db.execute(
                    text("SELECT set_config('np.institution_id', :tenant, true)"),
                    {"tenant": str(s.foreign_tenant)},
                )
                with pytest.raises(SQLAlchemyError):
                    await db.execute(
                        text(
                            "INSERT INTO analysis_bindings "
                            "(institution_id,task,model_revision,revision) "
                            "VALUES (:tenant,'person_objects',:model,1)"
                        ),
                        {"tenant": s.foreign_tenant, "model": UUID(first)},
                    )
                await db.rollback()
            async with runtime() as db, db.begin():
                await db.execute(
                    text("SELECT set_config('np.institution_id', :tenant, true)"),
                    {"tenant": str(s.tenant)},
                )
                with pytest.raises(SQLAlchemyError):
                    await db.execute(
                        text(
                            "UPDATE analysis_bindings SET revision=revision+2 "
                            "WHERE institution_id=:tenant"
                        ),
                        {"tenant": s.tenant},
                    )
                await db.rollback()
            for statement in (
                "DELETE FROM analysis_models",
                "DELETE FROM analysis_gates",
                "DELETE FROM analysis_reports",
                "DELETE FROM analysis_decisions",
                "DELETE FROM analysis_deployments",
            ):
                async with runtime() as db, db.begin():
                    await db.execute(
                        text("SELECT set_config('np.institution_id', :tenant, true)"),
                        {"tenant": str(s.tenant)},
                    )
                    with pytest.raises(SQLAlchemyError):
                        await db.execute(text(statement))
                    await db.rollback()
            async with async_sessionmaker(s.admin)() as db:
                flags = (
                    await db.execute(
                        text(
                            "SELECT relname,relrowsecurity,relforcerowsecurity FROM pg_class "
                            "WHERE relname LIKE 'analysis_%' AND relkind='r'"
                        )
                    )
                ).all()
                assert len(flags) == 6 and all(enabled and forced for _, enabled, forced in flags)
                with pytest.raises(SQLAlchemyError):
                    await db.execute(
                        text("UPDATE analysis_models SET manifest_sha256=:value"),
                        {"value": "0" * 64},
                    )
                await db.rollback()
            # Actual tests persist only software-fixture metadata in this disposable DB.
            # No model is promoted in the application database or executed by this test.

    asyncio.run(scenario())
