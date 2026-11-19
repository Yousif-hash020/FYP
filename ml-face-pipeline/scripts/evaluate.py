"""Bounded real CPU/CUDA image/video/parity measurements. No acceptance shortcut."""

import argparse
import gc
import hashlib
import json
import statistics
import threading
import time
from collections import Counter
from itertools import pairwise
from uuid import uuid4

import cv2
import numpy as np
import psutil
import torch
from bootstrap import ROOT

from neuroproctor_face import FacePipeline, SessionRef
from neuroproctor_face.detection import DlibDetector, DlibLandmarks, YuNetDetector
from neuroproctor_face.evaluation import directional_metrics
from neuroproctor_face.pad import MiniFASPad

VIDEOS = ROOT.parent / ".local_ai_staging/sania_surveillance/test_videos"


def stats(values):
    return (
        {
            "samples": len(values),
            "mean_ms": statistics.mean(values),
            "p50_ms": float(np.percentile(values, 50)),
            "p95_ms": float(np.percentile(values, 95)),
            "fps_inverse_mean": 1000 / statistics.mean(values),
        }
        if values
        else None
    )


def count_label(count):
    return ("NO_FACE", "ONE_FACE", "MULTIPLE_FACES")[min(count, 2)]


def direction_changes(results, module, key):
    values = [row[module].get(key, "UNKNOWN") for row in results]
    return {
        "transitions_including_unknown": sum(a != b for a, b in pairwise(values)),
        "known_to_known_transitions": sum(
            a != b and "UNKNOWN" not in (a, b) for a, b in pairwise(values)
        ),
        "unknown_frames": values.count("UNKNOWN"),
        "accuracy_measured": False,
    }


class Monitor:
    def __init__(self):
        self.stop = threading.Event()
        self.ram = []
        self.device_memory = []
        self.gpu_util = []
        self.nvml = None
        try:
            import pynvml

            pynvml.nvmlInit()
            self.nvml = pynvml
            self.handle = pynvml.nvmlDeviceGetHandleByIndex(0)
        except Exception:
            self.nvml = None
        self.thread = threading.Thread(target=self.sample, daemon=True)
        self.thread.start()

    def sample(self):
        process = psutil.Process()
        while not self.stop.is_set():
            self.ram.append(process.memory_info().rss)
            if self.nvml:
                self.device_memory.append(self.nvml.nvmlDeviceGetMemoryInfo(self.handle).used)
                self.gpu_util.append(self.nvml.nvmlDeviceGetUtilizationRates(self.handle).gpu)
            self.stop.wait(0.1)

    def close(self):
        self.stop.set()
        self.thread.join(2)
        if self.nvml:
            self.nvml.nvmlShutdown()
        return {
            "process_peak_sampled_rss_bytes": max(self.ram, default=0),
            "process_first_sampled_rss_bytes": self.ram[0] if self.ram else None,
            "process_last_sampled_rss_bytes": self.ram[-1] if self.ram else None,
            "whole_device_peak_sampled_used_bytes": max(self.device_memory, default=None),
            "whole_device_peak_sampled_gpu_percent": max(self.gpu_util, default=None),
            "sampling_interval_ms": 100,
            "nvml_available": self.nvml is not None,
        }


