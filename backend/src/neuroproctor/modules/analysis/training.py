"""Reproducible training metadata; this module never loads or trains a model."""

import hashlib
import json
from pathlib import Path, PurePosixPath
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)

from neuroproctor.modules.analysis.contracts import Digest, Task

Token = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")]
Split = Literal["train", "validation", "test"]


class TrainingMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class EvaluationGates(TrainingMetadata):
    """Predeclared targets, never observed metrics or automatic model acceptance."""

    accuracy: float = Field(strict=True, ge=0.9, le=1)
    precision: float = Field(strict=True, ge=0.9, le=1)
    recall: float = Field(strict=True, ge=0.9, le=1)
    f1: float = Field(strict=True, ge=0.9, le=1)
    independent_video_required: Literal[True] = True
    task_evaluation_plan_sha256: Digest


class TrainingConfig(TrainingMetadata):
    schema_version: Literal["1"]
    task: Task
    architecture: Token
    labels: tuple[Token, ...] = Field(min_length=1, max_length=256)
    seed: int = Field(strict=True, ge=0, le=2_147_483_647)
    initialization: Literal["random", "licensed_pretrained"]
    pretrained_manifest_sha256: Digest | None = None
    device: Literal["cpu", "cuda"]
    gpu_memory_budget_mib: int = Field(strict=True, ge=0, le=4096)
    batch_size: int = Field(strict=True, ge=1, le=8)
    gradient_accumulation: int = Field(strict=True, ge=1, le=16)
    image_size: int = Field(strict=True, ge=128, le=640, multiple_of=32)
    epochs: int = Field(strict=True, ge=1, le=200)
    max_steps: int = Field(strict=True, ge=1, le=100_000)
    max_wall_seconds: int = Field(strict=True, ge=1, le=3600)
    early_stopping_patience: int = Field(strict=True, ge=1, le=20)
    augmentation_split: Literal["train"] = "train"
    tuning_split: Literal["validation"] = "validation"
    final_evaluation_split: Literal["test"] = "test"
    gates: EvaluationGates

    @model_validator(mode="after")
    def coherent_config(self) -> Self:
        if len(set(self.labels)) != len(self.labels):
            raise ValueError("Training labels must be unique")
        if (self.initialization == "licensed_pretrained") != (
            self.pretrained_manifest_sha256 is not None
        ):
            raise ValueError("Pretrained initialization requires its licensed manifest binding")
        if (self.device == "cpu" and self.gpu_memory_budget_mib != 0) or (
            self.device == "cuda" and self.gpu_memory_budget_mib < 256
        ):
            raise ValueError("GPU budget must match the selected device")
        return self


class DatasetProvenance(TrainingMetadata):
    id: Token
    source_url: HttpUrl
    license_expression: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9 .()+-]+$")
    rights_evidence_sha256: Digest
    acquisition_record_sha256: Digest

    @field_validator("source_url")
    @classmethod
    def public_https_source(cls, value: HttpUrl) -> HttpUrl:
        if value.scheme != "https" or value.username or value.password:
            raise ValueError("Provenance URLs require HTTPS and must not contain credentials")
        return value


class DatasetSample(TrainingMetadata):
    id: Token
    provenance_id: Token
    source_id: Token
    session_id: Token
    subject_id: Token
    split: Split
    relative_path: str = Field(min_length=1, max_length=240)
    bytes: int = Field(strict=True, ge=1, le=33_554_432)
    sha256: Digest
    annotation_path: str = Field(min_length=1, max_length=240)
    annotation_bytes: int = Field(strict=True, ge=1, le=2_097_152)
    annotation_sha256: Digest

    @field_validator("relative_path", "annotation_path")
    @classmethod
    def safe_relative_path(cls, value: str) -> str:
        parts = value.split("/")
        if (
            PurePosixPath(value).is_absolute()
            or any(part in {"", ".", ".."} for part in parts)
            or any(c in value for c in ("\\", ":", "\x00"))
        ):
            raise ValueError("Dataset paths must be canonical relative POSIX paths")
        return value


class DatasetManifest(TrainingMetadata):
    schema_version: Literal["1"]
    dataset_id: UUID
    revision: int = Field(strict=True, ge=1)
    task: Task
    labels: tuple[Token, ...] = Field(min_length=1, max_length=256)
    provenance: tuple[DatasetProvenance, ...] = Field(min_length=1, max_length=128)
    label_audit_sha256: Digest
    samples: tuple[DatasetSample, ...] = Field(min_length=3, max_length=10_000)

    @model_validator(mode="after")
    def isolated_splits(self) -> Self:
        provenance_ids = {item.id for item in self.provenance}
        if len(provenance_ids) != len(self.provenance):
            raise ValueError("Duplicate provenance ID")
        if len(set(self.labels)) != len(self.labels):
            raise ValueError("Dataset labels must be unique")
        if {sample.split for sample in self.samples} != {"train", "validation", "test"}:
            raise ValueError("Train, validation and independent test splits are required")
        ids: set[str] = set()
        digests: set[str] = set()
        paths: set[str] = set()
        groups: dict[tuple[str, str], Split] = {}
        for sample in self.samples:
            if sample.provenance_id not in provenance_ids:
                raise ValueError("Sample references unknown provenance")
            if sample.id in ids or sample.sha256 in digests:
                raise ValueError("Duplicate sample ID or content digest")
            ids.add(sample.id)
            digests.add(sample.sha256)
            for path in (sample.relative_path, sample.annotation_path):
                # Also reject case-only aliases on Windows training workspaces.
                if path.casefold() in paths:
                    raise ValueError("Dataset file paths must be unique")
                paths.add(path.casefold())
            for kind, group in (
                ("source", sample.source_id),
                ("session", sample.session_id),
                ("subject", sample.subject_id),
            ):
                key = (kind, group)
                if key in groups and groups[key] != sample.split:
                    raise ValueError(f"{kind} group leaks between dataset splits")
                groups[key] = sample.split
        return self


