"""
NeuroProctor Model Migration Script: Safely copies model weights into FYP/models
without altering source files, validating SHA-256 and byte sizes.
"""

import os
import shutil
import hashlib
import json
from pathlib import Path

SOURCE_FACE = Path(r"C:\Users\Hamza\Desktop\Fcae Models\models")
SOURCE_OBJ = Path(r"C:\Users\Hamza\Desktop\models\models\best")
TARGET_ROOT = Path(r"C:\Users\Hamza\Desktop\FYP\models")

MODEL_MAPPINGS = [
    # Face models
    {
        "name": "SCRFD-10G Face Detection",
        "category": "face_detection",
        "src": SOURCE_FACE / "face_detection" / "det_10g.onnx",
        "dst": TARGET_ROOT / "face_detection" / "det_10g.onnx",
    },
    {
        "name": "ArcFace ResNet-50 Face Verification",
        "category": "face_verification",
        "src": SOURCE_FACE / "face_verification" / "w600k_r50.onnx",
        "dst": TARGET_ROOT / "face_verification" / "w600k_r50.onnx",
    },
    {
        "name": "InsightFace 2D-106 Dense Landmarks",
        "category": "facial_landmarks",
        "src": SOURCE_FACE / "facial_landmarks" / "2d106det.onnx",
        "dst": TARGET_ROOT / "facial_landmarks" / "2d106det.onnx",
    },
    {
        "name": "6DRepNet Head Pose Estimation",
        "category": "head_pose",
        "src": SOURCE_FACE / "head_pose" / "6DRepNet_300W_LP_AFLW2000.pth",
        "dst": TARGET_ROOT / "head_pose" / "6DRepNet_300W_LP_AFLW2000.pth",
    },
    {
        "name": "L2CS-Net Eye Gaze Estimation",
        "category": "gaze",
        "src": SOURCE_FACE / "gaze" / "l2cs_scrfd_ft.pth",
        "dst": TARGET_ROOT / "gaze" / "l2cs_scrfd_ft.pth",
    },
    {
        "name": "Dual-Branch MobileNetV3 Anti-Spoofing (PAD)",
        "category": "anti_spoofing",
        "src": SOURCE_FACE / "anti_spoofing" / "pad_dual_v4.pth",
        "dst": TARGET_ROOT / "anti_spoofing" / "pad_dual_v4.pth",
    },
    {
        "name": "MiniFASNet V2 Anti-Spoofing (PAD Candidate)",
        "category": "anti_spoofing",
        "src": SOURCE_FACE / "anti_spoofing" / "minifas-v2.pth",
        "dst": TARGET_ROOT / "anti_spoofing" / "minifas-v2.pth",
    },
    # Object detection models
    {
        "name": "Qualified Unified Person & Phone Detector (PyTorch)",
        "category": "object_detection",
        "src": SOURCE_OBJ / "proctoring_yolo11n_qualified_best.pt",
        "dst": TARGET_ROOT / "object_detection" / "proctoring_yolo11n_qualified_best.pt",
    },
    {
        "name": "Qualified Unified Person & Phone Detector (ONNX)",
        "category": "object_detection",
        "src": SOURCE_OBJ / "proctoring_yolo11n_qualified_best.onnx",
        "dst": TARGET_ROOT / "object_detection" / "proctoring_yolo11n_qualified_best.onnx",
    },
    {
        "name": "Specialized Person Detector (PyTorch)",
        "category": "object_detection",
        "src": SOURCE_OBJ / "person_detector_best.pt",
        "dst": TARGET_ROOT / "object_detection" / "person_detector_best.pt",
    },
    {
        "name": "Specialized Mobile Phone Detector (PyTorch)",
        "category": "object_detection",
        "src": SOURCE_OBJ / "phone_detector_best.pt",
        "dst": TARGET_ROOT / "object_detection" / "phone_detector_best.pt",
    },
]

def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()

def main():
    print("=== Starting NeuroProctor Model Weights Migration ===")
    results = []
    for item in MODEL_MAPPINGS:
        src = item["src"]
        dst = item["dst"]
        print(f"\nProcessing: {item['name']}")
        print(f"  Source: {src}")
        print(f"  Target: {dst}")

        if not src.exists():
            print(f"  [ERROR] Source not found: {src}")
            return False

        dst.parent.mkdir(parents=True, exist_ok=True)

        # Copy if dst doesn't exist or size differs
        needs_copy = True
        if dst.exists():
            if dst.stat().st_size == src.stat().st_size:
                print("  Target file exists with matching size. Verifying hash...")
                src_hash = compute_sha256(src)
                dst_hash = compute_sha256(dst)
                if src_hash == dst_hash:
                    print("  Hashes match exactly. Skipping copy.")
                    needs_copy = False
                    sha256 = src_hash

        if needs_copy:
            print("  Copying file (preserving source)...")
            shutil.copy2(src, dst)
            src_hash = compute_sha256(src)
            dst_hash = compute_sha256(dst)
            assert src_hash == dst_hash, f"Hash mismatch for {dst.name}!"
            sha256 = dst_hash
            print("  Copy successful and verified.")

        size_bytes = dst.stat().st_size
        size_mb = round(size_bytes / (1024 * 1024), 2)
        print(f"  Verified SHA-256: {sha256}")
        print(f"  File Size: {size_bytes:,} bytes ({size_mb} MB)")

        results.append({
            "name": item["name"],
            "category": item["category"],
            "filename": dst.name,
            "relative_path": str(dst.relative_to(TARGET_ROOT.parent)).replace("\\", "/"),
            "size_bytes": size_bytes,
            "size_mb": size_mb,
            "sha256": sha256,
            "verified": True,
        })

    manifest_path = TARGET_ROOT / "migration_manifest.json"
    with open(manifest_path, "w") as f:
        json.dump({"total_models": len(results), "models": results}, f, indent=2)

    print(f"\n=== Migration Complete! Manifest written to {manifest_path} ===")
    return True

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
