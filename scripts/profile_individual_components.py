"""
Component-by-component latency and bottleneck profiler for NeuroProctor AI.
Measures warm, synchronized execution of each component individually.
"""
import sys
import time
from pathlib import Path
import numpy as np
import cv2
import torch

FYP_ROOT = Path(__file__).resolve().parent.parent
if str(FYP_ROOT) not in sys.path:
    sys.path.insert(0, str(FYP_ROOT))

from ai import (
    UnifiedFacialAIAdapter,
    resolve_models_dir,
    align_face_112,
)

def sync():
    if torch.cuda.is_available():
        torch.cuda.synchronize()

def main():
    models_root = resolve_models_dir()
    adapter = UnifiedFacialAIAdapter(
        models_dir=str(models_root),
        enable_answer_sheet=True,
        enable_temporal_fusion=True,
        simulate_liveness=False,
    )
    
    # 720p frame with 3 faces
    h, w = 720, 1280
    frame = np.full((h, w, 3), 200, dtype=np.uint8)
    cv2.circle(frame, (320, 360), 80, (150, 150, 150), -1)
    cv2.circle(frame, (640, 360), 80, (150, 150, 150), -1)
    cv2.circle(frame, (960, 360), 80, (150, 150, 150), -1)
    
    # Warmup
    for _ in range(3):
        adapter.process_frame(frame, student_id="student_001", frame_idx=0)
        sync()

    N = 20
    results = {}

    # 1. SCRFD-10G Face Detection
    times = []
    for _ in range(N):
        sync()
        t0 = time.perf_counter()
        dets = adapter.detector.detect(frame)
        sync()
        times.append((time.perf_counter() - t0) * 1000.0)
    results["1_SCRFD_FaceDetection"] = float(np.mean(times))
    
    # 2. YOLO11n Object Detection
    times = []
    for _ in range(N):
        sync()
        t0 = time.perf_counter()
        objs = adapter.object_detector.detect(frame)
        sync()
        times.append((time.perf_counter() - t0) * 1000.0)
    results["2_YOLO_ObjectDetection"] = float(np.mean(times))

    # Synthetic face bbox and landmarks for biometric tests
    bbox = (260.0, 300.0, 380.0, 420.0)
    dummy_kps = np.array([[290, 340], [350, 340], [320, 370], [300, 400], [340, 400]], dtype=np.float32)
    aligned_face = align_face_112(frame, dummy_kps)

    # 3. 2D 106 Landmarks
    times = []
    for _ in range(N):
        sync()
        t0 = time.perf_counter()
        lm = adapter.landmarks.extract(frame, bbox)
        sync()
        times.append((time.perf_counter() - t0) * 1000.0)
    results["3_106_FacialLandmarks"] = float(np.mean(times))

    # 4. 6DRepNet Head Pose
    times = []
    for _ in range(N):
        sync()
        t0 = time.perf_counter()
        hp = adapter.head_pose.estimate(frame, bbox)
        sync()
        times.append((time.perf_counter() - t0) * 1000.0)
    results["4_6DRepNet_HeadPose"] = float(np.mean(times))

    # 5. L2CS-Net Eye Gaze
    times = []
    for _ in range(N):
        sync()
        t0 = time.perf_counter()
        gz = adapter.gaze.estimate_from_frame(frame, bbox, head_pose=hp, landmarks=lm)
        sync()
        times.append((time.perf_counter() - t0) * 1000.0)
    results["5_L2CS_GazeEstimation"] = float(np.mean(times))

    # 6. Anti-Spoofing (Dual PAD v4)
    times = []
    for _ in range(N):
        sync()
        t0 = time.perf_counter()
        pad = adapter.anti_spoof.predict(frame, bbox)
        sync()
        times.append((time.perf_counter() - t0) * 1000.0)
    results["6_AntiSpoofing_PAD"] = float(np.mean(times))

    # 7. ArcFace Embedding Extraction
    times = []
    for _ in range(N):
        sync()
        t0 = time.perf_counter()
        emb = adapter.verification.extract_embedding(aligned_face, input_color_format="BGR")
        sync()
        times.append((time.perf_counter() - t0) * 1000.0)
    results["7_ArcFace_Verification"] = float(np.mean(times))

    # 8. Answer Sheet Detection
    times = []
    for _ in range(N):
        sync()
        t0 = time.perf_counter()
        if adapter.answer_sheet_detector:
            as_res = adapter.answer_sheet_detector.detect(frame)
        sync()
        times.append((time.perf_counter() - t0) * 1000.0)
    results["8_AnswerSheet_Detection"] = float(np.mean(times))

    # 9. Temporal Fusion
    from ai.temporal_fusion import FrameSignals
    times = []
    for _ in range(N):
        t0 = time.perf_counter()
        if adapter.temporal_engine:
            sig = FrameSignals(
                timestamp_ms=time.time() * 1000.0,
                frame_idx=10,
                face_detected=True,
                face_count=3,
                student_id="student_001",
                verification_status="MATCH",
                similarity=0.92,
                head_yaw=hp.yaw,
                head_pitch=hp.pitch,
                head_roll=hp.roll,
                head_direction=hp.direction,
                gaze_direction=gz.direction,
                is_gaze_on_screen=gz.is_on_screen,
                paper_detected=False,
                paper_confidence=0.0,
                is_writing_posture=False,
                writing_posture_score=0.0,
                person_count=1,
                phone_detected=False,
                phone_count=0,
                phone_max_conf=0.0,
                is_bona_fide=pad.is_bona_fide,
                liveness_score=pad.liveness_score,
                spoof_score=pad.spoof_score,
                gaze_yaw=gz.gaze_yaw,
                gaze_pitch=gz.gaze_pitch,
                registered_candidate_count=3,
            )
            _ = adapter.temporal_engine.process_frame(sig)
        times.append((time.perf_counter() - t0) * 1000.0)
    results["9_Temporal_Fusion"] = float(np.mean(times))

    print("\n--- COMPONENT-BY-COMPONENT MEAN LATENCIES (ms) ---")
    for k, v in results.items():
        print(f"  {k:30s}: {v:7.2f} ms")

if __name__ == "__main__":
    main()
