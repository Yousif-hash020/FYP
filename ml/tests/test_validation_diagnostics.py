from copy import deepcopy

import pytest

from phone_training.metrics import evaluate
from phone_training.validation_diagnostics import diagnose


def fixture():
    rows = [
        {
            "id": "phone",
            "boxes": [[0, 0, 10, 10]],
            "predictions": [{"box": [0, 0, 10, 10], "score": 0.8}],
        },
        {"id": "negative", "boxes": [], "predictions": [{"box": [0, 0, 10, 10], "score": 0.6}]},
    ]
    dataset = {
        "samples": [
            {
                "id": "phone",
                "split": "validation",
                "width": 320,
                "height": 320,
                "boxes": [[0, 0, 10 / 320, 10 / 320]],
            },
            {"id": "negative", "split": "validation", "width": 320, "height": 320, "boxes": []},
            {"id": "sealed", "split": "test", "boxes": []},
        ]
    }
    return dataset, {"samples": rows, "metrics": {**evaluate(rows), "epoch": 1}}


def test_saved_diagnostics_separate_image_confusion_and_size_recall_without_tuning():
    dataset, saved = fixture()
    report = diagnose(dataset, saved, image_size=320)
    assert report["image_presence_confusion"] == {"tp": 1, "tn": 0, "fp": 1, "fn": 0}
    assert report["box_recall_by_resized_area"]["small"]["recall"] == 1
    assert report["box_recall_by_resized_area"]["large"]["recall"] is None
    assert not report["threshold_selected_from_diagnostics"]
    assert report["threshold_diagnostics"][2]["fp"] == 0


def test_diagnostics_reject_test_ids_incomplete_predictions_and_changed_labels_or_metrics():
    dataset, saved = fixture()
    for mutation in ("test", "duplicate", "missing", "labels", "metrics"):
        changed = deepcopy(saved)
        if mutation == "test":
            changed["samples"][0]["id"] = "sealed"
        elif mutation == "duplicate":
            changed["samples"].append(deepcopy(changed["samples"][0]))
        elif mutation == "missing":
            changed["samples"].pop()
        elif mutation == "labels":
            changed["samples"][0]["boxes"][0][2] = 20
        else:
            changed["metrics"]["tp"] = 99
        with pytest.raises(ValueError):
            diagnose(dataset, changed, image_size=320)
