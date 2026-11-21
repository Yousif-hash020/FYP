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


def synthesize_candidate_hall_frame(num_candidates: int, w: int = 1280, h: int = 720) -> np.ndarray:
    """Creates a deterministic examination hall frame with num_candidates desks and faces."""
    frame = np.full((h, w, 3), 215, dtype=np.uint8)
    # Draw desk rows
    cols = min(num_candidates, 5)
    rows = (num_candidates + cols - 1) // cols
    
    col_w = w // cols
    row_h = h // max(1, rows)
    
    cand_idx = 0
    for r in range(rows):
        for c in range(cols):
            if cand_idx >= num_candidates:
                break
            cx = c * col_w + col_w // 2
            cy = r * row_h + row_h // 3
            
            # Candidate head
            head_w = min(col_w // 3, 70)
            head_h = int(head_w * 1.3)
            cv2.ellipse(frame, (cx, cy), (head_w, head_h), 0, 0, 360, (175, 180, 185), -1)
            # Eyes
            cv2.circle(frame, (cx - head_w // 3, cy - head_h // 4), 6, (40, 40, 40), -1)
            cv2.circle(frame, (cx + head_w // 3, cy - head_h // 4), 6, (40, 40, 40), -1)
            # Nose
            cv2.line(frame, (cx, cy - 5), (cx, cy + 12), (90, 90, 90), 2)
            # Mouth
            cv2.ellipse(frame, (cx, cy + head_h // 3), (head_w // 3, 6), 0, 0, 180, (60, 60, 150), -1)
            
            # Desk surface
            desk_y = cy + head_h + 10
            cv2.rectangle(frame, (cx - col_w // 2 + 10, desk_y), (cx + col_w // 2 - 10, min(h - 5, desk_y + row_h // 2)), (140, 150, 160), -1)
            # Answer sheet on desk
            cv2.rectangle(frame, (cx - head_w, desk_y + 10), (cx + head_w, min(h - 15, desk_y + 80)), (250, 250, 250), -1)
            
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
            else:
                # 3 Independent camera streams processed concurrently
                for s in range(num_streams):
                    res = adapter.process_frame(frame, student_id=f"student_{s+1:03d}", frame_idx=f_idx)
            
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
        ai_fps = total_processed_frames / t_bench_total
        
        p50 = float(np.percentile(latencies, 50))
        p95 = float(np.percentile(latencies, 95))
        mean_lat = float(np.mean(latencies))
        per_cand_lat = mean_lat / max(1, num_cands)
        
        row = {
            "configuration": cfg_name,
            "candidate_count": num_cands,
            "streams": num_streams,
            "camera_input_fps": camera_input_fps,
            "processed_ai_fps": round(ai_fps, 2),
            "mean_latency_ms": round(mean_lat, 2),
            "p50_latency_ms": round(p50, 2),
            "p95_latency_ms": round(p95, 2),
            "per_candidate_latency_ms": round(per_cand_lat, 2),
            "avg_cpu_percent": round(float(np.mean(cpu_samples)), 1),
            "avg_gpu_percent": round(float(np.mean(gpu_samples)), 1) if gpu_samples else 0.0,
            "peak_vram_mb": round(float(np.max(vram_samples)), 1) if vram_samples else 0.0,
            "ram_used_mb": round(psutil.Process().memory_info().rss / (1024 * 1024), 1),
            "max_queue_length": simulated_queue_length,
            "dropped_frames": dropped_frames,
            "throughput_cand_per_sec": round(ai_fps * (num_cands if num_streams == 1 else 1), 2),
        }
        results.append(row)
        print(f"  -> Processed AI FPS: {row['processed_ai_fps']} | P50: {row['p50_latency_ms']} ms | P95: {row['p95_latency_ms']} ms | Per-Cand: {row['per_candidate_latency_ms']} ms | VRAM: {row['peak_vram_mb']} MB")

    out_file = Path("artifacts/multicandidate_benchmark_results.json")
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("\nBenchmark complete! Results saved to artifacts/multicandidate_benchmark_results.json")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    run_benchmark()
