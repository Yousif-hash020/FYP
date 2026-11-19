"""Fresh-subject head-pose study; development-only conventions/crop/thresholds."""

import argparse
import itertools
import time

import cv2
import numpy as np
import torch
from evaluate import Monitor, stats
from study_v2 import LOCAL, REPORT, assert_v1, load, save, sha

from neuroproctor_face.evaluation import directional_metrics
from neuroproctor_face.geometry import PoseConfig, PoseState
from neuroproctor_face.learned import LearnedHeadPose
from neuroproctor_face.scrfd import SCRFDDetector

CLASSES = ["FORWARD", "LEFT", "RIGHT", "UP", "DOWN", "TILTED", "UNKNOWN"]


def label(row):
    pan, tilt = row["pan"], row["tilt"]
    return (
        "RIGHT"
        if pan >= 20
        else "LEFT"
        if pan <= -20
        else "UP"
        if tilt >= 15
        else "DOWN"
        if tilt <= -15
        else "FORWARD"
    )


def score(rows, configuration):
    state = PoseState(PoseConfig(smoothing_frames=1, **configuration["thresholds"]))
    refs = {r["subject"]: r["angles"] for r in rows if r["pan"] == r["tilt"] == 0}
    truth, predicted, records, errors = [], [], [], []
    for row in rows:
        if row["pan"] == row["tilt"] == 0:
            continue
        base = refs.get(row["subject"])
        angles = row["angles"]
        relative = (
            None
            if base is None or angles is None
            else (np.array(angles) - base) * configuration["axis_signs"]
        )
        direction = state.direction(relative)
        truth.append(label(row))
        predicted.append(direction)
        if relative is not None:
            errors.append([abs(relative[0] + row["tilt"]), abs(relative[1] - row["pan"])])
        records.append(
            {
                "id": row["id"],
                "subject": row["subject"],
                "reference": label(row),
                "predicted": direction,
                "angles": angles,
                "relative": None if relative is None else relative.tolist(),
            }
        )
    return {
        "metrics": directional_metrics(truth, predicted, CLASSES),
        "pitch_yaw_MAE_nominal": np.mean(errors, axis=0).tolist() if errors else None,
        "records": records,
        "references_excluded": True,
        "angle_samples": len(errors),
    }


def main(split):
    assert_v1()
    if (REPORT / f"head-{split}.json").exists():
        raise ValueError("Preserve head evidence")
    if torch.cuda.mem_get_info()[0] < 1024**3:
        raise RuntimeError("GPU busy")
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.set_per_process_memory_fraction(0.4)
    rows = [r for r in load("pointing-selection.json")["records"] if r["split"] == split]
    if split == "development":
        save(
            "head-protocol.json",
            {
                "candidate": "pinned 6DRepNet deploy, no fine-tuning",
                "crops": [0.15, 0.3],
                "axis_signs": "Choose pitch/yaw signs on development only",
                "thresholds": {"yaw": [15, 20, 25], "pitch": [10, 15, 20], "roll": [20, 30]},
                "gate": (
                    "macroF1>=.80 on supported nominal directions; TILTED/UNKNOWN "
                    "require additional independent labels"
                ),
                "neutral_references": "same-person, excluded from probe metrics",
                "final_subjects": [7, 9, 10],
                "no_precise_angular_ground_truth": True,
            },
        )
        margins = [0.15, 0.3]
    else:
        margins = [load("head-choice.json")["margin"]]
    detector = SCRFDDetector(LOCAL / "scrfd-10g.onnx", input_size=640, threshold=0.3)
    monitor = Monitor()
    outputs = []
    options = []
    for margin in margins:
        start = time.perf_counter()
        model = LearnedHeadPose(LOCAL / "6drepnet-hf.pth", margin=margin)
        startup = (time.perf_counter() - start) * 1000
        results = []
        times = []
        for row in rows:
            path = LOCAL / row["path"]
            if sha(path) != row["sha256"]:
                raise ValueError("Head image hash changed")
            rgb = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
            tick = time.perf_counter()
            faces = detector.detect(rgb)
            angles = model.estimate(rgb, faces[0]["bbox"]) if len(faces) == 1 else None
            times.append((time.perf_counter() - tick) * 1000)
            results.append({**row, "angles": None if angles is None else angles.tolist()})
        if split == "development":
            for pitch_sign, yaw_sign, yaw, pitch, roll in itertools.product(
                [-1, 1], [-1, 1], [15, 20, 25], [10, 15, 20], [20, 30]
            ):
                config = {
                    "margin": margin,
                    "axis_signs": [pitch_sign, yaw_sign, 1],
                    "thresholds": {
                        "yaw_threshold": yaw,
                        "pitch_threshold": pitch,
                        "roll_threshold": roll,
                    },
                }
                metrics = score(results, config)
                options.append(
                    {**config, "development_f1": metrics["metrics"]["macro_f1_supported_classes"]}
                )
            outputs.append(
                {
                    "margin": margin,
                    "raw_records": results,
                    "latency": stats(times),
                    "startup_ms": startup,
                }
            )
        else:
            outputs.append(
                {
                    **score(results, load("head-choice.json")),
                    "latency": stats(times),
                    "startup_ms": startup,
                    "model_device": model.device,
                    "fallbacks": model.fallbacks,
                    "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
                }
            )
        model.close()
    if split == "development":
        chosen = max(options, key=lambda r: r["development_f1"])
        save("head-choice.json", {**chosen, "frozen_before_final": True})
        print(chosen, flush=True)
    detector.close()
    save(
        f"head-{split}.json",
        {
            "split": split,
            "results": outputs,
            "resources": monitor.close(),
            "model_sha256": sha(LOCAL / "6drepnet-hf.pth"),
            "production_accepted": False,
        },
    )
    if split == "final":
        print(outputs[0]["metrics"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["development", "final"], required=True)
    main(parser.parse_args().split)
