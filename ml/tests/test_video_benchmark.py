import json
from copy import deepcopy
from pathlib import Path

import pytest

from phone_training.data import canonical_hash
from phone_training.video_benchmark import score


def fixture():
    policy = json.loads(
        (Path(__file__).parents[1] / "configs/phone-video-benchmark-policy-v1.json").read_text()
    )
    box = [0.1, 0.1, 0.2, 0.2]
    videos, predictions = [], []
    for name, duration, event in (("positive", 2000, [[500, 1500]]), ("negative", 1000, [])):
        frames, outputs = [], []
        for time in range(0, duration, 500):
            present = any(start <= time < end for start, end in event)
            frames.append({"timestamp_ms": time, "boxes": [box] if present else []})
            outputs.append(
                {
                    "timestamp_ms": time,
                    "predictions": [{"box": box, "score": 0.9}]
                    if present or name == "negative"
                    else [],
                }
            )
        videos.append(
            {
                "id": name,
                "subject_id": name,
                "session_id": name,
                "source_group_id": name,
                "video_sha256": ("a" if name == "positive" else "b") * 64,
                "duration_ms": duration,
                "split": "holdout",
                "frames": frames,
                "phone_events_ms": event,
            }
        )
        predictions.append({"id": name, "status": "OK", "frames": outputs})
    manifest = {
        "schema_version": "1",
        "media_kind": "synthetic",
        "label": "mobile_phone",
        "videos": videos,
    }
    return (
        manifest,
        {
            "manifest_sha256": canonical_hash(manifest),
            "policy_sha256": canonical_hash(policy),
            "checkpoint_sha256": "c" * 64,
            "label": "mobile_phone",
            "videos": predictions,
        },
        policy,
    )


def test_event_precision_and_false_alert_rate_include_negative_video_exposure():
    manifest, predictions, policy = fixture()
    result = score(manifest, predictions, policy)
    events = result["event_metrics"]
    assert (events["tp"], events["fp"], events["fn"]) == (1, 1, 0)
    assert events["precision"] == 0.5 and events["recall"] == 1
    assert events["false_alerts_per_exam_hour"] == 1200
    assert events["matched_alert_offsets_ms"] == [500]
    assert result["scope"] == "SYNTHETIC_ENGINEERING_ONLY"
    assert result["model_acceptance"] == "NOT_EVALUATED"


def test_unknown_missing_failed_or_incomplete_predictions_are_never_true_negatives():
    manifest, predictions, policy = fixture()
    for kind in ("video", "frame", "failed", "binding"):
        bad = deepcopy(predictions)
        if kind == "video":
            bad["videos"].pop()
        elif kind == "frame":
            bad["videos"][0]["frames"].pop()
        elif kind == "failed":
            bad["videos"][0]["status"] = "FAILED"
        else:
            bad["manifest_sha256"] = "d" * 64
        with pytest.raises(ValueError):
            score(manifest, bad, policy)


def test_leakage_unknown_rights_and_contradictory_labels_fail_closed():
    manifest, predictions, policy = fixture()
    for kind in ("leakage", "excluded", "rights", "labels"):
        bad = deepcopy(manifest)
        if kind == "leakage":
            bad["videos"][1]["subject_id"] = "positive"
            bad["videos"][1]["split"] = "development"
        elif kind == "excluded":
            bad["excluded_groups"] = {"session_id": ["positive"]}
        elif kind == "rights":
            bad["media_kind"] = "real_video"
        else:
            bad["videos"][0]["frames"][0]["boxes"] = [[0, 0, 1, 1]]
        new_predictions = {**predictions, "manifest_sha256": canonical_hash(bad)}
        with pytest.raises(ValueError):
            score(bad, new_predictions, policy)


def test_empty_corpus_has_no_model_scores():
    manifest, predictions, policy = fixture()
    manifest["videos"] = []
    predictions.update(videos=[], manifest_sha256=canonical_hash(manifest))
    result = score(manifest, predictions, policy)
    assert result["status"] == "NOT_EVALUATED" and result["frame_metrics"] is None
    assert result["event_metrics"] is None


def test_fragmented_phone_alerts_do_not_both_match_one_ground_truth_event():
    manifest, predictions, policy = fixture()
    manifest["videos"] = manifest["videos"][:1]
    video = manifest["videos"][0]
    video.update(duration_ms=4000, phone_events_ms=[[500, 3500]])
    box = [0.1, 0.1, 0.2, 0.2]
    video["frames"] = [
        {"timestamp_ms": t, "boxes": [box] if 500 <= t < 3500 else []} for t in range(0, 4000, 500)
    ]
    predictions["videos"] = predictions["videos"][:1]
    predictions["videos"][0]["frames"] = [
        {
            "timestamp_ms": t,
            "predictions": [{"box": box, "score": 0.9}]
            if t in (500, 1000, 2000, 2500, 3000)
            else [],
        }
        for t in range(0, 4000, 500)
    ]
    predictions["manifest_sha256"] = canonical_hash(manifest)
    result = score(manifest, predictions, policy)
    assert result["event_metrics"]["tp"] == 1
    assert result["event_metrics"]["fp"] == 1
    assert result["event_metrics"]["fn"] == 0
