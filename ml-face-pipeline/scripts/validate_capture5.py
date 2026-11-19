"Offline consent/file/split/annotation checks; never a consent or model approval."

import argparse
import csv
import hashlib
import io
import json
import math
from collections import Counter, defaultdict
from pathlib import Path


def checked_file(base, relative, expected):
    if not isinstance(relative, str) or not isinstance(expected, str) or len(expected) != 64:
        raise ValueError("Capture path and SHA256 are required")
    path = base / relative
    resolved = path.resolve()
    if not resolved.is_relative_to(base.resolve()) or path.is_symlink() or not resolved.is_file():
        raise ValueError("Missing or escaping capture path")
    if hashlib.sha256(resolved.read_bytes()).hexdigest() != expected:
        raise ValueError("Capture artifact SHA256 mismatch")
    return resolved


def direction(pitch, yaw, roll):
    if abs(yaw) >= 20:
        return "RIGHT" if yaw > 0 else "LEFT"
    if abs(pitch) >= 15:
        return "DOWN" if pitch > 0 else "UP"
    if abs(roll) >= 20:
        return "TILTED"
    return "FORWARD"


def validate(manifest, base):
    errors, subjects, episodes = [], defaultdict(set), []
    recordings = manifest.get("recordings", [])
    if manifest.get("approval_status") != "APPROVED_RESEARCH_COLLECTION":
        errors.append("Institutional research/collection approval not recorded")
    else:
        try:
            checked_file(base, manifest["approval_record"], manifest["approval_sha256"])
        except (KeyError, ValueError, OSError):
            errors.append("Collection approval artifact missing or hash mismatch")
    if not recordings:
        errors.append("No consented recordings supplied")
    seen_sessions = set()
    for recording in recordings:
        try:
            if recording["consent_status"] != "GRANTED" or recording.get("withdrawn", False):
                raise ValueError("Consent absent or withdrawn")
            if recording.get("consent_scope") != "FACIAL_AI_NONCOMMERCIAL_RESEARCH":
                raise ValueError("Consent scope does not cover this collection")
            checked_file(base, recording["consent_record"], recording["consent_sha256"])
            if recording["truth_origin"] != "INDEPENDENT_MEASURED_ROTATION":
                raise ValueError(
                    "Head-model predictions or prompted pose are not independent truth"
                )
            checked_file(base, recording["measurement_record"], recording["measurement_sha256"])
            checked_file(base, recording["video"], recording["video_sha256"])
            annotation = checked_file(base, recording["annotation"], recording["annotation_sha256"])
            if recording["split"] not in {"development", "qualification"}:
                raise ValueError("Unknown subject split")
            key = (recording["subject_key"], recording["session_id"])
            if key in seen_sessions:
                raise ValueError("Duplicate subject/session cannot inflate sample size")
            seen_sessions.add(key)
            subjects[recording["split"]].add(recording["subject_key"])
            rows = list(csv.DictReader(io.StringIO(annotation.read_text(encoding="utf-8"))))
            if not rows:
                raise ValueError("Empty measured annotation file")
            previous, grouped = -math.inf, defaultdict(list)
            for row in rows:
                timestamp = float(row["timestamp_ms"])
                if not math.isfinite(timestamp) or timestamp < 0 or timestamp <= previous:
                    raise ValueError("Measured annotation timestamps are not finite/monotonic")
                previous = timestamp
                if row["head_visible"] == "0":
                    label = "UNKNOWN"
                    roll_sign = 0
                elif row["head_visible"] == "1":
                    angles = [float(row[k]) for k in ["pitch_deg", "yaw_deg", "roll_deg"]]
                    if not all(math.isfinite(v) and abs(v) <= 180 for v in angles):
                        raise ValueError("Invalid independently measured head angles")
                    label = direction(*angles)
                    roll_sign = (1 if angles[2] > 0 else -1) if label == "TILTED" else 0
                else:
                    raise ValueError("Head visibility must be independently annotated0/1")
                grouped[row["episode_id"]].append((timestamp, label, roll_sign))
            for episode_id, values in grouped.items():
                labels = {v[1] for v in values}
                dense = len(values) >= 16 and all(
                    b[0] - a[0] <= 250 for a, b in zip(values, values[1:], strict=False)
                )
                if len(labels) == 1 and dense and values[-1][0] - values[0][0] >= 3000:
                    episodes.append(
                        {
                            "subject": key[0],
                            "session": key[1],
                            "split": recording["split"],
                            "episode": episode_id,
                            "label": next(iter(labels)),
                            "roll_sign": values[0][2] if len({v[2] for v in values}) == 1 else 0,
                        }
                    )
                # Transition/mixed/short segments remain in source; they cannot
                # manufacture balanced stable-episode coverage.
        except (KeyError, ValueError, OSError) as error:
            errors.append(str(error))
    overlap = subjects["development"] & subjects["qualification"]
    if overlap:
        errors.append("Development/qualification subject overlap")
    required = ["FORWARD", "LEFT", "RIGHT", "UP", "DOWN", "TILTED"]
    q = [e for e in episodes if e["split"] == "qualification"]
    counts = Counter(e["label"] for e in q)
    coverage = len(subjects["qualification"]) >= 100 and all(
        counts[c] >= 300 and len({e["subject"] for e in q if e["label"] == c}) >= 100
        for c in required
    )
    coverage = (
        coverage
        and all(
            len({e["subject"] for e in q if e["label"] == "TILTED" and e["roll_sign"] == sign})
            >= 100
            for sign in [-1, 1]
        )
        and len({e["subject"] for e in q if e["label"] == "UNKNOWN"}) >= 30
    )
    coverage = coverage and manifest.get("prior_subject_exclusion_reviewed") is True
    sessions = defaultdict(set)
    for subject, session in seen_sessions:
        if subject in subjects["qualification"]:
            sessions[subject].add(session)
    coverage = coverage and not errors and all(len(s) >= 2 for s in sessions.values())
    return {
        "status": "INPUT_CHECKS_PASSED" if not errors else "NOT_ADMITTED",
        "errors": errors,
        "subjects": {k: len(v) for k, v in subjects.items()},
        "qualification_episode_counts": dict(counts),
        "qualification_coverage_met": bool(coverage),
        "independent_measurements_need_human_audit": True,
        "media_decode_verified": False,
        "qualified": False,
        "application_enabled": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    result = validate(json.loads(args.manifest.read_text(encoding="utf-8")), args.manifest.parent)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["status"] == "INPUT_CHECKS_PASSED" else 2)
