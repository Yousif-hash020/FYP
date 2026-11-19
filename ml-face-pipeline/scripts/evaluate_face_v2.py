"""Development-selected detector comparison; fresh final is opened exactly once."""

import argparse
import json
import time

import cv2
import numpy as np
import torch
from evaluate import Monitor, stats
from study_v2 import LOCAL, REPORT, ROOT, assert_v1, load, save, sha

from neuroproctor_face.accuracy import detection_metrics
from neuroproctor_face.detection import YuNetDetector
from neuroproctor_face.scrfd import SCRFDDetector


def create(configuration, threshold=0.05):
    config = dict(configuration)
    kind = config.pop("model")
    return (
        YuNetDetector(ROOT / ".local/yunet.onnx", threshold=threshold, compiled=True, **config)
        if kind == "yunet"
        else SCRFDDetector(LOCAL / "scrfd-10g.onnx", threshold=threshold, **config)
    )


def main(split):
    if (REPORT / f"face-{split}.json").exists():
        raise ValueError("Preserve existing comparison")
    assert_v1()
    if torch.cuda.mem_get_info()[0] < 1024**3:
        raise RuntimeError("GPU busy; preserve concurrent jobs")
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.set_per_process_memory_fraction(0.35)
    torch.backends.cudnn.allow_tf32 = False
    plan = load("wider-selection.json")
    files = {r["id"]: r for r in load("wider-files.json")}
    rows = [r for r in plan["records"] if r["split"] == split]
    truth = {}
    for row in rows:
        valid, ignored = [], []
        for b in row["boxes_xywh_attributes"]:
            x, y, w, h = b[:4]
            if min(w, h) > 0:
                (ignored if b[7] else valid).append([x, y, x + w, y + h])
        truth[row["id"]] = {"valid": valid, "ignore": ignored}
    if split == "development":
        if (REPORT / "face-final.json").exists():
            raise ValueError("No further selection after final test")
        configs = [
            {"model": "yunet", "input_size": 320, "maximum_detections": 32},
            {"model": "yunet", "input_size": 960, "maximum_detections": 512},
            {"model": "scrfd", "input_size": 640, "maximum_detections": 512},
            {"model": "scrfd", "input_size": 960, "maximum_detections": 512},
        ]
    else:
        configs = [load("face-choice.json")["configuration"]]
    monitor = Monitor()
    results, options = [], []
    for config in configs:
        torch.cuda.reset_peak_memory_stats()
        start = time.perf_counter()
        model = create(config)
        startup = (time.perf_counter() - start) * 1000
        predictions, latencies, errors = {}, [], []
        for row in rows:
            path = LOCAL / files[row["id"]]["path"]
            if sha(path) != files[row["id"]]["sha256"]:
                raise ValueError("Image integrity mismatch")
            rgb = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
            tick = time.perf_counter()
            try:
                predictions[row["id"]] = model.detect(rgb)
            except (ValueError, RuntimeError, cv2.error) as error:
                predictions[row["id"]] = []
                errors.append(
                    {"id": row["id"], "error_type": type(error).__name__, "counted_as_misses": True}
                )
            latencies.append((time.perf_counter() - tick) * 1000)
        thresholds = (
            [0.3, 0.5, 0.7] if split == "development" else [load("face-choice.json")["threshold"]]
        )
        metrics = {str(t): detection_metrics(truth, predictions, threshold=t) for t in thresholds}
        for t in thresholds:
            options.append(
                {
                    "configuration": config,
                    "threshold": t,
                    "development_f1": metrics[str(t)]["f1"],
                    "p95_ms": stats(latencies)["p95_ms"],
                }
            )
        tag = f"{config['model']}-{config['input_size']}-{config['maximum_detections']}"
        (LOCAL / f"face-{split}-{tag}-predictions.json").write_text(
            json.dumps(predictions), encoding="utf-8"
        )
        result = {
            "configuration": config,
            "thresholds": metrics,
            "startup_ms": startup,
            "latency": stats(latencies),
            "actual_device": model.device,
            "fallbacks": model.fallbacks,
            "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
            "model_id": model.model_id,
            "failures_counted_as_misses": errors,
        }
        results.append(result)
        print(
            json.dumps(
                {"split": split, "model": tag, "f1": {t: m["f1"] for t, m in metrics.items()}}
            ),
            flush=True,
        )
        model.close()
    resources = monitor.close()
    report = {
        "split": split,
        "images": len(rows),
        "selection_sha256": sha(REPORT / "wider-selection.json"),
        "results": results,
        "resources": resources,
        "application_enabled": False,
    }
    if split == "development":
        chosen = max(options, key=lambda o: (o["development_f1"], -o["p95_ms"]))
        save(
            "face-choice.json",
            {
                **chosen,
                "selected_before_final_inference": True,
                "selection": "maximum development F1, latency breaks ties",
                "trained": False,
            },
        )
    else:
        # Resample event groups, retaining all faces per selected image.
        threshold = load("face-choice.json")["threshold"]
        grouped = {}
        for row in rows:
            k = row["id"]
            m = (
                detection_metrics({k: truth[k]}, {k: predictions[k]}, threshold=threshold)
                if truth[k]["valid"]
                else None
            )
            if m is not None:
                counts = np.array([m["true_positives"], m["false_positives"], m["false_negatives"]])
                grouped[row["group"]] = grouped.get(row["group"], np.zeros(3)) + counts
        a = np.array(list(grouped.values()))
        rng = np.random.default_rng(20261031)
        boot = a[rng.integers(0, len(a), (2000, len(a)))].sum(axis=1)
        f1 = 2 * boot[:, 0] / np.maximum(1, 2 * boot[:, 0] + boot[:, 1] + boot[:, 2])
        report["event_bootstrap_f1_95"] = np.quantile(f1, [0.025, 0.975]).tolist()
        report["event_bootstrap_groups"] = len(a)
    save(f"face-{split}.json", report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["development", "final"], required=True)
    main(parser.parse_args().split)
