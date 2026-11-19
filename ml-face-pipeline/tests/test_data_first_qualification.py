"""Independent-coordinate bounds, adaptive negative paths and feature refusals."""

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from diagnose_verification4 import feature  # noqa: E402
from evaluate_openimages4 import boxes_for  # noqa: E402
from qualification4 import need_detail  # noqa: E402


@pytest.mark.parametrize(
    "faces,expected",
    [
        ([], True),
        ([{"confidence": 0.349, "bbox": [0, 0, 100, 100]}], True),
        ([{"confidence": 0.35, "bbox": [0, 0, 31, 50]}], True),
        ([{"confidence": 0.35, "bbox": [0, 0, 32, 50]}], False),
        (
            [
                {"confidence": 0.9, "bbox": [0, 0, 80, 100]},
                {"confidence": 0.1, "bbox": [0, 0, 1, 1]},
            ],
            False,
        ),
    ],
)
def test_conditional_detail_only_uses_prespecified_visible_detections(faces, expected):
    assert need_detail(faces) is expected


def test_official_normalized_coordinates_scale_axes_independently():
    row = dict(XMin=".1", YMin=".2", XMax=".8", YMax=".9")
    np.testing.assert_allclose(boxes_for([row], 1000, 500), [[100, 100, 800, 450]])


@pytest.mark.parametrize(
    "row",
    [
        dict(XMin="nan", YMin=".2", XMax=".8", YMax=".9"),
        dict(XMin=".8", YMin=".2", XMax=".1", YMax=".9"),
    ],
)
def test_invalid_independent_truth_cannot_be_silently_used(row):
    with pytest.raises(ValueError):
        boxes_for([row], 1000, 500)


FACE = {
    "confidence": 0.9,
    "bbox": [0, 0, 32, 32],
    "keypoints": [[10, 10], [20, 10], [15, 16], [11, 21], [19, 21]],
}


def test_flat_aligned_image_is_refused_before_feature_inference():
    class Model:
        def alignCrop(self, *_):
            return np.zeros((112, 112, 3), np.uint8)

        def feature(self, _):
            raise AssertionError("Refused input must not reach embeddings")

    vector, detail = feature(
        SimpleNamespace(model=Model()), np.zeros((32, 32, 3), np.uint8), [FACE]
    )
    assert vector is None and detail["cause"] == "IMAGE_QUALITY_STD8_REFUSAL"


def test_invalid_embedding_is_recorded_as_failure_without_similarity():
    class Model:
        def alignCrop(self, *_):
            return np.tile(np.array([0, 255], np.uint8), (112, 56, 3)).reshape(112, 112, 3)

        def feature(self, _):
            return np.full((1, 128), np.nan)

    vector, detail = feature(
        SimpleNamespace(model=Model()), np.zeros((32, 32, 3), np.uint8), [FACE]
    )
    assert vector is None and detail["cause"] == "EMBEDDING_INVALID"
