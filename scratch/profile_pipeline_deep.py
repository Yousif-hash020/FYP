import sys
import os
sys.path.insert(0, ".")
sys.path.insert(0, "apps/api/src")
import time
import numpy as np
import cv2
import torch
from ai.unified_ai_adapter import UnifiedFacialAIAdapter

print("Checking PyTorch and CUDA...")
print("CUDA available:", torch.cuda.is_available())
if torch.cuda.is_available():
    print("Device name:", torch.cuda.get_device_name(0))

adapter = UnifiedFacialAIAdapter(
    production_threshold=0.35,
    baseline_threshold=0.30,
    mismatch_threshold=0.15,
    enable_answer_sheet=True,
    enable_temporal_fusion=True,
)

# Create synthetic frames with 1 face and 3 faces
frame_1face = np.zeros((480, 640, 3), dtype=np.uint8)
cv2.circle(frame_1face, (320, 240), 60, (200, 200, 200), -1)

print("\n--- Model Latency Profiling (Warm-up + 10 runs) ---")
# 1. SCRFD detector
for _ in range(5):
    adapter.detector.detect(frame_1face)

t0 = time.perf_counter()
for _ in range(20):
    dets = adapter.detector.detect(frame_1face)
t_det = (time.perf_counter() - t0) / 20 * 1000
print(f"SCRFD-10G Face Detection: {t_det:.2f} ms")

# 2. YOLO object detection
if hasattr(adapter, "object_detector") and adapter.object_detector:
    for _ in range(5):
        adapter.object_detector.detect(frame_1face)
    t0 = time.perf_counter()
    for _ in range(20):
        objs = adapter.object_detector.detect(frame_1face)
    t_obj = (time.perf_counter() - t0) / 20 * 1000
    print(f"YOLO Object Detection (Person & Phone): {t_obj:.2f} ms")

# 3. Answer sheet detection
t0 = time.perf_counter()
for _ in range(20):
    sheet = adapter.detect_answer_sheet(frame_1face)
t_sheet = (time.perf_counter() - t0) / 20 * 1000
print(f"Answer Sheet Detection: {t_sheet:.2f} ms")

# 4. Landmarks, Head Pose, Gaze on a face bbox
dummy_bbox = (260.0, 180.0, 380.0, 300.0)
dummy_landmarks = np.array([
    [290.0, 220.0],
    [350.0, 220.0],
    [320.0, 250.0],
    [300.0, 280.0],
    [340.0, 280.0]
], dtype=np.float32)

t0 = time.perf_counter()
for _ in range(20):
    lm_res = adapter.landmarks.extract(frame_1face, dummy_bbox)
t_lm = (time.perf_counter() - t0) / 20 * 1000
print(f"InsightFace 2D-106 Landmarks: {t_lm:.2f} ms")

t0 = time.perf_counter()
for _ in range(20):
    hp_res = adapter.head_pose.estimate(frame_1face, dummy_bbox)
t_hp = (time.perf_counter() - t0) / 20 * 1000
print(f"6DRepNet Head Pose: {t_hp:.2f} ms")

t0 = time.perf_counter()
for _ in range(20):
    gz_res = adapter.gaze.estimate_from_frame(frame_1face, dummy_bbox, head_pose=hp_res, landmarks=lm_res)
t_gz = (time.perf_counter() - t0) / 20 * 1000
print(f"L2CS-Net Gaze Estimation: {t_gz:.2f} ms")

# 5. ArcFace verification
from ai.face_recognition import align_face_112
aligned = align_face_112(frame_1face, dummy_landmarks)
t0 = time.perf_counter()
for _ in range(20):
    emb = adapter.verification.extract_embedding(aligned, input_color_format="BGR")
t_arc = (time.perf_counter() - t0) / 20 * 1000
print(f"ArcFace ResNet-50 Embedding Extraction: {t_arc:.2f} ms")

# 6. JPEG evidence encoding
t0 = time.perf_counter()
for _ in range(20):
    _, enc = cv2.imencode(".jpg", frame_1face, [cv2.IMWRITE_JPEG_QUALITY, 80])
    b64 = enc.tobytes()
t_jpg = (time.perf_counter() - t0) / 20 * 1000
print(f"Evidence JPEG encode (CPU): {t_jpg:.2f} ms")

print("\n--- Summary of Model Execution Times ---")
total_single_candidate = t_det + t_obj + t_sheet + t_lm + t_hp + t_gz + t_arc
print(f"Total if everything runs every frame: {total_single_candidate:.2f} ms (~{1000/total_single_candidate:.1f} FPS)")
print(f"Total with SCRFD + YOLO + Sheet only: {t_det + t_obj + t_sheet:.2f} ms (~{1000/(t_det + t_obj + t_sheet):.1f} FPS)")
