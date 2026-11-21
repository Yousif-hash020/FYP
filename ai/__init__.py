"""
NeuroProctor AI Engine — Integrated High-Performance Computer Vision & Biometrics Layer.
Unifies face detection, biometric verification, facial landmarks, head pose estimation,
eye gaze tracking, presentation attack detection (PAD), proctoring object detection,
examination-aware answer-sheet detection, face tracking, and temporal behavior fusion.
"""

import os
import sys

# Ensure Windows finds CUDA 12 and cuDNN 9 runtime DLLs bundled with PyTorch
if sys.platform == "win32":
    try:
        import torch
        torch_lib = os.path.join(os.path.dirname(torch.__file__), "lib")
        if os.path.exists(torch_lib):
            if hasattr(os, "add_dll_directory"):
                os.add_dll_directory(torch_lib)
            os.environ["PATH"] = torch_lib + os.pathsep + os.environ.get("PATH", "")
    except Exception:
        pass

from .telemetry_contract import (
    ExamObservationTelemetry,
    VALID_EVENT_TYPES,
    BENIGN_EXAM_BEHAVIORS,
)
from .model_paths import resolve_models_dir, get_model_path, verify_all_models

try:
    from .face_detection import FaceDetector, FaceDetection
    from .face_recognition import (
        FaceVerificationEngine,
        EnrollmentResult,
        VerificationResult,
        ARCFACE_DST_112,
        align_face_112,
        compute_sharpness,
    )
    from .face_tracker import MultiFrameFaceTracker, TrackedFace
    from .facial_landmarks import LandmarkExtractor, LandmarkResult
    from .head_pose import HeadPoseEstimator, HeadPoseResult
    from .gaze_estimation import GazeEstimator, GazeResult
    from .anti_spoofing import AntiSpoofingEngine, PADResult
    from .object_detection import ProctoringDetector, ObjectDetectionResult
    from .answer_sheet_detection import (
        AnswerSheetDetectorInterface,
        CompositeAnswerSheetDetector,
        GeometricPaperDetector,
        WritingPostureEstimator,
        AnswerSheetDetectionResult,
        DeskZoneConfig,
        AnswerSheetDatasetCollector,
    )
    from .temporal_fusion import (
        ExaminationTemporalFusionEngine,
        FrameSignals,
        TemporalAnalysisResult,
    )
    from .hardware_optimization import (
        detect_hardware_profile,
        BenchmarkHarness,
        MemoryHygiene,
        ModelBenchmarkResult,
    )
    from .unified_ai_adapter import (
        UnifiedFacialAIAdapter,
        ProctoringUnifiedTelemetry,
        CandidateTelemetry,
    )
except ImportError:
    # Heavy CV dependencies (torch, torchvision, cv2, onnxruntime) are loaded in AI worker environment
    pass

__all__ = [
    "FaceDetector",
    "FaceDetection",
    "FaceVerificationEngine",
    "EnrollmentResult",
    "VerificationResult",
    "ARCFACE_DST_112",
    "align_face_112",
    "compute_sharpness",
    "MultiFrameFaceTracker",
    "TrackedFace",
    "LandmarkExtractor",
    "LandmarkResult",
    "HeadPoseEstimator",
    "HeadPoseResult",
    "GazeEstimator",
    "GazeResult",
    "AntiSpoofingEngine",
    "PADResult",
    "ProctoringDetector",
    "ObjectDetectionResult",
    "AnswerSheetDetectorInterface",
    "CompositeAnswerSheetDetector",
    "GeometricPaperDetector",
    "WritingPostureEstimator",
    "AnswerSheetDetectionResult",
    "DeskZoneConfig",
    "AnswerSheetDatasetCollector",
    "ExamObservationTelemetry",
    "VALID_EVENT_TYPES",
    "BENIGN_EXAM_BEHAVIORS",
    "ExaminationTemporalFusionEngine",
    "FrameSignals",
    "TemporalAnalysisResult",
    "detect_hardware_profile",
    "BenchmarkHarness",
    "MemoryHygiene",
    "ModelBenchmarkResult",
    "resolve_models_dir",
    "get_model_path",
    "verify_all_models",
    "UnifiedFacialAIAdapter",
    "ProctoringUnifiedTelemetry",
    "CandidateTelemetry",
]
