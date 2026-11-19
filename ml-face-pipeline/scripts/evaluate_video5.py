"""Scoped native-time video diagnosis; no fabricated labels for missing frames."""

import time
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter

import cv2
import numpy as np
import torch
from evaluate import Monitor, stats
from qualification5 import LOCAL, OUT, ROOT, checkpoint, read, save, sha

from neuroproctor_face.scrfd import SCRFDDetector
from neuroproctor_face.temporal import TemporalState


def longest_miss(records):
    maximum = run = 0
    previous = None
    for row in records:
        if (
            row["truth"] != "VISIBLE"
            or row["eye_hit"]
            or previous is None
            or row["frame"] != previous + 1
        ):
            run = 0
        if row["truth"] == "VISIBLE" and not row["eye_hit"]:
            run += 1
            maximum = max(maximum, run)
        previous = row["frame"]
    return maximum


def trace(records, state_type):
    state = state_type()
    events = []
    for row in records:
        signal = (
            "FACE_NOT_VISIBLE"
            if row["detections"] == 0
            else "MULTIPLE_FACES_VISIBLE"
            if row["detections"] > 1
            else None
        )
        events.extend(state.update(signal, row["timestamp_ms"]))
    events.extend(state.update(None, records[-1]["timestamp_ms"] + 1))
    starts = Counter(e["kind"] for e in events if e["phase"] == "START")
    ends = Counter(e["kind"] for e in events if e["phase"] == "END")
    return {
        "events": events,
        "orphan_confirmed_intervals_after_explicit_stop": sum((starts - ends).values()),
        "start_count": sum(starts.values()),
        "end_count": sum(ends.values()),
    }


