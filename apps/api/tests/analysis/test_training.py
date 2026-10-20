import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from pydantic import ValidationError

from neuroproctor.modules.analysis.training import (
    CheckpointManifest,
    DatasetManifest,
    ExperimentRecord,
    TrainingConfig,
    metadata_sha256,
    validate_resume,
    validate_training_inputs,
    verify_dataset_bytes,
)


def config() -> TrainingConfig:
    return TrainingConfig.model_validate(
        {
            "schema_version": "1",
            "task": "person_objects",
            "architecture": "fixture_adapter_not_installed",
            "labels": ["person"],
            "seed": 7,
            "initialization": "random",
            "device": "cpu",
            "gpu_memory_budget_mib": 0,
            "batch_size": 1,
            "gradient_accumulation": 1,
            "image_size": 320,
            "epochs": 2,
            "max_steps": 10,
            "max_wall_seconds": 30,
            "early_stopping_patience": 1,
            "gates": {
                "accuracy": 0.9,
                "precision": 0.9,
                "recall": 0.9,
                "f1": 0.9,
                "task_evaluation_plan_sha256": "e" * 64,
            },
        }
    )


def payloads(index: int) -> tuple[bytes, bytes]:
    return f"synthetic fixture {index}".encode(), f"fixture annotation {index}".encode()


def dataset() -> DatasetManifest:
    samples: list[dict[str, object]] = []
    for index, split in enumerate(("train", "validation", "test")):
        sample, annotation = payloads(index)
        samples.append(
            {
                "id": f"sample-{index}",
                "provenance_id": "software-fixture",
                "source_id": f"source-{index}",
                "session_id": f"session-{index}",
                "subject_id": f"subject-{index}",
                "split": split,
                "relative_path": f"sample-{index}.bin",
                "bytes": len(sample),
                "sha256": hashlib.sha256(sample).hexdigest(),
                "annotation_path": f"annotation-{index}.json",
                "annotation_bytes": len(annotation),
                "annotation_sha256": hashlib.sha256(annotation).hexdigest(),
            }
        )
    return DatasetManifest.model_validate(
        {
            "schema_version": "1",
            "dataset_id": uuid4(),
            "revision": 1,
            "task": "person_objects",
            "labels": ["person"],
            "provenance": [
                {
                    "id": "software-fixture",
                    "source_url": "https://example.invalid/synthetic-fixture",
                    "license_expression": "CC0-1.0",
                    "rights_evidence_sha256": "a" * 64,
                    "acquisition_record_sha256": "b" * 64,
                }
            ],
            "label_audit_sha256": "c" * 64,
            "samples": samples,
        }
    )


def checkpoint(cfg: TrainingConfig, data: DatasetManifest) -> CheckpointManifest:
    return CheckpointManifest(
        schema_version="1",
        run_id=uuid4(),
        config_sha256=metadata_sha256(cfg),
        dataset_manifest_sha256=metadata_sha256(data),
        framework="pytorch",
        framework_version="fixture-1",
        format="safetensors-json",
        weights_sha256="a" * 64,
        optimizer_tensors_sha256="b" * 64,
        optimizer_metadata_sha256="c" * 64,
        rng_state_sha256="d" * 64,
        completed_epochs=0,
        completed_steps=2,
        elapsed_wall_seconds=3,
    )


def test_configs_and_dataset_are_frozen_hash_bound_and_match() -> None:
    cfg, data = config(), dataset()
    validate_training_inputs(cfg, data)
    reordered = json.dumps(json.loads(cfg.model_dump_json()), indent=4, sort_keys=True)
    assert metadata_sha256(cfg) == metadata_sha256(TrainingConfig.model_validate_json(reordered))
    with pytest.raises(ValidationError):
        setattr(cfg, "seed", 8)  # noqa: B010 -- exercise frozen metadata at runtime
    altered = cfg.model_dump()
    altered["seed"] = 8
    assert metadata_sha256(cfg) != metadata_sha256(TrainingConfig.model_validate(altered))
    wrong_task = data.model_dump()
    wrong_task["task"] = "pose"
    with pytest.raises(ValueError, match="task/label"):
        validate_training_inputs(cfg, DatasetManifest.model_validate(wrong_task))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("schema_version", "2"),
        ("unknown_option", True),
        ("batch_size", True),
        ("max_wall_seconds", 3601),
        ("gpu_memory_budget_mib", 4097),
        ("gpu_memory_budget_mib", 256),
        ("image_size", 319),
        ("initialization", "licensed_pretrained"),
        ("augmentation_split", "test"),
        ("tuning_split", "test"),
        ("labels", ["person", "person"]),
    ],
)
def test_invalid_unsafe_or_unbounded_configs_are_rejected(field: str, value: object) -> None:
    item = config().model_dump()
    item[field] = value
    with pytest.raises(ValidationError):
        TrainingConfig.model_validate(item)


@pytest.mark.parametrize(
    "field", ["source_id", "session_id", "subject_id", "sha256", "id", "relative_path"]
)
def test_duplicate_content_and_cross_split_group_leakage_are_rejected(field: str) -> None:
    item: dict[str, Any] = dataset().model_dump()
    item["samples"][1][field] = item["samples"][0][field]
    with pytest.raises(ValidationError):
        DatasetManifest.model_validate(item)


