"""Registry metadata and operator attestations. Model bytes never enter this API."""

from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Literal, Protocol, Self
from uuid import UUID

from pydantic import AwareDatetime, Field, FiniteFloat, model_validator

from neuroproctor.modules.analysis.contracts import Contract, Digest, ModelManifest, Task

REQUIRED_METRICS: dict[str, set[str]] = {
    "person_objects": {"map50", "precision", "recall"},
    "face_verification": {"far", "frr"},
    "presentation_attack": {"apcer", "bpcer"},
    "pose": {"pck"},
}


class RegisterModel(Contract):
    command_id: UUID
    quarantine_id: UUID
    manifest: ModelManifest


class MetricGate(Contract):
    metric: str = Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")
    comparison: Literal["gte", "lte"]
    threshold: FiniteFloat = Field(ge=0, le=1)


class EvaluationPolicy(Contract):
    command_id: UUID
    task: Task
    requirements: tuple[MetricGate, ...] = Field(min_length=1, max_length=16)
    minimum_samples: int = Field(strict=True, ge=1, le=10_000_000)
    rights_review_sha256: Digest
    approval_basis_sha256: Digest

    @model_validator(mode="after")
    def complete_metrics(self) -> Self:
        names = [item.metric for item in self.requirements]
        if len(set(names)) != len(names) or not REQUIRED_METRICS[self.task] <= set(names):
            raise ValueError("Task metrics must be complete and unique")
        return self


class ReportBase(Contract):
    schema_version: Literal["1"]
    id: UUID
    institution_id: UUID
    model_revision: UUID
    manifest_sha256: Digest
    artifact_sha256: Digest
    issued_at: AwareDatetime


class ValidationReport(ReportBase):
    kind: Literal["STRUCTURAL_VALIDATION"]
    quarantine_id: UUID
    validator_version: Literal["safe-structure.v1"]
    format: Literal["safetensors"]
    structural_receipt_sha256: Digest


class EvaluationReport(ReportBase):
    kind: Literal["INDEPENDENT_EVALUATION"]
    gate_id: UUID
    run_id: UUID
    run_started_at: AwareDatetime
    run_completed_at: AwareDatetime
    config_sha256: Digest
    heldout_dataset_sha256: Digest
    split_audit_sha256: Digest
    rights_evidence_sha256: Digest
    evaluation_artifact_sha256: Digest
    sample_count: int = Field(strict=True, ge=1, le=10_000_000)
    metrics: dict[str, FiniteFloat] = Field(min_length=1, max_length=16)

    @model_validator(mode="after")
    def coherent_run(self) -> Self:
        if not self.run_started_at <= self.run_completed_at <= self.issued_at:
            raise ValueError("Evaluation run timestamps are inconsistent")
        if any(not 0 <= value <= 1 for value in self.metrics.values()):
            raise ValueError("Task metrics must be finite proportions")
        return self


AttestedReport = Annotated[ValidationReport | EvaluationReport, Field(discriminator="kind")]


class SubmitReport(Contract):
    report: AttestedReport
    signature: Digest


class ModelRecord(Contract):
    id: UUID
    institution_id: UUID
    quarantine_id: UUID
    manifest: ModelManifest
    manifest_sha256: Digest
    created_by: UUID
    created_at: datetime
    status: Literal["QUARANTINED", "AI_MODEL_ACCEPTED", "REVOKED"]


class GateRecord(Contract):
    id: UUID
    policy: EvaluationPolicy
    created_at: datetime


class GovernanceCommand(Contract):
    command_id: UUID
    expected_decision_id: UUID | None = None
    validation_report_id: UUID | None = None
    evaluation_report_id: UUID | None = None
    approval_basis_sha256: Digest


class GovernanceRecord(Contract):
    id: UUID
    model_revision: UUID
    action: Literal["APPROVE", "REVOKE"]
    actor_id: UUID
    created_at: datetime


class DeploymentCommand(Contract):
    command_id: UUID
    model_revision: UUID
    expected_revision: int = Field(strict=True, ge=0)


class ActiveModel(Contract):
    task: Task
    model_revision: UUID | None
    revision: int
    analysis_status: Literal["AI_CONTRACT_ONLY", "ACCEPTED_METADATA_RUNTIME_UNVERIFIED"]


@dataclass(frozen=True)
class AcceptedModelSelection:
    model_revision: UUID
    approval_basis_sha256: str


class AcceptedModelCatalog(Protocol):
    async def accepted_model_revision(
        self, institution_id: UUID, task: Task, model_revision: UUID | None = None
    ) -> UUID | None: ...

    async def accepted_model_selection(
        self, institution_id: UUID, task: Task, model_revision: UUID | None = None
    ) -> AcceptedModelSelection | None: ...

