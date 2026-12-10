"""
NeuroProctor AI — Live Camera & Visual AI Models Demonstration Runner.

Executes all 11 AI models live:
1. SCRFD-10G Face Detection & 5-point alignment
2. InsightFace 106-point Dense Facial Landmarks
3. 6DRepNet Continuous Head Pose (Yaw, Pitch, Roll)
4. L2CS-Net Eye Gaze Tracking (Screen vs Paper vs Away)
5. MiniFASNet / MobileNetV3 Anti-Spoofing & Liveness
6. ArcFace ResNet-50 Identity Verification
7. YOLO11n Phone & Person Detection
8. Composite Answer Sheet & Desk Zone Detection
9. Answer Sheet Writing Posture Awareness
10. Multi-Frame Examinee Tracker
11. Multi-Frame Examination Temporal Fusion Engine

Usage:
  backend\\.venv\\Scripts\\python.exe ai_services/scripts/run_live_camera_demo.py [--camera-id 0] [--sync-web] [--synthetic]
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import sys
import time
import urllib.request
from pathlib import Path

import cv2
import numpy as np

# Ensure ai_services and backend/src are in sys.path
ai_services_root = Path(__file__).resolve().parents[1]
fyp_root = ai_services_root.parent
sys.path.insert(0, str(ai_services_root))
sys.path.insert(0, str(fyp_root / "backend" / "src"))

from ai.unified_ai_adapter import UnifiedFacialAIAdapter


def draw_head_pose_axes(img: np.ndarray, yaw: float, pitch: float, roll: float, center: tuple[int, int], size: int = 50) -> None:
    """Draw 3D coordinate axes projecting head orientation (Yaw, Pitch, Roll)."""
    pitch_r = math.radians(pitch)
    yaw_r = -math.radians(yaw)
    roll_r = math.radians(roll)

    # X-axis (Pitch / Red)
    x1 = size * (math.cos(yaw_r) * math.cos(roll_r))
    y1 = size * (math.cos(pitch_r) * math.sin(roll_r) + math.cos(roll_r) * math.sin(pitch_r) * math.sin(yaw_r))

    # Y-axis (Yaw / Green)
    x2 = size * (-math.cos(yaw_r) * math.sin(roll_r))
    y2 = size * (math.cos(pitch_r) * math.cos(roll_r) - math.sin(pitch_r) * math.sin(yaw_r) * math.sin(roll_r))

    # Z-axis (Forward vector / Blue)
    x3 = size * (math.sin(yaw_r))
    y3 = size * (-math.cos(yaw_r) * math.sin(pitch_r))

    cx, cy = center
    cv2.line(img, (cx, cy), (int(cx + x1), int(cy + y1)), (0, 0, 255), 2)  # Red X
    cv2.line(img, (cx, cy), (int(cx + x2), int(cy + y2)), (0, 255, 0), 2)  # Green Y
    cv2.line(img, (cx, cy), (int(cx + x3), int(cy + y3)), (255, 0, 0), 2)  # Blue Z


def generate_simulated_exam_frame(frame_idx: int) -> np.ndarray:
    """Generate realistic synthetic camera frame for demonstration when no physical camera is attached."""
    canvas = np.zeros((480, 640, 3), dtype=np.uint8)
    canvas[:] = (35, 30, 28)  # Exam hall room background

    # Desk zone
    cv2.rectangle(canvas, (100, 320), (540, 480), (70, 60, 50), -1)

    # Exam paper / answer sheet
    paper_x1, paper_y1 = 200, 350
    paper_x2, paper_y2 = 440, 470
    cv2.rectangle(canvas, (paper_x1, paper_y1), (paper_x2, paper_y2), (235, 235, 235), -1)
    cv2.putText(canvas, "ANSWER SHEET", (paper_x1 + 30, paper_y1 + 40), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (40, 40, 40), 2)
    for line_y in range(paper_y1 + 60, paper_y2 - 10, 15):
        cv2.line(canvas, (paper_x1 + 20, line_y), (paper_x2 - 20, line_y), (180, 180, 180), 1)

    # Candidate Head / Face simulation
    t = frame_idx * 0.05
    head_x = int(320 + math.sin(t * 0.5) * 40)
    head_y = int(180 + math.sin(t * 0.8) * 15)

    # Shoulders
    cv2.ellipse(canvas, (head_x, head_y + 140), (120, 60), 0, 0, 180, (50, 40, 35), -1)
    # Head
    cv2.circle(canvas, (head_x, head_y), 65, (200, 180, 160), -1)
    # Hair
    cv2.ellipse(canvas, (head_x, head_y - 25), (65, 40), 0, 180, 360, (25, 20, 15), -1)
    # Eyes
    eye_offset = int(math.sin(t) * 4)
    cv2.circle(canvas, (head_x - 22 + eye_offset, head_y - 5), 6, (255, 255, 255), -1)
    cv2.circle(canvas, (head_x + 22 + eye_offset, head_y - 5), 6, (255, 255, 255), -1)
    cv2.circle(canvas, (head_x - 22 + eye_offset, head_y - 5), 3, (20, 20, 20), -1)
    cv2.circle(canvas, (head_x + 22 + eye_offset, head_y - 5), 3, (20, 20, 20), -1)
    # Nose
    cv2.line(canvas, (head_x, head_y - 5), (head_x, head_y + 18), (170, 150, 130), 2)
    # Mouth
    cv2.line(canvas, (head_x - 15, head_y + 35), (head_x + 15, head_y + 35), (150, 100, 100), 2)

    return canvas


def main() -> None:
    parser = argparse.ArgumentParser(description="NeuroProctor Live AI Models Visualizer")
    parser.add_argument("--camera-id", type=int, default=0, help="Webcam device ID (default: 0)")
    parser.add_argument("--sync-web", action="store_true", help="Synchronously post telemetry to web API at :8000")
    parser.add_argument("--synthetic", action="store_true", help="Force synthetic simulated video input")
    parser.add_argument("--frames", type=int, default=300, help="Number of frames to process in headless mode")
    parser.add_argument("--headless", action="store_true", help="Run without opening GUI window (for server/CLI)")
    args = parser.parse_args()

    print("=" * 70)
    print("  NEUROPROCTOR AI — UNIFIED PROCTORING PIPELINE VISUALIZER")
    print("=" * 70)
    print("Initializing Unified Computer Vision Pipeline on CUDA/CPU...")

    adapter = UnifiedFacialAIAdapter()
    print(f"[✓] Central AI Adapter Loaded successfully on device: {adapter.device}")

    # Camera capture
    cap = None
    use_synthetic = args.synthetic
    if not use_synthetic:
        cap = cv2.VideoCapture(args.camera_id)
        if not cap.isOpened():
            print(f"[!] Warning: Camera device index {args.camera_id} could not be opened.")
            print("[*] Switching automatically to simulated live candidate test feed.")
            use_synthetic = True
        else:
            print(f"[✓] Physical webcam device #{args.camera_id} connected successfully.")

    frame_idx = 0
    fps_start = time.time()
    fps = 0.0

    print("\nStarting live AI inference loop (Press 'q' or ESC in video window to exit)...")
    print("-" * 70)

    try:
        while True:
            t0 = time.perf_counter()
            if use_synthetic:
                frame = generate_simulated_exam_frame(frame_idx)
                time.sleep(0.04)  # ~25 FPS pacing
            else:
                ret, frame = cap.read()
                if not ret:
                    print("[!] Failed to grab frame from webcam. Exiting.")
                    break

            h, w = frame.shape[:2]
            frame_idx += 1

            # Run central unified AI inference
            telemetry = adapter.process_frame(frame, frame_idx=frame_idx)
            latency_ms = (time.perf_counter() - t0) * 1000.0

            if frame_idx % 10 == 0:
                elapsed = time.time() - fps_start
                fps = 10.0 / elapsed if elapsed > 0 else 0.0
                fps_start = time.time()

            # Visual Overlays
            hud = frame.copy()

            # 1. Answer Sheet / Desk Zone overlay
            if telemetry.paper_detected and telemetry.paper_bbox:
                px1, py1, px2, py2 = [int(v) for v in telemetry.paper_bbox]
                cv2.rectangle(hud, (px1, py1), (px2, py2), (0, 255, 255), 2)
                cv2.putText(hud, f"ANSWER SHEET ({telemetry.paper_confidence:.2f})", (px1, max(20, py1 - 8)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)

            # 2. Cell Phone BBoxes (YOLO)
            if telemetry.phone_detected and telemetry.phone_boxes:
                for pbox in telemetry.phone_boxes:
                    bx1, by1, bx2, by2 = [int(v) for v in pbox]
                    cv2.rectangle(hud, (bx1, by1), (bx2, by2), (0, 0, 255), 3)
                    cv2.putText(hud, "ALERT: PHONE DETECTED", (bx1, max(20, by1 - 8)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

            # 3. Candidate Face & Biometrics
            if telemetry.face_detected and telemetry.primary_bbox:
                fx1, fy1, fx2, fy2 = [int(v) for v in telemetry.primary_bbox]
                cx, cy = (fx1 + fx2) // 2, (fy1 + fy2) // 2

                # Face Bounding Box
                box_color = (0, 255, 0) if telemetry.is_verified else (0, 165, 255)
                if telemetry.suspicion_score > 50.0:
                    box_color = (0, 0, 255)
                cv2.rectangle(hud, (fx1, fy1), (fx2, fy2), box_color, 2)

                # Candidate Label
                cand_label = f"Cand #{telemetry.tracked_face_id} [{telemetry.verification_status}]"
                cv2.putText(hud, cand_label, (fx1, max(20, fy1 - 10)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.55, box_color, 2)

                # 3D Head Pose Axes
                draw_head_pose_axes(hud, telemetry.head_yaw, telemetry.head_pitch, telemetry.head_roll, (cx, cy), size=45)

                # 106-point Dense Landmarks
                if telemetry.landmarks_106 is not None:
                    for pt in telemetry.landmarks_106:
                        cv2.circle(hud, (int(pt[0]), int(pt[1])), 1, (255, 255, 0), -1)

            # 4. Top Telemetry HUD
            cv2.rectangle(hud, (0, 0), (w, 65), (20, 20, 20), -1)
            cv2.line(hud, (0, 65), (w, 65), (60, 60, 60), 1)

            # FPS & Latency
            cv2.putText(hud, f"FPS: {fps:.1f} | Latency: {latency_ms:.1f}ms | Device: {adapter.device.upper()}",
                        (15, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

            # Biometrics details
            pose_str = f"Head: P:{telemetry.head_pitch:+.1f} Y:{telemetry.head_yaw:+.1f} R:{telemetry.head_roll:+.1f} ({telemetry.head_direction})"
            gaze_str = f"Gaze: {telemetry.gaze_direction} (Screen: {telemetry.is_gaze_on_screen})"
            cv2.putText(hud, f"{pose_str} | {gaze_str}", (15, 42), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 220, 255), 1)

            # State & Suspicion Meter
            status_color = (0, 255, 0)
            if telemetry.suspicion_score > 30:
                status_color = (0, 165, 255)
            if telemetry.suspicion_score > 60:
                status_color = (0, 0, 255)

            state_str = f"State: {telemetry.behaviour_state} | Writing: {telemetry.is_writing_posture} | Liveness: {telemetry.liveness_score:.2f} | Suspicion: {telemetry.suspicion_score:.1f}%"
            cv2.putText(hud, state_str, (15, 58), cv2.FONT_HERSHEY_SIMPLEX, 0.45, status_color, 1)

            # Print to terminal
            if frame_idx % 15 == 0:
                print(f"[Frame {frame_idx:04d}] Latency: {latency_ms:5.1f}ms | State: {telemetry.behaviour_state:<28s} | Gaze: {telemetry.gaze_direction:<12s} | Writing: {str(telemetry.is_writing_posture):<5s} | Suspicion: {telemetry.suspicion_score:4.1f}%")

            # Sync to FastAPI backend if requested
            if args.sync_web and frame_idx % 3 == 0:
                try:
                    _, buf = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 65])
                    b64 = base64.b64encode(buf).decode('utf-8')
                    req_data = json.dumps({
                        "group_session_id": "11111111-1111-1111-1111-111111111111",
                        "camera_source": "laptop_webcam",
                        "frame_base64": b64,
                        "timestamp_ms": int(time.time() * 1000)
                    }).encode('utf-8')
                    req = urllib.request.Request(
                        "http://127.0.0.1:8000/api/v1/ai/inference/frame",
                        data=req_data,
                        headers={"Content-Type": "application/json"}
                    )
                    urllib.request.urlopen(req, timeout=0.5)
                except Exception:
                    pass

            # Display window unless headless
            if not args.headless:
                cv2.imshow("NeuroProctor AI — Live Inference Stream", hud)
                key = cv2.waitKey(1) & 0xFF
                if key == ord('q') or key == 27:  # 'q' or ESC
                    print("\n[+] Exit requested by user.")
                    break
            elif frame_idx >= args.frames:
                print(f"\n[✓] Headless run completed {args.frames} frames successfully.")
                break

    except KeyboardInterrupt:
        print("\n[+] Interrupted by keyboard.")
    finally:
        if cap is not None:
            cap.release()
        cv2.destroyAllWindows()
        print("\nSession ended cleanly.")


if __name__ == "__main__":
    main()
