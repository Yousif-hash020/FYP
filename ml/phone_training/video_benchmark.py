"""Score saved, uniformly sampled phone predictions; no capture, decode or inference."""

import argparse
import json
import math
import re
from pathlib import Path

from phone_training.data import canonical_hash, digest
from phone_training.metrics import evaluate

SHA256 = re.compile(r"[0-9a-f]{64}")


def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("Invalid integer bound")
    return value


def _hash(value):
    if not isinstance(value, str) or not SHA256.fullmatch(value):
        raise ValueError("Missing SHA256 evidence binding")


def _boxes(boxes):
    if not isinstance(boxes, list) or len(boxes) > 50:
        raise ValueError("Invalid or excessive boxes")
    for box in boxes:
        if (
            not isinstance(box, list)
            or len(box) != 4
            or any(
                type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= 1 for v in box
            )
            or not (box[0] < box[2] and box[1] < box[3])
        ):
            raise ValueError("Expected nondegenerate normalized boxes")


def _unique(rows):
    result = {r["id"]: r for r in rows}
    if len(result) != len(rows) or any(not isinstance(k, str) or not k for k in result):
        raise ValueError("Missing or duplicate video IDs")
    return result


def _events(frames, period, duration, threshold, minimum):
    runs = []
    current = []
    for frame in frames:
        if any(p["score"] >= threshold for p in frame["predictions"]):
            current.append(frame["timestamp_ms"])
        else:
            if len(current) >= minimum:
                runs.append([current[0], min(current[-1] + period, duration), current[minimum - 1]])
            current = []
    if len(current) >= minimum:
        runs.append([current[0], min(current[-1] + period, duration), current[minimum - 1]])
    return runs


def _temporal_iou(left, right):
    overlap = max(0, min(left[1], right[1]) - max(left[0], right[0]))
    return overlap / (left[1] - left[0] + right[1] - right[0] - overlap)


