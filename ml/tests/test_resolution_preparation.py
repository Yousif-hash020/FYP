import json
from pathlib import Path

import pytest
import torch

from phone_training.data import digest
from phone_training.execution_budget import authorize
from phone_training.metrics import evaluate
from phone_training.model_factory import build_detector
from phone_training.pilot import validate_config
from phone_training.resolution_audit import small_candidates


def config():
    base = json.loads((Path(__file__).parents[1] / "configs/phone-convergence-v1.json").read_text())
    return {
        **base,
        "image_size": 512,
        "execution_profile": "resolution_v1",
        "max_wall_seconds": 1200,
    }


def test_resolution_profile_enables_only_planned_size_and_keeps_old_time_limits():
    c = config()
    validate_config(c)
    for changed in (
        {"image_size": 320},
        {"image_size": 640},
        {"max_wall_seconds": 1201},
        {"execution_profile": "convergence_v1"},
        {"anchor_profile": "small_first_v1"},
    ):
        with pytest.raises(ValueError):
            validate_config({**c, **changed})


def test_512_transform_head_and_synthetic_backward_are_finite_without_optimizer_updates():
    torch.set_num_threads(2)
    torch.manual_seed(24023)
    model = build_detector(config()).train()
    images = [torch.zeros(3, 96, 128), torch.ones(3, 96, 128)]
    targets = [
        {"boxes": torch.tensor([[10.0, 10.0, 30.0, 40.0]]), "labels": torch.tensor([77])},
        {"boxes": torch.empty(0, 4), "labels": torch.empty(0, dtype=torch.int64)},
    ]
    transformed, boxes = model.transform(images, targets)
    assert tuple(transformed.tensors.shape) == (2, 3, 512, 512)
    assert torch.allclose(boxes[0]["boxes"], torch.tensor([[40.0, 160 / 3, 120.0, 640 / 3]]))
    losses = model(images, targets)
    assert set(losses) == {"bbox_regression", "classification"}
    total = sum(losses.values())
    assert torch.isfinite(total) and total.item() > 0
    total.backward()
    grads = [p.grad for p in model.parameters() if p.grad is not None]
    assert grads and all(torch.isfinite(g).all() for g in grads)
    assert any(g.count_nonzero() > 0 for g in grads)
    assert sum(p.numel() for p in model.parameters()) == 3440060


def test_saved_candidate_diagnostic_preserves_area_and_rejects_test_or_changed_truth():
    dataset = {
        "samples": [
            {
                "id": "small",
                "split": "validation",
                "width": 100,
                "height": 100,
                "boxes": [[0, 0, 0.05, 0.05]],
            }
        ]
    }
    rows = [
        {
            "id": "small",
            "boxes": [[0, 0, 5, 5]],
            "predictions": [{"box": [0, 0, 5, 5], "score": 0.3}],
        }
    ]
    saved = {"samples": rows, "metrics": {**evaluate(rows), "epoch": 0}}
    result = small_candidates(dataset, saved)
    assert result["small_ground_truth_boxes"] == 1
    assert result["with_overlapping_candidate_at_score0_25"] == 1
    assert result["with_overlapping_candidate_at_score0_5"] == 0
    assert result["threshold_tuned"] is False
    with pytest.raises(ValueError, match="exactly validation"):
        small_candidates({"samples": [{**dataset["samples"][0], "split": "test"}]}, saved)
    with pytest.raises(ValueError, match="annotations differ"):
        small_candidates(
            {"samples": [{**dataset["samples"][0], "boxes": [[0, 0, 0.1, 0.1]]}]}, saved
        )


def test_resolution_budget_cannot_reuse_a_convergence_approval_or_shorter_time_cap(tmp_path):
    c = config()
    cp, dp, wp, bp = [tmp_path / name for name in ("config", "dataset", "weights", "budget")]
    cp.write_text(json.dumps(c))
    dp.write_text("synthetic authorization fixture, not data")
    wp.write_text("synthetic authorization fixture, not weights")
    budget = {
        "approval_status": "APPROVED",
        "approval_evidence": "Synthetic engineering fixture, not real approval",
        "purpose": "ONE_DEFAULT_ANCHOR_CONVERGENCE_RUN",
        "maximum_training_runs": 1,
        "additional_download_bytes": 0,
        "additional_disk_budget_bytes": 1024**3,
        "maximum_optimizer_steps": 1200,
        "maximum_epochs": 20,
        "maximum_gpu_wall_seconds": 1200,
        "gpu_allocation_cap_mib": 2048,
        "run_directory": str(tmp_path / "run"),
        "config_sha256": digest(cp),
        "dataset_sha256": digest(dp),
        "pretrained_weights_sha256": digest(wp),
    }
    kwargs = dict(
        budget_path=bp,
        config_path=cp,
        dataset_path=dp,
        weights_path=wp,
        run_path=tmp_path / "run",
    )
    bp.write_text(json.dumps(budget))
    with pytest.raises(ValueError, match="envelope"):
        authorize(c, **kwargs)
    budget["purpose"] = "ONE_HIGHER_RESOLUTION_PHONE_RUN"
    bp.write_text(json.dumps(budget))
    assert authorize(c, **kwargs) == budget
    bp.write_text(json.dumps({**budget, "maximum_gpu_wall_seconds": 600}))
    with pytest.raises(ValueError, match="exceeds"):
        authorize(c, **kwargs)
    assert not (tmp_path / "run").exists()
