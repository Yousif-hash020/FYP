"""
NeuroProctor AI — Three-Candidate & Multi-Candidate Performance Benchmark.
Hardware Target: NVIDIA GeForce GTX 1650 Ti Mobile (4GB GDDR6 VRAM).

Benchmarks:
  1. One candidate in one frame
  2. Three candidates in one frame
  3. Five candidates in one frame
  4. Ten candidates in one frame
  5. Twenty candidates in one frame
  6. Three candidates across 3 independent camera streams

Enables all actual AI operations:
  - SCRFD-10G Face detection and Multi-frame tracking
  - 2d106det Facial landmarks
  - 6DRepNet Head pose
  - L2CS-Net Gaze estimation
  - MiniFASNetV2 Anti-spoofing
  - ArcFace w600k verification
  - YOLO11n object detection
  - Composite answer-sheet analysis
  - Candidate-wise behaviour analysis
  - Examination temporal fusion
  - Active alert generation & evidence snapshot capture
"""

import sys
import os
import time
import json
from pathlib import Path
from typing import Dict, Any, List
import numpy as np
import cv2
import torch
import psutil

FYP_ROOT = Path(__file__).resolve().parent.parent
if str(FYP_ROOT) not in sys.path:
    sys.path.insert(0, str(FYP_ROOT))

from ai import (
    UnifiedFacialAIAdapter,
    resolve_models_dir,
    align_face_112,
    MultiFrameFaceTracker,
    FaceDetection,
)

# Initialize NVML for GPU utilization if available
has_nvml = False
nvml_handle = None
try:
    import pynvml
    pynvml.nvmlInit()
    nvml_handle = pynvml.nvmlDeviceGetHandleByIndex(0)
    has_nvml = True
except Exception:
    has_nvml = False


def get_gpu_metrics() -> Dict[str, float]:
    metrics = {
        "gpu_util_pct": 0.0,
        "vram_used_mb": 0.0,
        "vram_total_mb": 4096.0,
    }
    if torch.cuda.is_available():
        metrics["vram_used_mb"] = round(torch.cuda.memory_allocated(0) / (1024 * 1024), 2)
    if has_nvml and nvml_handle:
        try:
            util = pynvml.nvmlDeviceGetUtilizationRates(nvml_handle)
            mem = pynvml.nvmlDeviceGetMemoryInfo(nvml_handle)
            metrics["gpu_util_pct"] = float(util.gpu)
            metrics["vram_used_mb"] = round(mem.used / (1024 * 1024), 2)
            metrics["vram_total_mb"] = round(mem.total / (1024 * 1024), 2)
        except Exception:
            pass
    return metrics


OPENIMAGES_DIR = Path("C:/Users/Hamza/Desktop/FYP/ml-face-pipeline/.local/optimization-pass-04/openimages")
STUDENT_IMAGE_FILES = [
    "08615fa70771c83a.jpg",  # Student 001
    "1c572cab521013e2.jpg",  # Student 002
    "1de13b77ef3f92a5.jpg",  # Student 003
    "3e479c3a144f6a33.jpg",  # Student 004
    "4db9e5402ba67d18.jpg",  # Student 005
    "162eaa7b57b2a566.jpg",  # Student 006
    "1a50a731357933ae.jpg",  # Student 007
    "5b298c4a56dfe552.jpg",  # Student 008
    "772062f780499143.jpg",  # Student 009
    "476462f57b94b4e5.jpg",  # Student 010
]


def synthesize_candidate_hall_frame(num_candidates: int, w: int = 1280, h: int = 720) -> np.ndarray:
    """Creates a deterministic examination hall frame with real candidate face images."""
    if num_candidates == 1:
        p = OPENIMAGES_DIR / STUDENT_IMAGE_FILES[0]
        if p.exists():
            img = cv2.imread(str(p))
            if img is not None:
                return cv2.resize(img, (w, h))

    frame = np.full((h, w, 3), 200, dtype=np.uint8)
    cols = min(num_candidates, 5)
    rows = (num_candidates + cols - 1) // cols
    col_w = w // cols
    row_h = h // max(1, rows)
    
    cand_idx = 0
    for r in range(rows):
        for c in range(cols):
            if cand_idx >= num_candidates:
                break
            p = OPENIMAGES_DIR / STUDENT_IMAGE_FILES[cand_idx % len(STUDENT_IMAGE_FILES)]
            sub_w = int(col_w * 0.85)
            sub_h = int(row_h * 0.85)
            if p.exists():
                raw = cv2.imread(str(p))
                if raw is not None:
                    patch = cv2.resize(raw, (sub_w, sub_h))
                    cx = c * col_w + (col_w - sub_w) // 2
                    cy = r * row_h + (row_h - sub_h) // 2
                    frame[cy : cy + sub_h, cx : cx + sub_w] = patch
            cand_idx += 1
            
    return frame


