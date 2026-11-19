import pytest

from neuroproctor_face.evaluation import directional_metrics, pad_metrics, verification_metrics


def test_unknown_is_not_dropped_from_directional_recall():
    result = directional_metrics(
        ["LEFT", "LEFT", "RIGHT"], ["LEFT", "UNKNOWN", "RIGHT"], ["LEFT", "RIGHT", "UNKNOWN"]
    )
    assert result["per_class"]["LEFT"]["recall"] == 0.5
    assert result["confusion_matrix"] == [[1, 0, 1], [0, 1, 0], [0, 0, 0]]


def test_verification_and_pad_use_task_specific_errors():
    value = verification_metrics([0.9, 0.1], [0.8, -0.1], threshold=0.5)
    assert value["TAR"] == value["FAR"] == value["FRR"] == 0.5
    value = pad_metrics([0.1, 0.6], [0.4, 0.9], threshold=0.5)
    assert value["APCER"] == value["BPCER"] == value["ACER"] == 0.5


@pytest.mark.parametrize("bad", [[], [float("nan")], [1.2]])
def test_incomplete_or_out_of_range_scores_rejected(bad):
    with pytest.raises(ValueError):
        verification_metrics(bad, [0.1], threshold=0.5)
