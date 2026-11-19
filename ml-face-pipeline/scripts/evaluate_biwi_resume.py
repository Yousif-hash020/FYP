"""Frozen calibrated head-pose profile on new independent measured rotations."""

import argparse
import json
import time

import cv2
import numpy as np
import torch
from evaluate import Monitor, stats
from optimization3 import LOCAL, OUT, V2, checkpoint, read, save, sha

from neuroproctor_face.evaluation import directional_metrics
from neuroproctor_face.geometry import PoseConfig, PoseState
from neuroproctor_face.learned import LearnedHeadPose
from neuroproctor_face.scrfd import SCRFDDetector

CLASSES = ["FORWARD", "LEFT", "RIGHT", "UP", "DOWN", "TILTED", "UNKNOWN"]


def label(angles):
    pitch, yaw, roll = angles
    return (
        "RIGHT"
        if yaw >= 20
        else "LEFT"
        if yaw <= -20
        else "DOWN"
        if pitch >= 15
        else "UP"
        if pitch <= -15
        else "TILTED"
        if abs(roll) >= 20
        else "FORWARD"
    )


def score(rows, pitch_threshold=5):
    references = {r["subject"]: r for r in rows if r["is_reference"]}
    state = PoseState(
        PoseConfig(
            yaw_threshold=20, pitch_threshold=pitch_threshold, roll_threshold=20, smoothing_frames=1
        )
    )
    records = []
    for row in rows:
        if row["is_reference"]:
            continue
        ref = references[row["subject"]]
        truth = np.array(row["truth_angles"]) - ref["truth_angles"]
        observed = (
            None
            if row["angles"] is None or ref["angles"] is None
            else np.array(row["angles"]) - ref["angles"]
        )
        error = None if observed is None else np.abs((observed - truth + 180) % 360 - 180).tolist()
        records.append(
            {
                "id": row["pose"],
                "subject": row["subject"],
                "reference": label(truth),
                "predicted": state.direction(observed),
                "truth_relative_angles": truth.tolist(),
                "predicted_relative_angles": None if observed is None else observed.tolist(),
                "absolute_angle_error": error,
            }
        )
    metrics = directional_metrics(
        [r["reference"] for r in records], [r["predicted"] for r in records], CLASSES
    )
    valid = [r["absolute_angle_error"] for r in records if r["absolute_angle_error"] is not None]
    return {
        "metrics": metrics,
        "pitch_yaw_roll_MAE_available": np.mean(valid, axis=0).tolist() if valid else None,
        "unavailable_counted_UNKNOWN": len(records) - len(valid),
        "records": records,
    }


def main(split):
    if (OUT / f"head-biwi-{split}.json").exists():
        raise ValueError("Preserve head evaluation")
    if split == "final" and not (OUT / "biwi-development-admission.json").is_file():
        raise ValueError("Review development geometry before opening final")
    plan = read(OUT / "biwi-protocol.json")
    rows = [r for r in read(OUT / "biwi-selection.json")["records"] if r["split"] == split]
    manifest = OUT / "biwi-files.json"
    if split == "development" and not manifest.exists():
        manifest = OUT / "biwi-development-files.json"
    files = {r["id"]: r for r in read(manifest)}
    if torch.cuda.mem_get_info()[0] < 1024**3:
        raise RuntimeError("GPU busy")
    torch.cuda.set_per_process_memory_fraction(0.45)
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.reset_peak_memory_stats()
    detector = SCRFDDetector(V2 / "scrfd-10g.onnx", input_size=640, threshold=0.3)
    model = LearnedHeadPose(V2 / "6drepnet-hf.pth", margin=0.15, axis_signs=(-1, 1, 1))
    monitor = Monitor()
    observed, latency, faces_cache = [], [], {}
    try:
        for row in rows:
            path = LOCAL / files[row["pose"]]["path"]
            assert sha(path) == files[row["pose"]]["sha256"]
            rgb = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
            tick = time.perf_counter()
            faces = detector.detect(rgb)
            angles = model.estimate(rgb, faces[0]["bbox"]) if len(faces) == 1 else None
            latency.append((time.perf_counter() - tick) * 1000)
            faces_cache[row["pose"]] = faces
            observed.append({**row, "angles": None if angles is None else angles.tolist()})
        selected_pitch = (
            5
            if split == "development"
            else read(OUT / "head-biwi-development-choice.json")["pitch_threshold"]
        )
        result = score(observed, pitch_threshold=selected_pitch)
        result["evaluated_pitch_threshold"] = selected_pitch
        result["frozen_pitch5_comparison"] = score(observed, pitch_threshold=5)
        result["frozen_v03_pitch10_control"] = score(observed, pitch_threshold=10)
        subjects = sorted({r["subject"] for r in observed})
        by_subject = {s: [r for r in result["records"] if r["subject"] == s] for s in subjects}
        rng = np.random.default_rng(20261031)
        bootstrap = []
        for _ in range(2000):
            sampled = [
                r
                for index in rng.integers(0, len(subjects), len(subjects))
                for r in by_subject[subjects[int(index)]]
            ]
            bootstrap.append(
                directional_metrics(
                    [r["reference"] for r in sampled], [r["predicted"] for r in sampled], CLASSES
                )["macro_f1_supported_classes"]
            )
        result.update(
            subjects=subjects,
            subject_cluster_bootstrap95=np.quantile(bootstrap, [0.025, 0.975]).tolist(),
            per_subject={
                s: directional_metrics(
                    [r["reference"] for r in v], [r["predicted"] for r in v], CLASSES
                )
                for s, v in by_subject.items()
            },
            latency=stats(latency),
            resources=monitor.close(),
            peak_torch_allocated_bytes=torch.cuda.max_memory_allocated(),
            model_sha256=plan["config_frozen"]["model_sha256"],
            missing_truth_classes=[
                c for c, m in result["metrics"]["per_class"].items() if m["support"] == 0
            ],
            qualified=False,
            application_enabled=False,
            model_weights_changed=False,
            post_final_freeze_configuration_changed=False,
            development_threshold_choice_applied=split == "final",
        )
        save(f"head-biwi-{split}.json", result)
        (LOCAL / f"biwi-{split}-face-cache.json").write_text(
            json.dumps(faces_cache), encoding="utf-8"
        )
        (LOCAL / f"biwi-{split}-raw-head.json").write_text(json.dumps(observed), encoding="utf-8")
        checkpoint(
            {
                "id": f"H04_{split.upper()}",
                "status": "MEASURED",
                "identities": len(subjects),
                "macro_F1": result["metrics"]["macro_f1_supported_classes"],
                "CI95": result["subject_cluster_bootstrap95"],
                "pitch_yaw_roll_MAE": result["pitch_yaw_roll_MAE_available"],
                "evidence": f"optimization-pass-03/head-biwi-{split}.json",
            },
            (
                "Review BIWI measured cross-identity result without tuning final; "
                "reuse cached face detections for an independently frozen "
                "verification protocol."
            ),
        )
        print(
            {
                "split": split,
                "identities": len(subjects),
                "macro_F1": result["metrics"]["macro_f1_supported_classes"],
                "CI95": result["subject_cluster_bootstrap95"],
                "MAE": result["pitch_yaw_roll_MAE_available"],
                "unavailable": result["unavailable_counted_UNKNOWN"],
            },
            flush=True,
        )
    finally:
        detector.close()
        model.close()
        if monitor.thread.is_alive():
            monitor.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=["development", "final"])
    main(parser.parse_args().split)
