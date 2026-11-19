"""Bounded real-video resolution, dual-instance and memory measurements."""

import concurrent.futures
import hashlib
import json
import time
from uuid import uuid4

import cv2
import numpy as np
import psutil
import torch
from bootstrap import ROOT
from evaluate import Monitor, stats

from neuroproctor_face import FacePipeline, SessionRef
from neuroproctor_face.detection import DlibLandmarks, YuNetDetector

REPORT = ROOT / "reports/independent-v1"


def create(size, threshold):
    key = SessionRef(uuid4(), uuid4(), uuid4())
    return key, FacePipeline(
        YuNetDetector(
            ROOT / ".local/yunet.onnx", input_size=size, threshold=threshold, compiled=True
        ),
        DlibLandmarks(
            ROOT.parent
            / ".local_ai_staging/sania_surveillance/original_models"
            / "shape_predictor_68_face_landmarks.dat"
        ),
        authorize=lambda scope: scope == key,
        sample_interval_ms=0,
    )


def letterbox(rgb, width, height):
    scale = min(width / rgb.shape[1], height / rgb.shape[0])
    w, h = round(rgb.shape[1] * scale), round(rgb.shape[0] * scale)
    result = np.zeros((height, width, 3), np.uint8)
    x, y = (width - w) // 2, (height - h) // 2
    result[y : y + h, x : x + w] = cv2.resize(rgb, (w, h))
    return result


