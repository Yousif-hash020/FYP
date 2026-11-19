import numpy as np
import pytest

from neuroproctor_face.accuracy import box_iou, detection_metrics, landmark_metrics


def prediction(box, score=0.9):
    return {"bbox": box, "confidence": score}


def test_iou_and_duplicate_detections_count_as_false_positives():
    assert box_iou([0, 0, 10, 10], [[0, 0, 10, 10], [20, 20, 30, 30]]).tolist() == [1.0, 0.0]
    truth = {"a": {"valid": [[0, 0, 10, 10], [20, 20, 30, 30]]}}
    result = detection_metrics(
        truth, {"a": [prediction([0, 0, 10, 10]), prediction([0, 0, 10, 10], 0.8)]}
    )
    assert result["true_positives"] == result["false_positives"] == result["false_negatives"] == 1
    assert result["precision"] == result["recall"] == result["f1"] == 0.5
    assert result["AP50_voc_all_point"] == 0.5


def test_ignored_boxes_do_not_erase_valid_misses_or_count_as_false_positives():
    truth = {"a": {"valid": [[0, 0, 10, 10]], "ignore": [[20, 20, 30, 30]]}}
    result = detection_metrics(truth, {"a": [prediction([20, 20, 30, 30])]})
    assert result["false_positives"] == 0 and result["false_negatives"] == 1
    assert result["AP50_voc_all_point"] == 0


def test_score_threshold_is_separate_from_ranked_ap_and_missing_predictions_reject():
    truth = {"a": {"valid": [[0, 0, 100, 100]]}}
    result = detection_metrics(truth, {"a": [prediction([0, 0, 100, 100], 0.5)]})
    assert result["f1"] == 0 and result["AP50_voc_all_point"] == 1
    assert result["recall_by_minimum_face_dimension_pixels"]["large"]["recall"] == 0
    with pytest.raises(ValueError):
        detection_metrics(truth, {})


def test_landmark_normalization_and_unavailable_count_in_failure_rate():
    target = np.zeros((68, 2))
    target[45] = [10, 0]
    result = landmark_metrics([target, target], [target + [1, 0], None])
    assert result["NME_available_only"] == pytest.approx(0.1)
    assert result["failure_rate_including_unavailable"] == 0.5 and result["unavailable"] == 1
    with pytest.raises(ValueError):
        landmark_metrics([target], [np.zeros((5, 2))])
    centers = landmark_metrics([target], [target + [1, 0]], normalization="eye_centers")
    assert centers["NME_available_only"] == pytest.approx(0.6)