def metadata_sha256(value: TrainingMetadata) -> str:
    """Hash the exact canonical v1 semantic metadata, independent of JSON spacing."""
    payload = json.dumps(
        value.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def validate_training_inputs(config: TrainingConfig, dataset: DatasetManifest) -> None:
    if config.task != dataset.task or config.labels != dataset.labels:
        raise ValueError("Config and dataset task/label ordering must match exactly")


class CheckpointManifest(TrainingMetadata):
    """Safe-file references only; no pickle, checkpoint loading or execution occurs."""

    schema_version: Literal["1"]
    run_id: UUID
    config_sha256: Digest
    dataset_manifest_sha256: Digest
    framework: Literal["pytorch"]
    framework_version: str = Field(min_length=1, max_length=80, pattern=r"^[0-9A-Za-z.+_-]+$")
    format: Literal["safetensors-json"]
    weights_sha256: Digest
    optimizer_tensors_sha256: Digest
    optimizer_metadata_sha256: Digest
    rng_state_sha256: Digest
    completed_epochs: int = Field(strict=True, ge=0, le=200)
    completed_steps: int = Field(strict=True, ge=0, le=100_000)
    elapsed_wall_seconds: int = Field(strict=True, ge=0, le=3600)


def validate_resume(
    config: TrainingConfig,
    dataset: DatasetManifest,
    checkpoint: CheckpointManifest,
    *,
    framework_version: str,
) -> None:
    validate_training_inputs(config, dataset)
    if (
        checkpoint.config_sha256 != metadata_sha256(config)
        or checkpoint.dataset_manifest_sha256 != metadata_sha256(dataset)
        or checkpoint.framework_version != framework_version
    ):
        raise ValueError("Checkpoint is incompatible with config, data or framework")
    if (
        checkpoint.completed_epochs >= config.epochs
        or checkpoint.completed_steps >= config.max_steps
        or checkpoint.elapsed_wall_seconds >= config.max_wall_seconds
    ):
        raise ValueError("Checkpoint has exhausted the original run budget")


class ExperimentRecord(TrainingMetadata):
    """Bounded audit metadata, separate from independent model evaluation/acceptance."""

    schema_version: Literal["1"]
    run_id: UUID
    created_at: AwareDatetime
    state: Literal["PREPARED", "RUNNING", "INTERRUPTED", "COMPLETED", "FAILED"]
    config_sha256: Digest
    dataset_manifest_sha256: Digest
    environment_sha256: Digest
    checkpoint_manifest_sha256: Digest | None = None
    evaluation_report_sha256: Digest | None = None
    failure_code: Token | None = None
    model_acceptance: Literal["NOT_EVALUATED"] = "NOT_EVALUATED"

    @model_validator(mode="after")
    def coherent_failure(self) -> Self:
        if (self.state == "FAILED") != (self.failure_code is not None):
            raise ValueError("Only failed experiments must record a bounded failure code")
        return self


def verify_dataset_bytes(
    root: Path, manifest: DatasetManifest, *, max_bytes: int = 268_435_456
) -> int:
    """Check bounded local media/annotation bytes, never decode or acquire data.

    Rights, labels, perceptual near-duplicates and recording authenticity still require
    independent review. Run only against an operator-owned, non-concurrently modified root.
    """
    if not 1 <= max_bytes <= 268_435_456:
        raise ValueError("Dataset verification budget must be at most 256 MiB")
    total = sum(sample.bytes + sample.annotation_bytes for sample in manifest.samples)
    if total > max_bytes:
        raise ValueError("Declared dataset exceeds the verification byte budget")
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Dataset root must be an existing non-symlink directory")
    resolved_root = root.resolve()
    for sample in manifest.samples:
        for relative_path, expected_bytes, expected_hash in (
            (sample.relative_path, sample.bytes, sample.sha256),
            (sample.annotation_path, sample.annotation_bytes, sample.annotation_sha256),
        ):
            path = resolved_root
            for part in PurePosixPath(relative_path).parts:
                path = path / part
                if path.is_symlink():
                    raise ValueError("Dataset symlinks are not supported")
            if not path.resolve().is_relative_to(resolved_root) or not path.is_file():
                raise ValueError("Dataset file is missing or outside the configured root")
            if path.stat().st_size != expected_bytes:
                raise ValueError("Dataset file size does not match its manifest")
            digest = hashlib.sha256()
            remaining = expected_bytes
            with path.open("rb") as stream:
                while remaining:
                    chunk = stream.read(min(1_048_576, remaining))
                    if not chunk:
                        raise ValueError("Dataset file was truncated during verification")
                    digest.update(chunk)
                    remaining -= len(chunk)
                if stream.read(1):
                    raise ValueError("Dataset file grew during verification")
            if digest.hexdigest() != expected_hash:
                raise ValueError("Dataset content does not match its manifest")
    return total