def score(manifest, predictions, policy):
    if manifest.get("schema_version") != "1" or policy.get("schema_version") != "1":
        raise ValueError("Unsupported benchmark schema")
    if manifest.get("media_kind") not in ("synthetic", "real_video"):
        raise ValueError("Media origin must be explicit")
    if manifest.get("label") != "mobile_phone" or predictions.get("label") != "mobile_phone":
        raise ValueError("Only explicitly mapped mobile-phone predictions can be scored")
    if predictions.get("manifest_sha256") != canonical_hash(manifest):
        raise ValueError("Predictions belong to another annotation manifest")
    if predictions.get("policy_sha256") != canonical_hash(policy):
        raise ValueError("Predictions belong to another frozen policy")
    _hash(predictions.get("checkpoint_sha256"))
    period = _integer(policy["sample_period_ms"], 100, 2000)
    minimum = _integer(policy["minimum_positive_frames"], 1, 10)
    for key in ("score_threshold", "box_iou_threshold", "event_iou_threshold"):
        value = policy[key]
        if type(value) not in (int, float) or not math.isfinite(value) or not 0 < value <= 1:
            raise ValueError("Invalid policy threshold")
    videos = _unique(manifest["videos"])
    predicted = _unique(predictions["videos"])
    if set(videos) != set(predicted) or len(videos) > 256:
        raise ValueError("Every video requires exactly one prediction result")
    if not videos:
        return {
            "status": "NOT_EVALUATED",
            "reason": "NO_VIDEO_CORPUS",
            "model_acceptance": "NOT_EVALUATED",
            "frame_metrics": None,
            "event_metrics": None,
        }
    if len({v["split"] for v in videos.values()}) != 1:
        raise ValueError("Score development and holdout separately; never pool their metrics")
    if len({v["video_sha256"] for v in videos.values()}) != len(videos):
        raise ValueError("Duplicate video content must not inflate benchmark exposure")
    groups = {}
    samples, per_video, offsets = [], [], []
    total_duration = negative_duration = tp = fp = fn = 0
    for key, video in videos.items():
        if video["split"] not in ("development", "holdout"):
            raise ValueError("Unknown benchmark split")
        for field in ("subject_id", "session_id", "source_group_id", "video_sha256"):
            value = video.get(field)
            if (
                not isinstance(value, str)
                or not value
                or value.upper() in ("UNKNOWN", "UNSPECIFIED")
            ):
                raise ValueError("Explicit subject/session/source grouping is required")
            group = (field, value)
            groups.setdefault(group, set()).add(video["split"])
            if len(groups[group]) > 1 or value in manifest.get("excluded_groups", {}).get(
                field, []
            ):
                raise ValueError("Subject/session/source/content leakage")
        _hash(video["video_sha256"])
        if manifest["media_kind"] == "real_video":
            if video.get("rights_status") != "VERIFIED":
                raise ValueError("Real video needs rights evidence before scoring")
            _hash(video.get("rights_evidence_sha256"))
        duration = _integer(video["duration_ms"], 1, 3_600_000)
        expected_times = list(range(0, duration, period))
        frames = video["frames"]
        result = predicted[key]
        if result.get("status") != "OK":
            raise ValueError("Inference failures cannot be scored as empty detections")
        output = result["frames"]
        if any(type(f["timestamp_ms"]) is not int for f in frames + output):
            raise ValueError("Frame timestamps must be integer milliseconds")
        if [f["timestamp_ms"] for f in frames] != expected_times or [
            f["timestamp_ms"] for f in output
        ] != expected_times:
            raise ValueError("Missing, duplicated, reordered or irregular frame timestamps")
        if len(samples) + len(frames) > 50_000:
            raise ValueError("Benchmark exceeds bounded CPU frame count")
        truth_events = video["phone_events_ms"]
        previous_end = 0
        for start, end in truth_events:
            _integer(start, previous_end, duration - 1)
            _integer(end, start + 1, duration)
            previous_end = end
        for truth, prediction in zip(frames, output, strict=True):
            _boxes(truth["boxes"])
            _boxes([p["box"] for p in prediction["predictions"]])
            if bool(truth["boxes"]) != any(
                start <= truth["timestamp_ms"] < end for start, end in truth_events
            ):
                raise ValueError("Frame phone labels contradict annotated events")
            if any(
                type(p["score"]) not in (int, float)
                or not math.isfinite(p["score"])
                or not 0 <= p["score"] <= 1
                for p in prediction["predictions"]
            ):
                raise ValueError("Invalid prediction confidence")
            samples.append({"boxes": truth["boxes"], "predictions": prediction["predictions"]})
        events = _events(output, period, duration, policy["score_threshold"], minimum)
        matched, matched_offsets = set(), []
        hits = 0
        # Chronological alerts match one unmatched truth interval by maximum temporal IoU.
        for event in events:
            overlap, index = max(
                (
                    (_temporal_iou(event, t), i)
                    for i, t in enumerate(truth_events)
                    if i not in matched
                ),
                default=(0, -1),
            )
            if overlap >= policy["event_iou_threshold"]:
                matched.add(index)
                hits += 1
                matched_offsets.append(event[2] - truth_events[index][0])
        counts = {"tp": hits, "fp": len(events) - hits, "fn": len(truth_events) - hits}
        per_video.append(
            {
                "id": key,
                "split": video["split"],
                "events": events,
                "counts": counts,
                "matched_alert_offsets_ms": matched_offsets,
            }
        )
        offsets.extend(matched_offsets)
        tp += counts["tp"]
        fp += counts["fp"]
        fn += counts["fn"]
        total_duration += duration
        negative_duration += duration - sum(end - start for start, end in truth_events)
    frame_metrics = evaluate(
        samples,
        score_threshold=policy["score_threshold"],
        iou_threshold=policy["box_iou_threshold"],
    )
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    return {
        "status": "SCORED_SAVED_PREDICTIONS",
        "scope": (
            "SYNTHETIC_ENGINEERING_ONLY"
            if manifest["media_kind"] == "synthetic"
            else "VIDEO_PREDICTION_DIAGNOSTICS_ONLY"
        ),
        "model_acceptance": "NOT_EVALUATED",
        "evaluated_split": next(iter(videos.values()))["split"],
        "independent_evaluation": False,
        "media_bytes_verified": False,
        "decode_or_model_inference_performed": False,
        "manifest_binding": canonical_hash(manifest),
        "policy_binding": canonical_hash(policy),
        "checkpoint_binding": predictions["checkpoint_sha256"],
        "frame_metrics": frame_metrics,
        "event_metrics": {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": precision,
            "recall": recall,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
            "total_exam_hours": total_duration / 3_600_000,
            "phone_absent_hours": negative_duration / 3_600_000,
            "false_alerts_per_exam_hour": fp / (total_duration / 3_600_000),
            "matched_alert_offsets_ms": offsets,
            "early_matched_alerts": sum(x < 0 for x in offsets),
            "latency_note": (
                "Signed confirmation time minus truth onset; not decode/inference latency"
            ),
        },
        "per_video": per_video,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "predictions", "policy", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Preserve prior evidence; use a new output")
    inputs = [args.manifest, args.predictions, args.policy]
    if any(p.stat().st_size > 16 * 1024**2 for p in inputs):
        raise ValueError("Benchmark JSON exceeds input byte bound")
    result = score(*(json.loads(p.read_text(encoding="utf-8")) for p in inputs))
    result["input_file_hashes"] = {p.name: digest(p) for p in inputs}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("status", "model_acceptance")}))


if __name__ == "__main__":
    main()
