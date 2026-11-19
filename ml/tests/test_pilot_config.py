import json
from pathlib import Path

import pytest

from phone_training.pilot import validate_config


def test_pilot_enforces_approved_budget_and_keeps_test_sealed():
    config = json.loads((Path(__file__).parents[1] / "configs/phone-pilot.json").read_text())
    validate_config(config)
    for key, value in (
        ("max_steps", 201),
        ("max_wall_seconds", 601),
        ("gpu_memory_budget_mib", 4096),
        ("test_access", True),
        ("batch_size", True),
        ("num_workers", 8),
        ("learning_rate", float("nan")),
        ("iou_threshold", 0),
    ):
        with pytest.raises(ValueError):
            validate_config({**config, key: value})