def main():
    if (OUT / "face-video-intervals.json").exists():
        raise ValueError("No repeat of opened video evaluation")
    manifest = read(OUT / "chokepoint-files.json")
    camera = manifest["camera"]
    nodes = ET.parse(LOCAL / (camera + ".xml")).getroot().findall("frame")
    bg = {int(n.attrib["number"]) for n in nodes[:100]}
    truth = {int(n.attrib["number"]): n for n in nodes}
    package = read(OUT / "package-before-pass.json")
    assert sha(ROOT / package["path"]) == package["sha256"]
    with zipfile.ZipFile(ROOT / package["path"]) as archive:
        namespace = {}
        exec(archive.read("neuroproctor_face/temporal.py"), namespace)
    legacy = namespace["TemporalState"]
    if torch.cuda.mem_get_info()[0] < 1024**3:
        raise RuntimeError("GPU busy; no other application changed")
    torch.cuda.set_per_process_memory_fraction(0.45)
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    detector = SCRFDDetector(
        ROOT / ".local/independent-v2/scrfd-10g.onnx",
        input_size=960,
        threshold=0.35,
        maximum_detections=512,
        allow_cpu_fallback=False,
    )
    results = {}
    monitor = Monitor()
    try:
        for condition in ["native800x600", "downsample400x300", "synthetic_half_exposure"]:
            records = []
            latencies = []
            for item in manifest["frames"]:
                path = LOCAL / item["path"]
                assert sha(path) == item["sha256"]
                rgb = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
                scale = 0.5 if condition == "downsample400x300" else 1
                if scale != 1:
                    rgb = cv2.resize(rgb, (400, 300), interpolation=cv2.INTER_AREA)
                if condition == "synthetic_half_exposure":
                    rgb = (rgb.astype(np.float32) * 0.5).astype(np.uint8)
                index = item["frame"]
                node = truth[index]
                people = node.findall("person")
                tick = time.perf_counter()
                faces = detector.detect(rgb)
                torch.cuda.synchronize()
                latencies.append((time.perf_counter() - tick) * 1000)
                hits = []
                person_ids = []
                for person in people:
                    left = person.find("leftEye")
                    right = person.find("rightEye")
                    points = (
                        np.array(
                            [
                                [float(left.attrib["x"]), float(left.attrib["y"])],
                                [float(right.attrib["x"]), float(right.attrib["y"])],
                            ]
                        )
                        * scale
                    )
                    hits.append(
                        any(
                            all(
                                f["bbox"][0] <= x <= f["bbox"][2]
                                and f["bbox"][1] <= y <= f["bbox"][3]
                                for x, y in points
                            )
                            for f in faces
                        )
                    )
                    person_ids.append(person.attrib["id"])
                records.append(
                    {
                        "frame": index,
                        "timestamp_ms": round(index * 1000 / 30),
                        "truth": "EMPTY_BACKGROUND"
                        if index in bg
                        else "VISIBLE"
                        if people
                        else "UNKNOWN",
                        "people": person_ids,
                        "eye_hit": all(hits) if hits else None,
                        "detections": len(faces),
                    }
                )
            visible = [r for r in records if r["truth"] == "VISIBLE"]
            empty = [r for r in records if r["truth"] == "EMPTY_BACKGROUND"]
            episodes = []
            for row in visible:
                if (
                    not episodes
                    or row["frame"] != episodes[-1][-1]["frame"] + 1
                    or row["people"] != episodes[-1][-1]["people"]
                ):
                    episodes.append([])
                episodes[-1].append(row)
            stable = [e for e in episodes if len(e) >= 30]
            current = trace(records, TemporalState)
            old = trace(records, legacy)
            false_events = unscorable = valid_absence = 0
            for event in current["events"]:
                if event["phase"] != "START":
                    continue
                first = round(event["start_ms"] * 30 / 1000)
                last = round(event["end_ms"] * 30 / 1000)
                window = [r for r in records if first <= r["frame"] <= last]
                if len(window) != last - first + 1 or any(r["truth"] == "UNKNOWN" for r in window):
                    unscorable += 1
                    continue
                if event["kind"] == "MULTIPLE_FACES_VISIBLE" or any(
                    r["truth"] == "VISIBLE" for r in window
                ):
                    false_events += 1
                else:
                    valid_absence += 1
            results[condition] = {
                "sampled_frames": len(records),
                "visible_frames": len(visible),
                "verified_empty_frames": len(empty),
                "distinct_annotated_identities": len({p for r in visible for p in r["people"]}),
                "eye_visible_recall": sum(r["eye_hit"] for r in visible) / len(visible),
                "maximum_consecutive_known_visible_misses": longest_miss(records),
                "maximum_miss_run_ms": longest_miss(records) * 1000 / 30,
                "background_frames_with_false_face_detections": sum(
                    r["detections"] > 0 for r in empty
                ),
                "positive_frames_with_extra_face_boxes": sum(r["detections"] > 1 for r in visible),
                "stable_positive_intervals_at_least1s": len(stable),
                "interval_any_hit_recall": sum(any(r["eye_hit"] for r in e) for e in stable)
                / len(stable)
                if stable
                else None,
                "interval_80percent_frame_coverage": sum(
                    sum(r["eye_hit"] for r in e) / len(e) >= 0.8 for e in stable
                )
                / len(stable)
                if stable
                else None,
                "false_fully_labeled_observation_START_events": false_events,
                "valid_background_absence_START_events": valid_absence,
                "unscorable_START_windows": unscorable,
                "current_temporal_trace": current,
                "legacy_v030_temporal_trace": old,
                "latency": stats(latencies),
                "records": records,
            }
        save(
            "face-video-intervals.json",
            {
                "camera": camera,
                "conditions": results,
                "resources": monitor.close(),
                "actual_device": detector.device,
                "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
                "full_session_error_rate": None,
                "3Drotation_accuracy": None,
                "lighting_condition": (
                    "Halfexposure is synthetic sensitivity stress, not independent night recordings"
                ),
                "matching": (
                    "Both publisher annotatedeyes enclosed by a predictedbox; not "
                    "IoU or independentfaceboxF1"
                ),
                "consecutive_run_scope": (
                    "Only adjacent nativeframeIDs with visibletruth; gaps resetrun "
                    "and are never inventednegativeframes"
                ),
                "qualified": False,
                "application_enabled": False,
                "confidence": (
                    "Onecamera/selectedintervals insufficient for session/population"
                    " uncertainty; no video security gate approval implied"
                ),
            },
        )
        checkpoint(
            {
                "id": "F05_VIDEO",
                "status": "MEASURED_SCOPED_UNQUALIFIED",
                "recall": {k: v["eye_visible_recall"] for k, v in results.items()},
                "orphan_intervals": {
                    k: {
                        "old": v["legacy_v030_temporal_trace"][
                            "orphan_confirmed_intervals_after_explicit_stop"
                        ],
                        "new": v["current_temporal_trace"][
                            "orphan_confirmed_intervals_after_explicit_stop"
                        ],
                    }
                    for k, v in results.items()
                },
            },
            (
                "Finish qualification blocker handoff, preserving scoped video "
                "limitations and pending head/PAD data approval."
            ),
        )
        print(
            {
                k: {
                    "recall": v["eye_visible_recall"],
                    "miss_run": v["maximum_consecutive_known_visible_misses"],
                    "old_orphans": v["legacy_v030_temporal_trace"][
                        "orphan_confirmed_intervals_after_explicit_stop"
                    ],
                    "new_orphans": v["current_temporal_trace"][
                        "orphan_confirmed_intervals_after_explicit_stop"
                    ],
                }
                for k, v in results.items()
            },
            flush=True,
        )
    finally:
        detector.close()
        if monitor.thread.is_alive():
            monitor.close()


if __name__ == "__main__":
    main()