@pytest.mark.parametrize(
    "path", ["../media.bin", "/media.bin", "C:/media.bin", "a//b", "./b", "a\\b", "a\x00b"]
)
def test_unsafe_dataset_paths_are_rejected(path: str) -> None:
    item: dict[str, Any] = dataset().model_dump()
    item["samples"][0]["relative_path"] = path
    with pytest.raises(ValidationError):
        DatasetManifest.model_validate(item)


def test_undeclared_provenance_missing_test_split_and_credential_urls_are_rejected() -> None:
    original = dataset().model_dump()
    changes = (
        ("provenance", "unknown"),
        ("split", "validation"),
        ("url", "https://secret:credential@example.invalid/data"),
    )
    for kind, value in changes:
        item: dict[str, Any] = json.loads(json.dumps(original, default=str))
        if kind == "url":
            item["provenance"][0]["source_url"] = value
        elif kind == "split":
            item["samples"][2]["split"] = value
        else:
            item["samples"][0]["provenance_id"] = value
        with pytest.raises(ValidationError):
            DatasetManifest.model_validate(item)


def test_bounded_local_dataset_verification_checks_actual_bytes_and_annotations(
    tmp_path: Path,
) -> None:
    data = dataset()
    for index, sample in enumerate(data.samples):
        media, annotation = payloads(index)
        (tmp_path / sample.relative_path).write_bytes(media)
        (tmp_path / sample.annotation_path).write_bytes(annotation)
    expected = sum(sample.bytes + sample.annotation_bytes for sample in data.samples)
    assert verify_dataset_bytes(tmp_path, data) == expected
    with pytest.raises(ValueError, match="budget"):
        verify_dataset_bytes(tmp_path, data, max_bytes=1)
    annotation_path = tmp_path / data.samples[0].annotation_path
    annotation_path.write_bytes(b"x" * data.samples[0].annotation_bytes)
    with pytest.raises(ValueError, match="content"):
        verify_dataset_bytes(tmp_path, data)


def test_checkpoint_resume_requires_exact_bindings_and_preserves_original_budget() -> None:
    cfg, data = config(), dataset()
    saved = checkpoint(cfg, data)
    validate_resume(cfg, data, saved, framework_version="fixture-1")
    for field, value in (
        ("config_sha256", "e" * 64),
        ("dataset_manifest_sha256", "f" * 64),
        ("framework_version", "fixture-2"),
        ("completed_epochs", 2),
        ("completed_steps", 10),
        ("elapsed_wall_seconds", 30),
    ):
        altered = saved.model_dump()
        altered[field] = value
        with pytest.raises(ValueError):
            validate_resume(
                cfg,
                data,
                CheckpointManifest.model_validate(altered),
                framework_version="fixture-1",
            )


def test_experiment_metadata_cannot_confer_model_acceptance_or_store_freeform_results() -> None:
    record = ExperimentRecord(
        schema_version="1",
        run_id=uuid4(),
        created_at=datetime.now(UTC),
        state="PREPARED",
        config_sha256="a" * 64,
        dataset_manifest_sha256="b" * 64,
        environment_sha256="c" * 64,
    )
    assert record.model_acceptance == "NOT_EVALUATED"
    altered = record.model_dump()
    altered["model_acceptance"] = "AI_MODEL_ACCEPTED"
    with pytest.raises(ValidationError):
        ExperimentRecord.model_validate(altered)
    altered = record.model_dump()
    altered["state"] = "FAILED"
    with pytest.raises(ValidationError):
        ExperimentRecord.model_validate(altered)


def test_preflight_runs_without_training_downloads_or_claiming_a_smoke_pass(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[4]
    cfg, data = config(), dataset()
    config_path, dataset_path = tmp_path / "config.json", tmp_path / "dataset.json"
    config_path.write_text(cfg.model_dump_json(), encoding="utf-8")
    dataset_path.write_text(data.model_dump_json(), encoding="utf-8")
    for index, sample in enumerate(data.samples):
        media, annotation = payloads(index)
        (tmp_path / sample.relative_path).write_bytes(media)
        (tmp_path / sample.annotation_path).write_bytes(annotation)
    result = subprocess.run(  # noqa: S603 -- owned read-only CLI, no shell
        [
            sys.executable,
            str(root / "scripts" / "ml_preflight.py"),
            "--disk-root",
            str(tmp_path),
            "--config",
            str(config_path),
            "--dataset",
            str(dataset_path),
            "--data-root",
            str(tmp_path),
        ],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert result.returncode == 2, result.stderr
    report = json.loads(result.stdout)
    assert report["training_readiness"] in {"BLOCKED_FRAMEWORK_ABSENT", "RUNTIME_NOT_PROBED"}
    assert report["training_smoke"] == "NOT_RUN"
    assert report["model_runtime"] == "NOT_CONFIGURED"
    assert report["registry_acceptance"] == "NOT_CHECKED"
    assert report["downloads_performed"] is False and report["training_performed"] is False
    assert report["disk_free_bytes"] > 0
    assert report["input_metadata"]["config_sha256"] == metadata_sha256(cfg)
    assert report["input_metadata"]["dataset_manifest_sha256"] == metadata_sha256(data)
    assert report["verified_dataset_bytes"] == sum(
        item.bytes + item.annotation_bytes for item in data.samples
    )
