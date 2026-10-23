"""Immutable model registry, predeclared evaluations and audited governance."""

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import timedelta
from typing import Literal, cast, get_args
from uuid import UUID

from pydantic import SecretStr, ValidationError
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.analysis.attestations import report_signature
from neuroproctor.modules.analysis.contracts import AnalysisRequest, Contract, ModelManifest, Task
from neuroproctor.modules.analysis.models import (
    BindingRow,
    DecisionRow,
    DeploymentRow,
    GateRow,
    ModelRow,
    ReportRow,
    now,
)
from neuroproctor.modules.analysis.registry_contracts import (
    ActiveModel,
    DeploymentCommand,
    EvaluationPolicy,
    EvaluationReport,
    GateRecord,
    GovernanceCommand,
    GovernanceRecord,
    ModelRecord,
    RegisterModel,
    SubmitReport,
    ValidationReport,
    AcceptedModelSelection,
)
from neuroproctor.modules.authorization.analysis_audit import record_analysis_audit
from neuroproctor.modules.authorization.policy import Action, Resource, require
from neuroproctor.modules.authorization.repository import (
    AuthorizationRepository,
    AuthorizationTransaction,
)
from neuroproctor.modules.identity.models import UserSession


def digest(value: Contract) -> str:
    # Preserve the fixed-field quarantine manifest digest; normalize flexible JSON maps.
    encoded = (
        value.model_dump_json()
        if isinstance(value, ModelManifest)
        else json.dumps(
            value.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
    )
    return hashlib.sha256(encoded.encode()).hexdigest()


def conflict() -> ApiError:
    return ApiError("MODEL_REVISION_CONFLICT", "Model metadata changed or command conflicts", 409)


def require_manager(tx: AuthorizationTransaction) -> None:
    require(
        tx.principal,
        tx.assignments,
        Action.MODEL_MANAGE,
        Resource(
            institution_id=tx.principal.institution_id,
            id=tx.principal.institution_id,
        ),
    )


def qualified_reports(
    model: ModelRow,
    validation: ReportRow,
    evaluation: ReportRow,
    gate: GateRow,
    key: SecretStr,
) -> bool:
    """Recheck immutable provenance and signed task gates at approval and selection."""
    try:
        manifest = ModelManifest.model_validate(model.manifest)
        v = ValidationReport.model_validate(validation.report)
        e = EvaluationReport.model_validate(evaluation.report)
        policy = EvaluationPolicy.model_validate(gate.policy)
        return (
            digest(manifest) == model.manifest_sha256
            and all(
                r.institution_id == model.institution_id and r.model_revision == model.id
                for r in (validation, evaluation)
            )
            and validation.kind == v.kind
            and evaluation.kind == e.kind
            and v.id == validation.id
            and e.id == evaluation.id
            and all(
                r.institution_id == model.institution_id
                and r.model_revision == model.id
                and r.manifest_sha256 == model.manifest_sha256
                and r.artifact_sha256 == manifest.artifact_sha256
                for r in (v, e)
            )
            and v.quarantine_id == model.quarantine_id
            and v.format == manifest.format
            and hmac.compare_digest(report_signature(key, v), validation.signature)
            and hmac.compare_digest(report_signature(key, e), evaluation.signature)
            and gate.institution_id == model.institution_id
            and e.gate_id == gate.id
            and gate.task == model.task == policy.task
            and e.run_started_at >= gate.created_at
            and e.config_sha256 == manifest.config_sha256
            and e.heldout_dataset_sha256 != manifest.dataset_manifest_sha256
            and e.rights_evidence_sha256 == policy.rights_review_sha256
            and e.sample_count >= policy.minimum_samples
            and all(
                item.metric in e.metrics
                and (
                    e.metrics[item.metric] >= item.threshold
                    if item.comparison == "gte"
                    else e.metrics[item.metric] <= item.threshold
                )
                for item in policy.requirements
            )
        )
    except (ValidationError, ValueError, TypeError):
        return False


async def latest_decision(tx: AuthorizationTransaction, model_id: UUID) -> DecisionRow | None:
    return await tx.session.scalar(
        select(DecisionRow)
        .where(
            DecisionRow.institution_id == tx.principal.institution_id,
            DecisionRow.model_revision == model_id,
        )
        .order_by(DecisionRow.generation.desc())
        .limit(1)
    )


class ModelRegistry:
    def __init__(self, access: AuthorizationRepository, attestation_key: SecretStr | None = None):
        self.access, self.key = access, attestation_key

    async def model(self, tx: AuthorizationTransaction, model_id: UUID) -> ModelRow:
        row = await tx.session.scalar(
            select(ModelRow).where(
                ModelRow.institution_id == tx.principal.institution_id,
                ModelRow.id == model_id,
            )
        )
        if row is None:
            raise ApiError("RESOURCE_NOT_FOUND", "Model revision is unavailable", 404)
        if row.task not in get_args(Task):
            raise ApiError("MODEL_TASK_UNSUPPORTED", "This model task is no longer supported", 409)
        return row

    async def dto(self, tx: AuthorizationTransaction, row: ModelRow) -> ModelRecord:
        decision = await latest_decision(tx, row.id)
        return ModelRecord(
            id=row.id,
            institution_id=row.institution_id,
            quarantine_id=row.quarantine_id,
            manifest=ModelManifest.model_validate(row.manifest),
            manifest_sha256=row.manifest_sha256,
            created_by=row.created_by,
            created_at=row.created_at,
            status="QUARANTINED"
            if decision is None
            else ("AI_MODEL_ACCEPTED" if decision.action == "APPROVE" else "REVOKED"),
        )

    async def register(
        self, current: UserSession, body: RegisterModel, request_id: UUID
    ) -> ModelRecord:
        async with self.access.transaction(current, write=True) as tx:
            require_manager(tx)
            previous = await tx.session.scalar(
                select(ModelRow).where(
                    ModelRow.institution_id == tx.principal.institution_id,
                    ModelRow.command_id == body.command_id,
                )
            )
            if previous:
                if previous.payload_sha256 != digest(body):
                    raise conflict()
                await record_analysis_audit(tx, "analysis.register", previous.id, request_id)
                return await self.dto(tx, previous)
            count = await tx.session.scalar(
                select(func.count())
                .select_from(ModelRow)
                .where(
                    ModelRow.institution_id == tx.principal.institution_id,
                )
            )
            if (count or 0) >= 100:
                raise ApiError("MODEL_QUOTA_EXCEEDED", "Local model registry quota reached", 409)
            row = ModelRow(
                id=body.manifest.revision,
                institution_id=tx.principal.institution_id,
                quarantine_id=body.quarantine_id,
                task=body.manifest.task,
                manifest=body.manifest.model_dump(mode="json"),
                manifest_sha256=digest(body.manifest),
                command_id=body.command_id,
                payload_sha256=digest(body),
                created_by=tx.principal.id,
            )
            tx.session.add(row)
            await tx.session.flush()
            await record_analysis_audit(tx, "analysis.register", row.id, request_id)
            return await self.dto(tx, row)

    async def read(self, current: UserSession, model_id: UUID, request_id: UUID) -> ModelRecord:
        async with self.access.transaction(current) as tx:
            require_manager(tx)
            row = await self.model(tx, model_id)
            await record_analysis_audit(tx, "analysis.read", row.id, request_id)
            return await self.dto(tx, row)

    async def gate(
        self, current: UserSession, body: EvaluationPolicy, request_id: UUID
    ) -> GateRecord:
        async with self.access.transaction(current, write=True) as tx:
            require_manager(tx)
            row = await tx.session.scalar(
                select(GateRow).where(
                    GateRow.institution_id == tx.principal.institution_id,
                    GateRow.command_id == body.command_id,
                )
            )
            if row is not None and row.payload_sha256 != digest(body):
                raise conflict()
            if row is None:
                count = await tx.session.scalar(
                    select(func.count())
                    .select_from(GateRow)
                    .where(
                        GateRow.institution_id == tx.principal.institution_id,
                    )
                )
                if (count or 0) >= 100:
                    raise ApiError(
                        "MODEL_QUOTA_EXCEEDED", "Local evaluation-policy quota reached", 409
                    )
                row = GateRow(
                    institution_id=tx.principal.institution_id,
                    task=body.task,
                    policy=body.model_dump(mode="json"),
                    command_id=body.command_id,
                    payload_sha256=digest(body),
                    created_by=tx.principal.id,
                )
                tx.session.add(row)
                await tx.session.flush()
            await record_analysis_audit(tx, "analysis.gate", row.id, request_id)
            return GateRecord(id=row.id, policy=body, created_at=row.created_at)

    def trusted(self, body: SubmitReport) -> None:
        if self.key is None:
            raise ApiError(
                "MODEL_ATTESTATION_NOT_CONFIGURED", "Operator attestations are disabled", 503
            )
        if not hmac.compare_digest(report_signature(self.key, body.report), body.signature):
            raise ApiError("MODEL_ATTESTATION_INVALID", "Operator attestation is invalid", 403)

    async def report(self, current: UserSession, body: SubmitReport, request_id: UUID) -> UUID:
        async with self.access.transaction(current, write=True) as tx:
            require_manager(tx)
            self.trusted(body)
            report = body.report
            if report.institution_id != tx.principal.institution_id:
                raise ApiError("AUTHORIZATION_DENIED", "Attestation tenant does not match", 403)
            row = await self.model(tx, report.model_revision)
            manifest = ModelManifest.model_validate(row.manifest)
            if (
                report.manifest_sha256 != row.manifest_sha256
                or report.artifact_sha256 != manifest.artifact_sha256
            ):
                raise ApiError(
                    "MODEL_ATTESTATION_BINDING_INVALID", "Attestation bindings do not match", 409
                )
            previous = await tx.session.get(ReportRow, report.id)
            if previous is not None:
                if previous.payload_sha256 != digest(body):
                    raise conflict()
                await record_analysis_audit(tx, "analysis.report", row.id, request_id)
                return previous.id
            if not now() - timedelta(minutes=5) <= report.issued_at <= now() + timedelta(seconds=5):
                raise ApiError("MODEL_ATTESTATION_EXPIRED", "Operator attestation is stale", 409)
            if isinstance(report, ValidationReport):
                if report.quarantine_id != row.quarantine_id or report.format != manifest.format:
                    raise ApiError(
                        "MODEL_ATTESTATION_BINDING_INVALID",
                        "Validation binding does not match",
                        409,
                    )
            else:
                gate = await tx.session.scalar(
                    select(GateRow).where(
                        GateRow.institution_id == row.institution_id,
                        GateRow.id == report.gate_id,
                    )
                )
                if (
                    gate is None
                    or gate.task != row.task
                    or report.run_started_at < gate.created_at
                    or report.config_sha256 != manifest.config_sha256
                    or report.heldout_dataset_sha256 == manifest.dataset_manifest_sha256
                ):
                    raise ApiError(
                        "MODEL_EVALUATION_INVALID", "Evaluation provenance does not match", 409
                    )
            count = await tx.session.scalar(
                select(func.count())
                .select_from(ReportRow)
                .where(
                    ReportRow.institution_id == row.institution_id,
                    ReportRow.model_revision == row.id,
                )
            )
            if (count or 0) >= 20:
                raise ApiError("MODEL_QUOTA_EXCEEDED", "Local model attestation quota reached", 409)
            tx.session.add(
                ReportRow(
                    id=report.id,
                    institution_id=row.institution_id,
                    model_revision=row.id,
                    kind=report.kind,
                    report=report.model_dump(mode="json"),
                    signature=body.signature,
                    payload_sha256=digest(body),
                    created_by=tx.principal.id,
                )
            )
            await record_analysis_audit(tx, "analysis.report", row.id, request_id)
            return report.id

    async def approve_reports(
        self, tx: AuthorizationTransaction, model: ModelRow, body: GovernanceCommand
    ) -> None:
        if body.validation_report_id is None or body.evaluation_report_id is None:
            raise ApiError(
                "MODEL_ACCEPTANCE_GATES_MISSING",
                "Validation and independent evaluation are required",
                409,
            )
        validation = await tx.session.get(ReportRow, body.validation_report_id)
        evaluation = await tx.session.get(ReportRow, body.evaluation_report_id)
        if (
            validation is None
            or evaluation is None
            or validation.model_revision != model.id
            or evaluation.model_revision != model.id
            or validation.kind != "STRUCTURAL_VALIDATION"
            or evaluation.kind != "INDEPENDENT_EVALUATION"
        ):
            raise ApiError(
                "MODEL_ACCEPTANCE_GATES_MISSING", "Required model reports are unavailable", 409
            )
        v = ValidationReport.model_validate(validation.report)
        e = EvaluationReport.model_validate(evaluation.report)
        self.trusted(SubmitReport(report=v, signature=validation.signature))
        self.trusted(SubmitReport(report=e, signature=evaluation.signature))
        if tx.principal.id in {model.created_by, validation.created_by, evaluation.created_by}:
            raise ApiError(
                "MODEL_INDEPENDENT_APPROVER_REQUIRED",
                "A different university administrator must approve",
                409,
            )
        gate = await tx.session.get(GateRow, e.gate_id)
        if gate is None:
            raise ApiError(
                "MODEL_ACCEPTANCE_GATES_MISSING", "Evaluation policy is unavailable", 409
            )
        policy = EvaluationPolicy.model_validate(gate.policy)
        if (
            self.key is None
            or not qualified_reports(model, validation, evaluation, gate, self.key)
            or body.approval_basis_sha256 != policy.approval_basis_sha256
            or e.rights_evidence_sha256 != policy.rights_review_sha256
            or e.sample_count < policy.minimum_samples
        ) or any(
            item.metric not in e.metrics
            or (
                e.metrics[item.metric] < item.threshold
                if item.comparison == "gte"
                else e.metrics[item.metric] > item.threshold
            )
            for item in policy.requirements
        ):
            raise ApiError(
                "MODEL_EVALUATION_GATE_FAILED",
                "Independent task evaluation did not meet policy",
                409,
            )

    async def decide(
        self,
        current: UserSession,
        model_id: UUID,
        action: Literal["APPROVE", "REVOKE"],
        body: GovernanceCommand,
        request_id: UUID,
    ) -> GovernanceRecord:
        async with self.access.transaction(current, write=True) as tx:
            require_manager(tx)
            row = await self.model(tx, model_id)
            previous = await tx.session.scalar(
                select(DecisionRow).where(
                    DecisionRow.institution_id == row.institution_id,
                    DecisionRow.command_id == body.command_id,
                )
            )
            payload = hashlib.sha256((action + str(model_id) + digest(body)).encode()).hexdigest()
            if previous is not None:
                if previous.payload_sha256 != payload:
                    raise conflict()
                return self.decision_dto(previous)
            latest = await latest_decision(tx, row.id)
            if (latest.id if latest else None) != body.expected_decision_id:
                raise conflict()
            if action == "APPROVE":
                await self.approve_reports(tx, row, body)
            elif latest is None or latest.action != "APPROVE":
                raise ApiError("MODEL_NOT_ACCEPTED", "Only an accepted model can be revoked", 409)
            decision = DecisionRow(
                institution_id=row.institution_id,
                model_revision=row.id,
                action=action,
                generation=(latest.generation if latest else 0) + 1,
                validation_report_id=body.validation_report_id if action == "APPROVE" else None,
                evaluation_report_id=body.evaluation_report_id if action == "APPROVE" else None,
                approval_basis_sha256=body.approval_basis_sha256,
                command_id=body.command_id,
                payload_sha256=payload,
                created_by=tx.principal.id,
            )
            tx.session.add(decision)
            await tx.session.flush()
            await record_analysis_audit(
                tx,
                "analysis.approve" if action == "APPROVE" else "analysis.revoke",
                row.id,
                request_id,
            )
            return self.decision_dto(decision)

    @staticmethod
    def decision_dto(row: DecisionRow) -> GovernanceRecord:
        return GovernanceRecord(
            id=row.id,
            model_revision=row.model_revision,
            action=cast(Literal["APPROVE", "REVOKE"], row.action),
            actor_id=row.created_by,
            created_at=row.created_at,
        )

    async def deploy(
        self,
        current: UserSession,
        task: Task,
        action: Literal["PROMOTE", "ROLLBACK"],
        body: DeploymentCommand,
        request_id: UUID,
    ) -> ActiveModel:
        async with self.access.transaction(current, write=True) as tx:
            require_manager(tx)
            row = await self.model(tx, body.model_revision)
            decision = await latest_decision(tx, row.id)
            if row.task != task or decision is None or decision.action != "APPROVE":
                raise ApiError(
                    "MODEL_NOT_ACCEPTED", "A currently accepted task revision is required", 409
                )
            payload = hashlib.sha256((action + task + digest(body)).encode()).hexdigest()
            previous = await tx.session.scalar(
                select(DeploymentRow).where(
                    DeploymentRow.institution_id == row.institution_id,
                    DeploymentRow.command_id == body.command_id,
                )
            )
            binding = await tx.session.get(BindingRow, (row.institution_id, task))
            if previous is not None:
                if previous.payload_sha256 != payload:
                    raise conflict()
                return ActiveModel(
                    task=task,
                    model_revision=previous.model_revision,
                    revision=previous.revision,
                    analysis_status="ACCEPTED_METADATA_RUNTIME_UNVERIFIED",
                )
            if body.expected_revision != (binding.revision if binding else 0):
                raise conflict()
            if action == "ROLLBACK":
                existed = await tx.session.scalar(
                    select(DeploymentRow.id)
                    .where(
                        DeploymentRow.institution_id == row.institution_id,
                        DeploymentRow.task == task,
                        DeploymentRow.model_revision == row.id,
                    )
                    .limit(1)
                )
                if existed is None or binding is None or binding.model_revision == row.id:
                    raise ApiError(
                        "MODEL_ROLLBACK_INVALID",
                        "Rollback requires a previously active different revision",
                        409,
                    )
            generation = (binding.revision if binding else 0) + 1
            if binding:
                binding.model_revision, binding.revision = row.id, generation
            else:
                tx.session.add(
                    BindingRow(
                        institution_id=row.institution_id,
                        task=task,
                        model_revision=row.id,
                        revision=generation,
                    )
                )
            tx.session.add(
                DeploymentRow(
                    institution_id=row.institution_id,
                    task=task,
                    model_revision=row.id,
                    revision=generation,
                    action=action,
                    command_id=body.command_id,
                    payload_sha256=payload,
                    created_by=tx.principal.id,
                )
            )
            await record_analysis_audit(
                tx,
                "analysis.promote" if action == "PROMOTE" else "analysis.rollback",
                row.id,
                request_id,
            )
            return ActiveModel(
                task=task,
                model_revision=row.id,
                revision=generation,
                analysis_status="ACCEPTED_METADATA_RUNTIME_UNVERIFIED",
            )

    async def active(self, current: UserSession, task: Task, request_id: UUID) -> ActiveModel:
        async with self.access.transaction(current) as tx:
            require_manager(tx)
            row = await tx.session.get(BindingRow, (tx.principal.institution_id, task))
            decision = await latest_decision(tx, row.model_revision) if row else None
            accepted = row is not None and decision is not None and decision.action == "APPROVE"
            await record_analysis_audit(
                tx, "analysis.read", tx.principal.institution_id, request_id
            )
            return ActiveModel(
                task=task,
                model_revision=row.model_revision if row and accepted else None,
                revision=row.revision if row else 0,
                analysis_status="ACCEPTED_METADATA_RUNTIME_UNVERIFIED"
                if accepted
                else "AI_CONTRACT_ONLY",
            )


class SQLAcceptedModelCatalog:
    """Private read port; invoke only after authenticated, current scope admission."""

    def __init__(self, engine: AsyncEngine, key: SecretStr | None = None):
        self.sessions = async_sessionmaker(engine)
        self.key = key

    async def accepted_revision(self, work: AnalysisRequest) -> UUID | None:
        return await self.accepted_model_revision(
            work.institution_id, work.task, work.model_revision
        )

    async def accepted_model_revision(
        self, institution_id: UUID, task: Task, model_revision: UUID | None = None
    ) -> UUID | None:
        selected = await self.accepted_model_selection(institution_id, task, model_revision)
        return selected.model_revision if selected else None

    async def accepted_model_selection(
        self, institution_id: UUID, task: Task, model_revision: UUID | None = None
    ) -> AcceptedModelSelection | None:
        if self.key is None:
            return None
        async with self.sessions() as session, session.begin():
            await session.execute(
                text("SELECT set_config('np.institution_id', :tenant, true)"),
                {"tenant": str(institution_id)},
            )
            binding = await session.get(BindingRow, (institution_id, task))
            if binding is None or (
                model_revision is not None and binding.model_revision != model_revision
            ):
                return None
            decision = await session.scalar(
                select(DecisionRow)
                .where(
                    DecisionRow.institution_id == institution_id,
                    DecisionRow.model_revision == binding.model_revision,
                )
                .order_by(DecisionRow.generation.desc())
                .limit(1)
            )
            if decision is None or decision.action != "APPROVE":
                return None
            model = await session.get(ModelRow, binding.model_revision)
            validation = await session.get(ReportRow, decision.validation_report_id)
            evaluation = await session.get(ReportRow, decision.evaluation_report_id)
            if model is None or validation is None or evaluation is None:
                return None
            try:
                evaluation_data = EvaluationReport.model_validate(evaluation.report)
            except ValidationError:
                return None
            gate = await session.get(GateRow, evaluation_data.gate_id)
            if (
                gate is None
                or model.task != task
                or decision.created_by
                in {model.created_by, validation.created_by, evaluation.created_by}
                or decision.approval_basis_sha256
                != EvaluationPolicy.model_validate(gate.policy).approval_basis_sha256
                or not qualified_reports(model, validation, evaluation, gate, self.key)
            ):
                return None
            return AcceptedModelSelection(
                model_revision=binding.model_revision,
                approval_basis_sha256=decision.approval_basis_sha256,
            )
