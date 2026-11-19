import json
from pathlib import Path

import pytest

from phone_training.checkpoint import save
from phone_training.convergence_audit import audit
from phone_training.data import digest
from phone_training.execution_budget import authorize
from phone_training.pilot import validate_config


def extended_config():
    base = json.loads((Path(__file__).parents[1] / "configs/phone-small-data-v1.json").read_text())
    return {
        **base,
        "execution_profile": "convergence_v1",
        "epochs": 20,
        "max_steps": 1200,
        "checkpoint_every_steps": 200,
        "early_stopping_patience": 4,
    }


def test_longer_execution_requires_named_profile_and_preserves_legacy_limits():
    config = extended_config()
    validate_config(config)
    for changed in (
        {"execution_profile": "pilot_v1"},
        {"execution_profile": None},
        {"epochs": 21},
        {"max_steps": 1201},
        {"gpu_memory_budget_mib": 2049},
        {"max_wall_seconds": 601},
        {"anchor_profile": "small_first_v1"},
        {"checkpoint_every_steps": 25},
    ):
        with pytest.raises(ValueError):
            validate_config({**config, **changed})


def test_budget_binds_exact_inputs_and_one_run_and_refuses_changes_without_side_effects(tmp_path):
    config = extended_config()
    config_path, dataset, weights = [tmp_path / n for n in ("config.json", "data.json", "weights")]
    config_path.write_text(json.dumps(config))
    dataset.write_text("synthetic authorization fixture, not training data")
    weights.write_bytes(b"synthetic authorization fixture, not model weights")
    run, budget_path = tmp_path / "run", tmp_path / "budget.json"
    budget = {
        "approval_status": "APPROVED",
        "approval_evidence": "Synthetic unit-test authorization, not a real approval",
        "purpose": "ONE_DEFAULT_ANCHOR_CONVERGENCE_RUN",
        "maximum_training_runs": 1,
        "additional_download_bytes": 0,
        "additional_disk_budget_bytes": 1024**3,
        "maximum_optimizer_steps": 1200,
        "maximum_epochs": 20,
        "maximum_gpu_wall_seconds": 600,
        "gpu_allocation_cap_mib": 2048,
        "run_directory": str(run),
        "config_sha256": digest(config_path),
        "dataset_sha256": digest(dataset),
        "pretrained_weights_sha256": digest(weights),
    }
    kwargs = dict(
        budget_path=budget_path,
        config_path=config_path,
        dataset_path=dataset,
        weights_path=weights,
        run_path=run,
    )
    budget_path.write_text(json.dumps(budget))
    assert authorize(config, **kwargs) == budget
    with pytest.raises(ValueError, match="separately approved"):
        authorize(config, **{**kwargs, "budget_path": None})
    for changed in (
        {"approval_status": "PREPARED_NOT_APPROVED"},
        {"approval_evidence": True},
        {"maximum_training_runs": True},
        {"maximum_training_runs": 2},
        {"additional_download_bytes": 1},
        {"maximum_optimizer_steps": 200},
        {"additional_disk_budget_bytes": 2 * 1024**3},
        {"run_directory": str(tmp_path / "another-run")},
        {"dataset_sha256": "0" * 64},
    ):
        budget_path.write_text(json.dumps({**budget, **changed}))
        with pytest.raises(ValueError):
            authorize(config, **kwargs)
    assert not run.exists() and not (tmp_path / "another-run").exists()


def test_schedule_audit_verifies_actual_saved_scheduler_and_rejects_disagreement(tmp_path):
    # Synthetic checkpoint fixture exercises the real safe checkpoint format, no training.
    (tmp_path / "source").mkdir()
    (tmp_path / "source/training-config.json").write_text(
        json.dumps({"learning_rate": 0.002, "max_steps": 200, "epochs": 3})
    )
    progress = {
        "steps": 177,
        "epoch": 3,
        "history": [{"epoch": i, "loss": 3 - i} for i in range(3)],
        "validation": [
            {"epoch": i, "ap50": 0.2 + i / 10, "box_f1": 0.3, "box_recall": 0.4} for i in range(3)
        ],
    }
    (tmp_path / "report.json").write_text(
        json.dumps(
            {
                "bindings": {"dataset": "synthetic"},
                "stop_reason": "EPOCH_LIMIT",
                "progress": progress,
            }
        )
    )
    scheduler = {"last_epoch": 177, "T_max": 200, "_last_lr": [6.455596917013262e-05]}
    save(tmp_path, {"scheduler": scheduler}, bindings={"dataset": "synthetic"})
    result = audit(tmp_path)
    assert result["best_ap50_at_final_observed_epoch"] is True
    assert result["final_learning_rate_fraction"] == pytest.approx(0.03227798458506631)
    assert result["convergence"] == "NOT_ESTABLISHED"
    save(
        tmp_path, {"scheduler": {**scheduler, "last_epoch": 176}}, bindings={"dataset": "synthetic"}
    )
    with pytest.raises(ValueError, match="does not match"):
        audit(tmp_path)