def main():
    output = REPORT / "gpu-benchmark.json"
    if output.exists():
        raise ValueError("Preserve benchmark evidence")
    if not torch.cuda.is_available() or torch.cuda.mem_get_info()[0] < 1024**3:
        raise RuntimeError("Wait for available GPU; do not disrupt another job")
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.set_per_process_memory_fraction(0.25)
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cuda.matmul.allow_tf32 = False
    choice = json.loads((REPORT / "face-choice.json").read_text())
    video = ROOT / ".local/independent-v1/Example-Person08.mpg"
    capture = cv2.VideoCapture(str(video))
    if not capture.isOpened():
        raise ValueError("Independent publisher video not acquired/decodable")
    fps = capture.get(cv2.CAP_PROP_FPS)
    frames = []
    # Bound decoded RAM and sample throughout the clip, without seeking every frame.
    total = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    step = max(1, total // 180)
    index = 0
    while len(frames) < 180:
        ok, bgr = capture.read()
        if not ok:
            break
        if index % step == 0:
            frames.append((index, cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)))
        index += 1
    capture.release()
    if len(frames) < 30:
        raise ValueError("Insufficient independent video frames")
    monitor = Monitor()
    process = psutil.Process()
    before = process.cpu_times()
    started = time.perf_counter()
    report = {
        "gpu": torch.cuda.get_device_name(),
        "vram_total_bytes": torch.cuda.get_device_properties(0).total_memory,
        "video_sha256": hashlib.sha256(video.read_bytes()).hexdigest(),
        "video_frames_decoded": index,
        "video_sampled_frames": len(frames),
        "source_fps": fps,
        "angle_or_gaze_ground_truth": False,
        "measurements": [],
        "production_capacity_claim": False,
    }
    for size, threshold in [(320, 0.7), (choice["input_size"], choice["threshold"])]:
        for width, height in [(640, 480), (1280, 720)]:
            torch.cuda.reset_peak_memory_stats()
            tick = time.perf_counter()
            key, runtime = create(size, threshold)
            startup = (time.perf_counter() - tick) * 1000
            module_times, errors, quality = {}, 0, {}
            tick = time.perf_counter()
            for sequence, (_, rgb) in enumerate(frames):
                prepared = letterbox(rgb, width, height)
                result = runtime.process_frame(prepared, key, sequence * 100)
                errors += result["status"] == "UNAVAILABLE"
                name = result["face"]["quality"]
                quality[name] = quality.get(name, 0) + 1
                for name, value in result["timings_ms"].items():
                    module_times.setdefault(name, []).append(value)
            wall = time.perf_counter() - tick
            report["measurements"].append(
                {
                    "input_frame": [width, height],
                    "detector_size": size,
                    "threshold": threshold,
                    "startup_ms": startup,
                    "module_latency": {k: stats(v) for k, v in module_times.items()},
                    "wall_frames_per_second_including_resize": len(frames) / wall,
                    "wall_seconds": wall,
                    "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
                    "quality_counts": quality,
                    "unavailable_frames": errors,
                    "actual_device": runtime.detector.device,
                    "cuda_fallbacks": runtime.detector.fallbacks,
                    "cold_first_call_included": True,
                }
            )
            runtime.close()
            print(
                json.dumps({"size": size, "frame": [width, height], "fps": len(frames) / wall}),
                flush=True,
            )
    # Two independent model/predictor instances/scopes; explicitly not 30-stream capacity.
    instances = [create(choice["input_size"], choice["threshold"]) for _ in range(2)]
    dual_count = min(60, len(frames))
    torch.cuda.reset_peak_memory_stats()
    tick = time.perf_counter()

    def run(instance):
        key, runtime = instance
        times = []
        for sequence, (_, rgb) in enumerate(frames[:dual_count]):
            result = runtime.process_frame(letterbox(rgb, 640, 480), key, sequence * 100)
            assert result["session_id"] == str(key.session_id) and len(runtime.sessions) == 1
            times.append(result["timings_ms"]["combined"])
        return stats(times)

    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        dual = list(pool.map(run, instances))
    wall = time.perf_counter() - tick
    report["dual_instance"] = {
        "instances": 2,
        "frames_per_instance": dual_count,
        "latencies": dual,
        "aggregate_wall_fps": 2 * dual_count / wall,
        "wall_seconds": wall,
        "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
        "actual_devices": [runtime.detector.device for _, runtime in instances],
        "cuda_fallbacks": [runtime.detector.fallbacks for _, runtime in instances],
        "isolated_scope_checks_passed": True,
    }
    for _, runtime in instances:
        runtime.close()
        assert not runtime.sessions
    # A short steady inference loop, with warm baseline and allocator readings.
    key, runtime = create(choice["input_size"], choice["threshold"])
    frame = letterbox(frames[len(frames) // 2][1], 640, 480)
    for i in range(10):
        runtime.process_frame(frame, key, i * 100)
    rss, allocated, samples = [], [], 0
    tick = time.perf_counter()
    while time.perf_counter() - tick < 15:
        runtime.process_frame(frame, key, (samples + 10) * 100)
        samples += 1
        if samples % 10 == 0:
            rss.append(process.memory_info().rss)
            allocated.append(torch.cuda.memory_allocated())
    report["short_memory_loop"] = {
        "seconds": time.perf_counter() - tick,
        "frames": samples,
        "warm_sampled_rss_first_last_peak_bytes": [rss[0], rss[-1], max(rss)],
        "warm_torch_allocated_first_last_peak_bytes": [allocated[0], allocated[-1], max(allocated)],
        "long_term_leak_freedom_established": False,
    }
    runtime.close()
    # Save/reload the chosen fixed-input export with actual numerical parity.
    detector = YuNetDetector(
        ROOT / ".local/yunet.onnx", input_size=choice["input_size"], compiled=True
    )
    export = ROOT / f".local/yunet-cuda-fp32-independent-{choice['input_size']}.pt"
    detector.model.save(str(export))
    value = torch.zeros((1, 3, choice["input_size"], choice["input_size"]), device="cuda")
    with torch.inference_mode():
        expected = detector.model(value)
        reloaded = torch.jit.load(str(export), map_location="cuda").eval()(value)
    error = max(float((a - b).abs().max()) for a, b in zip(expected, reloaded, strict=True))
    assert error < 1e-5
    report["export"] = {
        "path": export.relative_to(ROOT).as_posix(),
        "sha256": hashlib.sha256(export.read_bytes()).hexdigest(),
        "bytes": export.stat().st_size,
        "input_size": choice["input_size"],
        "max_reload_error": error,
        "cpu_portability_tested": False,
    }
    del value, expected, reloaded
    detector.close()
    report["resources"] = monitor.close()
    after = process.cpu_times()
    report["elapsed_seconds"] = time.perf_counter() - started
    report["cpu_percent_of_one_core"] = (
        100
        * ((after.user - before.user) + (after.system - before.system))
        / report["elapsed_seconds"]
    )
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps({"report": output.name, "total_seconds": report["elapsed_seconds"]}), flush=True
    )


if __name__ == "__main__":
    main()