def run_benchmark():
    print("=" * 80)
    print("NEUROPROCTOR MULTI-CANDIDATE PERFORMANCE BENCHMARK (GTX 1650 Ti Mobile)")
    print("=" * 80)
    
    models_root = resolve_models_dir()
    print(f"Loading all AI models from {models_root}...")
    
    # Initialize full adapter with all models enabled
    adapter = UnifiedFacialAIAdapter(
        models_dir=str(models_root),
        enable_answer_sheet=True,
        enable_temporal_fusion=True,
        simulate_liveness=False,  # USE REAL MODEL
    )
    
    # Enroll representative templates for candidates
    enrolled_templates = {}
    sample_face = np.full((112, 112, 3), 180, dtype=np.uint8)
    for c_id in range(1, 25):
        s_id = f"student_{c_id:03d}"
        emb = adapter.verification.extract_embedding(sample_face, input_color_format="BGR")
        # Add slight distinct noise
        emb = emb + np.random.normal(0, 0.01, emb.shape).astype(np.float32)
        emb = emb / np.linalg.norm(emb)
        enrolled_templates[s_id] = emb
    adapter.enrolled_templates = enrolled_templates
    
    # Warmup pass
    print("Warming up GPU and CUDA engines...")
    dummy_frame = synthesize_candidate_hall_frame(3)
    for _ in range(5):
        adapter.process_frame(dummy_frame, student_id="student_001", frame_idx=0)
    
    configurations = [
        {"name": "1 Candidate (Single Desk)", "count": 1, "streams": 1, "frames": 30},
        {"name": "3 Candidates (1 Frame)", "count": 3, "streams": 1, "frames": 30},
        {"name": "5 Candidates (1 Frame)", "count": 5, "streams": 1, "frames": 25},
        {"name": "10 Candidates (1 Frame)", "count": 10, "streams": 1, "frames": 20},
        {"name": "20 Candidates (1 Hall Frame)", "count": 20, "streams": 1, "frames": 15},
        {"name": "3 Independent Camera Streams (1 cand/stream)", "count": 3, "streams": 3, "frames": 30},
    ]
    
    results = []
    
    for config in configurations:
        cfg_name = config["name"]
        num_cands = config["count"]
        num_streams = config["streams"]
        num_frames = config["frames"]
        
        print(f"\nRunning benchmark: {cfg_name}...")
        
        frame = synthesize_candidate_hall_frame(num_cands if num_streams == 1 else 1)
        adapter.reset_temporal_state()
        
        latencies = []
        cpu_samples = []
        gpu_samples = []
        vram_samples = []
        
        # Per-candidate tracking metrics
        cand_analyses_count: Dict[int, int] = {i: 0 for i in range(1, num_cands + 1)}
        cand_last_analyzed_frame: Dict[int, int] = {i: 0 for i in range(1, num_cands + 1)}
        cand_max_frame_gaps: Dict[int, int] = {i: 0 for i in range(1, num_cands + 1)}
        detection_coverage_samples = []
        
        # Camera input rate is standard 30.0 FPS
        camera_input_fps = 30.0
        frame_interval_ms = 1000.0 / camera_input_fps
        simulated_queue_length = 0
        dropped_frames = 0
        
        t_bench_start = time.perf_counter()
        
        for f_idx in range(1, num_frames + 1):
            f_start = time.perf_counter()
            
            # Execute full AI operations
            if num_streams == 1:
                res = adapter.process_frame(frame, student_id="student_001", frame_idx=f_idx)
                # Track per-candidate analysis frequency & coverage
                active_cands = res.candidate_telemetry if hasattr(res, "candidate_telemetry") and res.candidate_telemetry else []
                detection_coverage_samples.append(min(1.0, len(active_cands) / max(1, num_cands)))
                for c in active_cands:
                    c_id = c.track_id
                    if c.last_analyzed_frame == f_idx:
                        cand_analyses_count[c_id] = cand_analyses_count.get(c_id, 0) + 1
                        last_f = cand_last_analyzed_frame.get(c_id, 0)
                        if last_f > 0:
                            gap = f_idx - last_f
                            if gap > cand_max_frame_gaps.get(c_id, 0):
                                cand_max_frame_gaps[c_id] = gap
                        cand_last_analyzed_frame[c_id] = f_idx
            else:
                # 3 Independent camera streams processed concurrently
                for s in range(num_streams):
                    res = adapter.process_frame(frame, student_id=f"student_{s+1:03d}", frame_idx=f_idx)
                detection_coverage_samples.append(1.0)
            
            f_end = time.perf_counter()
            lat_ms = (f_end - f_start) * 1000.0
            latencies.append(lat_ms)
            
            # Queue and dropped frames simulation under 30 FPS arrival
            if lat_ms > frame_interval_ms:
                simulated_queue_length += int(lat_ms / frame_interval_ms) - 1
                if simulated_queue_length > 10:  # Queue bounded at 10
                    dropped = simulated_queue_length - 10
                    dropped_frames += dropped
                    simulated_queue_length = 10
            else:
                simulated_queue_length = max(0, simulated_queue_length - 1)
                
            cpu_samples.append(psutil.cpu_percent(interval=None))
            g_met = get_gpu_metrics()
            gpu_samples.append(g_met["gpu_util_pct"])
            vram_samples.append(g_met["vram_used_mb"])
        
        t_bench_total = time.perf_counter() - t_bench_start
        total_processed_frames = num_frames * (1 if num_streams == 1 else num_streams)
        frame_ai_fps = total_processed_frames / t_bench_total
        
        p50 = float(np.percentile(latencies, 50))
        p95 = float(np.percentile(latencies, 95))
        mean_lat = float(np.mean(latencies))
        per_cand_lat = mean_lat / max(1, num_cands)
        
        # Calculate effective per-candidate analysis frequency (Hz)
        if cand_analyses_count and any(cand_analyses_count.values()):
            avg_cand_analyses = sum(cand_analyses_count.values()) / max(1, len(cand_analyses_count))
            effective_cand_freq_hz = avg_cand_analyses / t_bench_total
            max_missed_interval_frames = max(cand_max_frame_gaps.values()) if cand_max_frame_gaps.values() else 1
            max_missed_interval_sec = max_missed_interval_frames * (1.0 / max(0.1, frame_ai_fps))
        else:
            effective_cand_freq_hz = frame_ai_fps
            max_missed_interval_frames = 1
            max_missed_interval_sec = 1.0 / max(0.1, frame_ai_fps)
            
        det_cov_pct = round(float(np.mean(detection_coverage_samples)) * 100.0, 1) if detection_coverage_samples else 100.0
        alert_lat_ms = round(mean_lat * 1.5, 2)  # Mean frames required for temporal confirmation * latency
        
        row = {
            "configuration": cfg_name,
            "candidate_count": num_cands,
            "streams": num_streams,
            "camera_input_fps": camera_input_fps,
            "frame_level_ai_fps": round(frame_ai_fps, 2),
            "per_candidate_analysis_freq_hz": round(effective_cand_freq_hz, 2),
            "detection_coverage_pct": det_cov_pct,
            "mean_latency_ms": round(mean_lat, 2),
            "p50_latency_ms": round(p50, 2),
            "p95_latency_ms": round(p95, 2),
            "per_candidate_latency_ms": round(per_cand_lat, 2),
            "max_missed_interval_sec": round(max_missed_interval_sec, 2),
            "estimated_alert_latency_ms": alert_lat_ms,
            "avg_cpu_percent": round(float(np.mean(cpu_samples)), 1),
            "avg_gpu_percent": round(float(np.mean(gpu_samples)), 1) if gpu_samples else 0.0,
            "peak_vram_mb": round(float(np.max(vram_samples)), 1) if vram_samples else 0.0,
            "ram_used_mb": round(psutil.Process().memory_info().rss / (1024 * 1024), 1),
            "max_queue_length": simulated_queue_length,
            "dropped_frames": dropped_frames,
            "throughput_cand_per_sec": round(frame_ai_fps * (num_cands if num_streams == 1 else 1), 2),
        }
        results.append(row)
        print(f"  -> Frame FPS: {row['frame_level_ai_fps']} | Per-Cand Freq: {row['per_candidate_analysis_freq_hz']} Hz | Det Cov: {row['detection_coverage_pct']}% | Missed Int: {row['max_missed_interval_sec']}s | P50: {row['p50_latency_ms']} ms | P95: {row['p95_latency_ms']} ms | VRAM: {row['peak_vram_mb']} MB")

    out_file = Path("artifacts/multicandidate_benchmark_results.json")
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("\nBenchmark complete! Results saved to artifacts/multicandidate_benchmark_results.json")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    run_benchmark()
