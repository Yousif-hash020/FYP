import pytest

from phone_training.metrics import evaluate


def test_duplicate_predictions_wrong_localization_and_negative_false_alert():
    box = [0, 0, 10, 10]
    data = [
        {"boxes": [box], "predictions": [{"box": box, "score": 0.99}, {"box": box, "score": 0.98}]},
        {"boxes": [], "predictions": [{"box": box, "score": 0.9}]},
        {"boxes": [box], "predictions": [{"box": [20, 20, 30, 30], "score": 0.8}]},
        {"boxes": [], "predictions": []},
    ]
    report = evaluate(data)
    assert (report["tp"], report["fp"], report["fn"]) == (1, 3, 1)
    assert report["image_presence_accuracy"] == 0.75
    assert report["box_precision"] == 0.25
    assert report["box_recall"] == 0.5
    assert report["box_f1"] == pytest.approx(1 / 3)
    assert report["ap50"] == pytest.approx(51 / 101)


def test_perfect_empty_and_invalid_evaluation_are_distinct():
    box = [0, 0, 10, 10]
    assert evaluate([{"boxes": [box], "predictions": [{"box": box, "score": 1}]}])["ap50"] == 1
    empty = evaluate([{"boxes": [], "predictions": []}])
    assert empty["image_presence_accuracy"] == 1
    assert empty["ap50"] is None and empty["box_recall"] is None
    with pytest.raises(ValueError):
        evaluate([{"boxes": [box], "predictions": [{"box": box, "score": float("nan")}]}])
