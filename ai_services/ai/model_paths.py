"""
NeuroProctor AI — Model Path Resolution & Verification Utility.
Safely resolves model paths across workspaces, environment variables,
and source locations without duplicating model weights.
"""

import os
from pathlib import Path
from typing import Optional, Dict, Any


def resolve_models_dir(custom_path: Optional[str] = None) -> Path:
    """
    Resolves the base directory containing all trained NeuroProctor models.
    Search priority:
      1. Explicitly passed custom_path
      2. NEUROPROCTOR_MODELS_DIR environment variable
      3. Local workspace models directory (FYP/ai_services/models)
      4. Primary FYP source models directory (C:/Users/Hamza/Desktop/FYP/ai_services/models)
      5. Sibling workspace models directory (../FYP/ai_services/models)
    """
    if custom_path:
        p = Path(custom_path)
        if p.exists() and p.is_dir():
            return p

    env_path = os.environ.get("NEUROPROCTOR_MODELS_DIR")
    if env_path:
        p = Path(env_path)
        if p.exists() and p.is_dir():
            return p

    repo_root = Path(__file__).resolve().parent.parent
    local_models = repo_root / "models"
    if local_models.exists() and local_models.is_dir():
        return local_models

    source_models = Path("C:/Users/Hamza/Desktop/FYP/ai_services/models")
    if source_models.exists() and source_models.is_dir():
        return source_models

    sibling_models = repo_root.parent / "FYP" / "ai_services" / "models"
    if sibling_models.exists() and sibling_models.is_dir():
        return sibling_models

    # Default fallback to repo_root/models
    return local_models


def get_model_path(relative_subpath: str, custom_models_dir: Optional[str] = None) -> Path:
    """
    Resolves the absolute path for a specific model file given its relative subpath.
    Example: get_model_path("face_detection/det_10g.onnx")
    """
    base = resolve_models_dir(custom_models_dir)
    target = base / relative_subpath
    if not target.exists():
        # Check source directly if not found in base
        alt_source = Path("C:/Users/Hamza/Desktop/FYP/ai_services/models") / relative_subpath
        if alt_source.exists():
            return alt_source
    return target


def verify_all_models(models_dir: Optional[str] = None) -> Dict[str, Dict[str, Any]]:
    """Inspects and verifies the presence of all 11 model files."""
    base = resolve_models_dir(models_dir)
    manifest = {
        "face_detection": "face_detection/det_10g.onnx",
        "face_verification": "face_verification/w600k_r50.onnx",
        "facial_landmarks": "facial_landmarks/2d106det.onnx",
        "head_pose": "head_pose/6DRepNet_300W_LP_AFLW2000.pth",
        "gaze": "gaze/l2cs_scrfd_ft.pth",
        "anti_spoofing_dual": "anti_spoofing/pad_dual_v4.pth",
        "anti_spoofing_minifas": "anti_spoofing/minifas-v2.pth",
        "proctoring_yolo_pt": "object_detection/proctoring_yolo11n_qualified_best.pt",
        "proctoring_yolo_onnx": "object_detection/proctoring_yolo11n_qualified_best.onnx",
        "person_detector_pt": "object_detection/person_detector_best.pt",
        "phone_detector_pt": "object_detection/phone_detector_best.pt",
    }

    results = {}
    for key, rel_path in manifest.items():
        p = base / rel_path
        if not p.exists():
            alt = Path("C:/Users/Hamza/Desktop/FYP/ai_services/models") / rel_path
            p = alt if alt.exists() else p

        results[key] = {
            "path": str(p),
            "exists": p.exists(),
            "size_bytes": p.stat().st_size if p.exists() else 0,
            "size_mb": round(p.stat().st_size / (1024 * 1024), 2) if p.exists() else 0.0,
        }
    return results
