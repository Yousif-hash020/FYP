"""Matched publisher video benchmarks; no angle/gaze accuracy inferred from video."""

import concurrent.futures
import time
from uuid import uuid4

import cv2
import psutil
import torch
from benchmark_independent import letterbox
from evaluate import Monitor, stats
from study_v2 import DATA1, LOCAL, REPORT, ROOT, load, save, sha

from neuroproctor_face import FacePipeline, SessionRef
from neuroproctor_face.detection import DlibLandmarks, YuNetDetector
from neuroproctor_face.geometry import PoseConfig
from neuroproctor_face.landmarks import FANLandmarks
from neuroproctor_face.learned import LearnedGaze, LearnedHeadPose
from neuroproctor_face.scrfd import SCRFDDetector


def create(profile):
    if profile == "legacy":
        return FacePipeline(
            YuNetDetector(ROOT / ".local/yunet.onnx", compiled=True),
            DlibLandmarks(
                ROOT.parent
                / (
                    ".local_ai_staging/sania_surveillance/original_models/"
                    "shape_predictor_68_face_landmarks.dat"
                )
            ),
            authorize=lambda s: isinstance(s, SessionRef),
            sample_interval_ms=0,
        )
    head, gaze = None, None
    choice = load("head-choice.json")
    if profile == "all_research":
        head = LearnedHeadPose(
            LOCAL / "6drepnet-hf.pth", margin=choice["margin"], axis_signs=choice["axis_signs"]
        )
        eye = load("gaze-choice.json")
        gaze = LearnedGaze(
            LOCAL / "l2cs-gaze360.pth", axis_order=eye["order"], axis_signs=eye["signs"]
        )
    return FacePipeline(
        SCRFDDetector(LOCAL / "scrfd-10g.onnx", threshold=0.3),
        FANLandmarks(LOCAL / "2dfan.pth"),
        authorize=lambda s: isinstance(s, SessionRef),
        sample_interval_ms=0,
        pose_config=PoseConfig(**choice["thresholds"]),
        head_estimator=head,
        gaze_estimator=gaze,
    )


