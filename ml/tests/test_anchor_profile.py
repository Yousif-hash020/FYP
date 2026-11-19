import json
from pathlib import Path

import pytest
import torch
from torchvision.models.detection import ssdlite320_mobilenet_v3_large

from phone_training.anchor_geometry import coverage
from phone_training.model_factory import (
    DEFAULT_ANCHOR_SCALES,
    SMALL_FIRST_ANCHOR_SCALES,
    build_detector,
)
from phone_training.pilot import validate_config


def config():
    return json.loads((Path(__file__).parents[1] / "configs/phone-small-data-v1.json").read_text())


def test_default_model_is_unchanged_and_custom_profile_keeps_pretrained_head_compatible():
    torch.set_num_threads(2)
    torch.manual_seed(24023)
    reference = ssdlite320_mobilenet_v3_large(weights=None, weights_backbone=None, num_classes=91)
    torch.manual_seed(24023)
    default = build_detector(config())
    torch.manual_seed(24023)
    custom = build_detector({**config(), "anchor_profile": "small_first_v1"})
    assert tuple(default.anchor_generator.scales) == DEFAULT_ANCHOR_SCALES
    assert tuple(custom.anchor_generator.scales) == SMALL_FIRST_ANCHOR_SCALES
    assert custom.anchor_generator.num_anchors_per_location() == [6] * 6
    assert set(reference.state_dict()) == set(default.state_dict()) == set(custom.state_dict())
    for key, tensor in reference.state_dict().items():
        assert torch.equal(default.state_dict()[key], tensor)
        assert torch.equal(custom.state_dict()[key], tensor)
    # Strict loading exercises the same shape contract as loading official COCO weights.
    custom.load_state_dict(reference.state_dict(), strict=True)


def test_unknown_profile_and_unplanned_resolution_are_rejected_before_model_construction():
    for profile in (None, True, [], "typo"):
        with pytest.raises(ValueError, match="anchor profile"):
            validate_config({**config(), "anchor_profile": profile})
    with pytest.raises(ValueError, match="320px"):
        validate_config({**config(), "anchor_profile": "small_first_v1", "image_size": 512})


def test_geometry_measures_overlap_and_refuses_validation_test_and_invalid_boxes():
    records = [{"split": "train", "boxes": [[0.0, 0.0, 0.05, 0.05]]}]
    anchors = torch.tensor([[0.0, 0.0, 16.0, 16.0]])
    result = coverage(records, anchors, image_size=320)
    assert result["small"]["best_anchor_iou_at_least_0_5"] == 1
    assert result["small"]["mean_best_anchor_iou"] == pytest.approx(1.0)
    for split in ("validation", "test"):
        with pytest.raises(ValueError, match="training labels only"):
            coverage([{**records[0], "split": split}], anchors, image_size=320)
    with pytest.raises(ValueError, match="training box"):
        coverage([{"split": "train", "boxes": [[0, 0, float("nan"), 1]]}], anchors, image_size=320)
