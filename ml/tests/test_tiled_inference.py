import json
import math
from pathlib import Path

import pytest

from phone_training.cpu_tiled_probe import validate_policy
from phone_training.tiled_inference import crop_windows, merge_predictions, remap_predictions


def test_probe_refuses_training_gpu_test_access_or_larger_work_limits():
    policy = json.loads(
        (Path(__file__).parents[1] / "configs/phone-tiled-cpu-probe-v1.json").read_text()
    )
    validate_policy(policy)
    for field, value in (
        ("gpu_use", True),
        ("test_access", True),
        ("training_runs", 1),
        ("maximum_wall_seconds", 241),
        ("maximum_forward_passes", 249),
        ("maximum_output_bytes", 64 * 1024**2 + 1),
    ):
        with pytest.raises(ValueError):
            validate_policy({**policy, field: value})


def test_non_square_odd_image_coverage_and_coordinate_mapping():
    windows = crop_windows(101, 63)
    assert len(set(windows)) == 4
    assert windows[0][:2] == (0, 0) and windows[-1][2:] == (101, 63)
    assert all(
        any(x1 <= x < x2 and y1 <= y < y2 for x1, y1, x2, y2 in windows)
        for x in range(101)
        for y in range(63)
    )
    assert windows[0][2] > windows[1][0] and windows[0][3] > windows[2][1]
    mapped = remap_predictions([[1, 2, 11, 12], [-1, 0, 100, 100]], [0.9, 0.8], windows[-1])
    x, y, right, bottom = windows[-1]
    assert mapped == [
        {"box": [x + 1, y + 2, x + 11, y + 12], "score": 0.9},
        {"box": [x, y, right, bottom], "score": 0.8},
    ]


def test_cross_crop_duplicate_suppression_preserves_distinct_objects_and_score_order():
    # Same source object appears at different crop-relative coordinates.
    a = remap_predictions([[50, 40, 70, 60]], [0.7], (0, 0, 100, 100))
    b = remap_predictions([[10, 10, 30, 30], [50, 40, 60, 50]], [0.9, 0.8], (40, 30, 140, 130))
    assert merge_predictions(a + b) == [b[0], b[1]]
    assert merge_predictions([]) == []
    assert merge_predictions(a + b, maximum=1) == [b[0]]


def test_malformed_outputs_and_unbounded_work_are_rejected():
    for dimensions in ((0, 10), (9.0, 10), (True, 10)):
        with pytest.raises(ValueError):
            crop_windows(*dimensions)
    for boxes, scores in (
        ([[0, 0, 2, 2]], []),
        ([[0, 0, math.nan, 2]], [0.9]),
        ([[2, 0, 1, 2]], [0.9]),
        ([[0, 0, 2, 2]], [1.1]),
    ):
        with pytest.raises(ValueError):
            remap_predictions(boxes, scores, (0, 0, 10, 10))
    for candidates, kwargs in (
        ([{"box": [0, 0, 1, 1], "score": 0.5}] * 1501, {}),
        ([], {"overlap": math.nan}),
        ([], {"maximum": 301}),
        ([{"box": [0, 0, 1, 1], "score": math.inf}], {}),
    ):
        with pytest.raises(ValueError):
            merge_predictions(candidates, **kwargs)