def main(run_id):
    if not run_id.isalnum():
        raise ValueError("Alphanumeric run identifier required")
    output = ROOT / f"reports/evaluation-{run_id}.json"
    if output.exists():
        raise ValueError("Preserve previous evaluation runs")
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    if not torch.cuda.is_available():
        raise RuntimeError("GPU evaluation pending; no CUDA available")
    free, total = torch.cuda.mem_get_info()
    if free < 512 * 1024 * 1024:
        raise RuntimeError("GPU busy; continue CPU development without taking other jobs")
    torch.cuda.set_per_process_memory_fraction(0.25)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    monitor = Monitor()
    started = time.perf_counter()
    process = psutil.Process()
    cpu_before = process.cpu_times()
    labels_path = ROOT / "evaluation/demo-face-count-labels.json"
    labels = json.loads(labels_path.read_text(encoding="utf-8"))
    frames = []
    media = {}
    decode_failures = []
    for row in labels["samples"]:
        path = VIDEOS / row["video"]
        media[row["video"]] = {
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "bytes": path.stat().st_size,
        }
        capture = cv2.VideoCapture(str(path))
        capture.set(cv2.CAP_PROP_POS_FRAMES, row["frame"])
        ok, image = capture.read()
        capture.release()
        if not ok:
            raise ValueError("Frozen visually labeled frame no longer decodes")
        frames.append(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
    reference = YuNetDetector(ROOT / ".local/yunet.onnx", device="opencv")
    references = [reference.detect(frame) for frame in frames]
    report = {
        "client_date": "2026-10-30",
        "run_id": run_id,
        "dataset": "LOCAL_UPSTREAM_SCREEN_DEMO_FACE_COUNT_LABELS",
        "label_manifest_sha256": hashlib.sha256(labels_path.read_bytes()).hexdigest(),
        "representative_independent_acceptance_set": False,
        "label_limitations": labels["limitations"],
        "media": media,
        "models": {},
        "videos": [],
        "exports": [],
        "model_acceptance": False,
        "production_accepted": False,
        "training_performed": False,
        "directional_human_metrics": None,
        "identity_TAR_FAR_FRR_EER": None,
        "PAD_APCER_BPCER_ACER": None,
        "face_box_AP_precision_recall": None,
    }
    modes = [
        ("opencv_cpu", "opencv", False, False),
        ("torch_cpu", "cpu", False, False),
        ("torch_cuda", "cuda", False, False),
        ("script_cuda", "cuda", True, False),
        ("script_cuda_fp16", "cuda", True, True),
        ("dlib_hog_cpu", "hog", False, False),
    ]
    for name, device, compiled, half in modes:
        tick = time.perf_counter()
        torch.cuda.reset_peak_memory_stats()
        detector = (
            DlibDetector()
            if device == "hog"
            else YuNetDetector(
                ROOT / ".local/yunet.onnx", device=device, compiled=compiled, half=half
            )
        )
        startup = (time.perf_counter() - tick) * 1000
        detector.detect(frames[1])
        detector.detect(frames[1])
        times = []
        counts = []
        box_errors = []
        score_errors = []
        stage_times = {}
        for index, frame in enumerate(frames):
            tick = time.perf_counter()
            faces = detector.detect(frame)
            times.append((time.perf_counter() - tick) * 1000)
            for stage, value in getattr(detector, "last_timings_ms", {}).items():
                stage_times.setdefault(stage, []).append(value)
            counts.append(len(faces))
            if device != "hog" and len(faces) == len(references[index]):
                for face, expected in zip(faces, references[index], strict=True):
                    box_errors.append(
                        float(np.max(np.abs(np.subtract(face["bbox"], expected["bbox"]))))
                    )
                    score_errors.append(abs(face["confidence"] - expected["confidence"]))
        classes = ["NO_FACE", "ONE_FACE", "MULTIPLE_FACES"]
        count_metrics = directional_metrics(
            [count_label(row["faces"]) for row in labels["samples"]],
            [count_label(count) for count in counts],
            classes,
        )
        report["models"][name] = {
            "startup_ms": startup,
            "actual_device": "cpu" if detector.device == "opencv" else detector.device,
            "cuda_fallbacks": getattr(detector, "fallbacks", 0),
            "latency": stats(times),
            "stage_latency": {k: stats(v) for k, v in stage_times.items()},
            "face_counts": counts,
            "face_count_classification_only": count_metrics,
            "box_ground_truth_available": False,
            "max_box_difference_from_opencv_pixels": max(box_errors, default=None),
            "max_score_difference_from_opencv": max(score_errors, default=None),
            "same_counts_as_opencv": counts == list(map(len, references))
            if device != "hog"
            else None,
            "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
            "experimental_model_qualified": False,
        }
        if name == "script_cuda":
            export = ROOT / f".local/yunet-cuda-fp32-{run_id}.pt"
            detector.model.save(str(export))
            sample = torch.from_numpy(
                np.random.default_rng(41).uniform(0, 255, (1, 3, 320, 320)).astype(np.float32)
            ).cuda()
            with torch.inference_mode():
                native = detector.model(sample)
                loaded = torch.jit.load(str(export), map_location="cuda").eval()
                again = loaded(sample)
            error = max(
                float((a - b).abs().max().item()) for a, b in zip(native, again, strict=True)
            )
            assert error < 1e-5
            report["exports"].append(
                {
                    "format": "TORCHSCRIPT_CUDA_FP32_FIXED_1x3x320x320",
                    "path": ".local/" + export.name,
                    "sha256": hashlib.sha256(export.read_bytes()).hexdigest(),
                    "bytes": export.stat().st_size,
                    "max_reload_error": error,
                    "cpu_portability_tested": False,
                }
            )
            del sample, native, loaded, again
        closer = getattr(detector, "close", None)
        if closer:
            closer()
        del detector
        gc.collect()
        torch.cuda.empty_cache()
    # One predictor load reused by all head/eye modules and both isolated sessions.
    tick = time.perf_counter()
    landmarks = DlibLandmarks(
        ROOT.parent
        / ".local_ai_staging/sania_surveillance/original_models"
        / "shape_predictor_68_face_landmarks.dat"
    )
    report["landmark_startup_ms"] = (time.perf_counter() - tick) * 1000
    detector = YuNetDetector(ROOT / ".local/yunet.onnx", compiled=True)
    keys = [SessionRef(uuid4(), uuid4(), uuid4()) for _ in range(2)]
    pipeline = FacePipeline(
        detector,
        landmarks,
        authorize=lambda scope: scope in keys,
        sample_interval_ms=0,
        emit_temporal=True,
    )
    for video_index, name in enumerate(["headpose-detection.mp4", "gaze-detection.mp4"]):
        capture = cv2.VideoCapture(str(VIDEOS / name))
        fps = capture.get(cv2.CAP_PROP_FPS)
        wanted = [*range(32, 450, 6)]
        timings = {}
        counts = Counter()
        heads = Counter()
        eyes = Counter()
        landmark_frames = 0
        events = []
        calibration_requests = 0
        results = []
        tick = time.perf_counter()
        for index in wanted:
            capture.set(cv2.CAP_PROP_POS_FRAMES, index)
            ok, image = capture.read()
            if not ok:
                decode_failures.append({"video": name, "frame": index})
                continue
            # Explicit offline calibration trigger, not a neutral-pose ground-truth label.
            if index >= 97 and not calibration_requests:
                pipeline.request_calibration(keys[video_index])
                calibration_requests += 1
            result = pipeline.process_frame(
                cv2.cvtColor(image, cv2.COLOR_BGR2RGB), keys[video_index], int(index / fps * 1000)
            )
            counts[str(result["face"]["count"])] += 1
            landmark_frames += int(result["landmarks"]["available"])
            heads[result["head_pose"]["direction"]] += 1
            eyes[result["eye_direction"]["direction"]] += 1
            for module, value in result["timings_ms"].items():
                timings.setdefault(module, []).append(value)
            events.extend(result["observations"])
            results.append(result)
            if time.perf_counter() - started > 180:
                raise TimeoutError("Three-minute evaluation limit reached")
        capture.release()
        state = pipeline.sessions[keys[video_index]]
        report["videos"].append(
            {
                "video": name,
                "requested_frames": len(wanted),
                "processed_frames": len(results),
                "face_count_distribution": dict(counts),
                "landmark_frames": landmark_frames,
                "head_direction_distribution": dict(heads),
                "eye_direction_distribution": dict(eyes),
                "head_stability": {
                    key: direction_changes(results, "head_pose", key)
                    for key in ("raw_direction", "direction")
                },
                "eye_stability": {
                    key: direction_changes(results, "eye_direction", key)
                    for key in ("raw_direction", "direction")
                },
                "calibration_requests": calibration_requests,
                "calibrated_at_end": state.pose.baseline is not None,
                "module_latency": {k: stats(v) for k, v in timings.items()},
                "wall_seconds": time.perf_counter() - tick,
                "media_sampling": "one of six prerecorded frames, no real-time clock pacing",
                "diagnostic_observations": events,
                "human_accuracy_measured": False,
                "process_rss_after_video_bytes": process.memory_info().rss,
                "actual_face_device": detector.device,
                "cuda_fallbacks": detector.fallbacks,
            }
        )
        # Preserve diagnostic metadata only; no media, crops or embeddings.
        (ROOT / f"reports/video-{run_id}-{video_index}.json").write_text(
            json.dumps(results, indent=2) + "\n", encoding="utf-8"
        )
    pipeline.close()
    assert not pipeline.sessions
    # Actual pretrained PAD run on both devices. Demos carry no PAD ground truth.
    box = references[1][0]["bbox"]
    report["pad_functional"] = {}
    for device in ("cpu", "cuda"):
        model = MiniFASPad(ROOT / ".local/minifas-v2.pth", device=device)
        values = []
        answer = None
        for _ in range(12):
            tick = time.perf_counter()
            answer = model.diagnose(frames[1], box)
            values.append((time.perf_counter() - tick) * 1000)
        report["pad_functional"][device] = {
            "latency": stats(values[2:]),
            "output": answer,
            "accuracy": None,
        }
        model.close()
    report["decode_failures"] = decode_failures
    report["resources"] = monitor.close()
    report["elapsed_seconds"] = time.perf_counter() - started
    after = process.cpu_times()
    report["process_cpu_percent_of_one_core"] = (
        100
        * ((after.user - cpu_before.user) + (after.system - cpu_before.system))
        / report["elapsed_seconds"]
    )
    report["live_gpu_optimization_recommendation"] = "MEASURED_CANDIDATE_ONLY_NO_MODEL_PROMOTION"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "report": str(output),
                "models": list(report["models"]),
                "elapsed_seconds": report["elapsed_seconds"],
                "video_frames": sum(v["processed_frames"] for v in report["videos"]),
                "acceptance": False,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    main(parser.parse_args().run_id)