def main():
    if (REPORT / "gpu-benchmark.json").exists():
        raise ValueError("Preserve benchmark")
    if not torch.cuda.is_available() or torch.cuda.mem_get_info()[0] < 1800 * 1024**2:
        raise RuntimeError("GPU busy; do not disrupt other jobs")
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.set_per_process_memory_fraction(0.55)
    torch.backends.cudnn.allow_tf32 = False
    video = DATA1 / "Example-Person08.mpg"
    cap = cv2.VideoCapture(str(video))
    source_fps = cap.get(cv2.CAP_PROP_FPS)
    step = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) // 180)
    frames = []
    index = 0
    while len(frames) < 180:
        ok, bgr = cap.read()
        if not ok:
            break
        if index % step == 0:
            frames.append(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
        index += 1
    cap.release()
    assert len(frames) == 180
    monitor = Monitor()
    process = psutil.Process()
    cpu_start = process.cpu_times()
    start = time.perf_counter()
    results = []
    for profile in ["legacy", "scrfd_fan", "all_research"]:
        for width, height in [(640, 480), (1280, 720)]:
            torch.cuda.reset_peak_memory_stats()
            tick = time.perf_counter()
            pipeline = create(profile)
            loading = (time.perf_counter() - tick) * 1000
            key = SessionRef(uuid4(), uuid4(), uuid4())
            pipeline.request_calibration(key)
            stages = {}
            states = {}
            models = {}
            tick = time.perf_counter()
            for i, frame in enumerate(frames):
                result = pipeline.process_frame(letterbox(frame, width, height), key, i * 100)
                assert result["error"] is None, result
                models = result["models"]
                for name, value in result["timings_ms"].items():
                    stages.setdefault(name, []).append(value)
                quality = result["face"]["quality"]
                states[quality] = states.get(quality, 0) + 1
            elapsed = time.perf_counter() - tick
            row = {
                "profile": profile,
                "resolution": [width, height],
                "frames": len(frames),
                "wall_fps_including_resize": len(frames) / elapsed,
                "startup_ms": loading,
                "stage_latency_ms": {k: stats(v) for k, v in stages.items()},
                "quality_states": states,
                "models_last_frame": models,
                "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
                "fallbacks": {"face": pipeline.detector.fallbacks},
                "cold_first_call_included": True,
            }
            results.append(row)
            print(
                {k: row[k] for k in ["profile", "resolution", "wall_fps_including_resize"]},
                flush=True,
            )
            pipeline.close()
    # Shared bounded model instance, two separate scope/calibration states, RLock serialization.
    pipeline = create("all_research")
    keys = [SessionRef(uuid4(), uuid4(), uuid4()) for _ in range(2)]
    for key in keys:
        pipeline.request_calibration(key)

    def run(key):
        for i, frame in enumerate(frames[:60]):
            pipeline.process_frame(letterbox(frame, 640, 480), key, i * 100)

    tick = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        list(pool.map(run, keys))
    dual = {
        "streams": 2,
        "model_instances": 1,
        "model_lock_serializes_inference": True,
        "frames_per_stream": 60,
        "aggregate_fps": 120 / (time.perf_counter() - tick),
        "independent_session_states": len(pipeline.sessions) == 2,
        "not_30_student_capacity": True,
    }
    key = keys[0]
    warm = []
    tick = time.perf_counter()
    i = 0
    while time.perf_counter() - tick < 15:
        pipeline.process_frame(letterbox(frames[i % 180], 640, 480), key, 10000 + i * 100)
        warm.append(
            {"rss": process.memory_info().rss, "torch_allocated": torch.cuda.memory_allocated()}
        )
        i += 1
    drift = {
        "seconds": time.perf_counter() - tick,
        "frames": i,
        "rss_first_last_peak": [warm[0]["rss"], warm[-1]["rss"], max(r["rss"] for r in warm)],
        "torch_first_last_peak": [
            warm[0]["torch_allocated"],
            warm[-1]["torch_allocated"],
            max(r["torch_allocated"] for r in warm),
        ],
        "long_term_leak_claim": False,
    }
    pipeline.close()
    # Standalone detector on identical real video frames; not neural-forward-only FPS.
    detector = SCRFDDetector(
        LOCAL / "scrfd-10g.onnx", input_size=960, threshold=0.3, maximum_detections=512
    )
    elapsed = []
    for frame in frames:
        tick = time.perf_counter()
        detector.detect(letterbox(frame, 640, 480))
        elapsed.append((time.perf_counter() - tick) * 1000)
    standalone = {
        "configuration": load("face-choice.json"),
        "frames": 180,
        "wall_fps": 180 / (sum(elapsed) / 1000),
        "latency": stats(elapsed),
        "actual_device": detector.device,
        "fallbacks": detector.fallbacks,
    }
    detector.close()
    wall = time.perf_counter() - start
    cpu_end = process.cpu_times()
    save(
        "gpu-benchmark.json",
        {
            "gpu": torch.cuda.get_device_name(),
            "video_sha256": sha(video),
            "source_fps": source_fps,
            "frames": 180,
            "previous_same_video_conditions": (
                "independent-v1, same180 sampling and letterbox resolutions; "
                "hardware load and the normalized64 detail gate differ"
            ),
            "timestamp_protocol": "synthetic100ms unpaced; no temporal accuracy claim",
            "accuracy_labels_in_video": False,
            "network_livekit_and_decode_timing_excluded": True,
            "results": results,
            "two_scopes": dual,
            "sustained_warm_memory": drift,
            "detector_standalone": standalone,
            "resources": monitor.close(),
            "process_cpu_core_equivalents": (
                (cpu_end.user - cpu_start.user) + (cpu_end.system - cpu_start.system)
            )
            / wall,
            "wall_seconds": wall,
            "other_gpu_processes_not_stopped": True,
        },
    )


if __name__ == "__main__":
    main()
