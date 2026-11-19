"""
NeuroProctor AI Engine — Integrated High-Performance Computer Vision & Biometrics Layer.
Unifies face detection, biometric verification, facial landmarks, head pose estimation,
eye gaze tracking, presentation attack detection (PAD), and proctoring object detection.
"""

from .face_detection import FaceDetector, FaceDetection
from .face_recognition import (
    FaceVerificationEngine,
    EnrollmentResult,
    VerificationResult,
    ARCFACE_DST_112,
    align_face_112,
    compute_sharpness,
)
from .facial_landmarks import LandmarkExtractor, LandmarkResult
from .head_pose import HeadPoseEstimator, HeadPoseResult
from .gaze_estimation import GazeEstimator, GazeResult
from .anti_spoofing import AntiSpoofingEngine, PADResult
from .object_detection import ProctoringDetector, ObjectDetectionResult
from .unified_ai_adapter import UnifiedFacialAIAdapter, ProctoringUnifiedTelemetry

__all__ = [
    "FaceDetector",
    "FaceDetection",
    "FaceVerificationEngine",
    "EnrollmentResult",
    "VerificationResult",
    "ARCFACE_DST_112",
    "align_face_112",
    "compute_sharpness",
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
    "UnifiedFacialAIAdapter",
    "ProctoringUnifiedTelemetry",
]
