"""
Comprehensive Automated Verification Test Suite for Integrated NeuroProctor AI Models.
Tests all 8 integrated models, unified adapter, and monitoring bridge.
"""

import sys
from pathlib import Path
import pytest
import numpy as np
import cv2
import torch

FYP_ROOT = Path(__file__).resolve().parent.parent
if str(FYP_ROOT) not in sys.path:
    sys.path.insert(0, str(FYP_ROOT))

from ai import (
    FaceDetector,
    FaceDetection,
    FaceVerificationEngine,
    EnrollmentResult,
    VerificationResult,
    ARCFACE_DST_112,
    align_face_112,
    compute_sharpness,
    LandmarkExtractor,
    LandmarkResult,
    HeadPoseEstimator,
    HeadPoseResult,
    GazeEstimator,
    GazeResult,
    AntiSpoofingEngine,
    PADResult,
    ProctoringDetector,
    ObjectDetectionResult,
    UnifiedFacialAIAdapter,
    ProctoringUnifiedTelemetry,
    resolve_models_dir,
)
from ml.monitoring.unified_bridge import (
    YoloPersonDetectorBridge,
    YoloPhoneDetectorBridge,
    UnifiedMonitoringBridge,
)


@pytest.fixture(scope="session")
def models_root():
    p = resolve_models_dir()
    assert p.exists(), f"Models root does not exist: {p}"
    return p


@pytest.fixture(scope="session")
def sample_face_frame():
    """Generates a realistic 640x480 test image with a synthetic human-like face structure."""
    img = np.full((480, 640, 3), 210, dtype=np.uint8)
    # Head contour
    cv2.ellipse(img, (320, 240), (100, 130), 0, 0, 360, (180, 180, 180), -1)
    # Eyes
    cv2.circle(img, (285, 215), 14, (50, 50, 50), -1)
    cv2.circle(img, (355, 215), 14, (50, 50, 50), -1)
    # Pupils
    cv2.circle(img, (285, 215), 5, (20, 20, 20), -1)
    cv2.circle(img, (355, 215), 5, (20, 20, 20), -1)
    # Nose
    cv2.line(img, (320, 230), (320, 260), (120, 120, 120), 4)
    # Mouth
    cv2.ellipse(img, (320, 290), (35, 12), 0, 0, 180, (70, 70, 180), -1)
    return img


@pytest.fixture(scope="session")
def blank_frame():
    return np.zeros((480, 640, 3), dtype=np.uint8)


@pytest.fixture(scope="session")
def shared_adapter(models_root):
    return UnifiedFacialAIAdapter(models_dir=str(models_root))


class TestModelFilesIntegrity:
    """Validates that all migrated model weights exist and have positive size."""

    def test_face_detection_model(self, models_root):
        p = models_root / "face_detection" / "det_10g.onnx"
        assert p.exists(), f"Missing {p}"
        assert p.stat().st_size > 10_000_000

    def test_face_verification_model(self, models_root):
        p = models_root / "face_verification" / "w600k_r50.onnx"
        assert p.exists(), f"Missing {p}"
        assert p.stat().st_size > 100_000_000

    def test_facial_landmarks_model(self, models_root):
        p = models_root / "facial_landmarks" / "2d106det.onnx"
        assert p.exists(), f"Missing {p}"
        assert p.stat().st_size > 4_000_000

    def test_head_pose_model(self, models_root):
        p = models_root / "head_pose" / "6DRepNet_300W_LP_AFLW2000.pth"
        assert p.exists(), f"Missing {p}"
        assert p.stat().st_size > 100_000_000

    def test_gaze_model(self, models_root):
        p = models_root / "gaze" / "l2cs_scrfd_ft.pth"
        assert p.exists(), f"Missing {p}"
        assert p.stat().st_size > 80_000_000

    def test_anti_spoof_models(self, models_root):
        p_v4 = models_root / "anti_spoofing" / "pad_dual_v4.pth"
        p_mini = models_root / "anti_spoofing" / "minifas-v2.pth"
        assert p_v4.exists() or p_mini.exists()

    def test_object_detection_models(self, models_root):
        p_unified = models_root / "object_detection" / "proctoring_yolo11n_qualified_best.pt"
        p_person = models_root / "object_detection" / "person_detector_best.pt"
        p_phone = models_root / "object_detection" / "phone_detector_best.pt"
        assert p_unified.exists()
        assert p_person.exists()
        assert p_phone.exists()


class TestFaceDetector:
    """Validates SCRFD-10G face detection execution."""

    def test_detector_instantiation(self, models_root):
        detector = FaceDetector(str(models_root / "face_detection" / "det_10g.onnx"))
        assert detector is not None

    def test_detector_inference_on_blank(self, models_root, blank_frame):
        detector = FaceDetector(str(models_root / "face_detection" / "det_10g.onnx"))
        dets = detector.detect(blank_frame)
        assert isinstance(dets, list)
        assert len(dets) == 0

    def test_detector_inference_on_face(self, models_root, sample_face_frame):
        detector = FaceDetector(str(models_root / "face_detection" / "det_10g.onnx"))
        dets = detector.detect(sample_face_frame)
        assert isinstance(dets, list)
        assert len(detector.last_timings_ms) > 0


class TestFaceVerification:
    """Validates ArcFace embedding extraction, alignment, and verification."""

    def test_engine_instantiation(self, models_root):
        engine = FaceVerificationEngine(str(models_root / "face_verification" / "w600k_r50.onnx"))
        assert engine is not None

    def test_embedding_dimension_and_norm(self, models_root, sample_face_frame):
        engine = FaceVerificationEngine(str(models_root / "face_verification" / "w600k_r50.onnx"))
        aligned = cv2.resize(sample_face_frame, (112, 112))
        emb = engine.extract_embedding(aligned)
        assert emb.shape == (512,)
        assert emb.dtype == np.float32
        norm = np.linalg.norm(emb)
        assert abs(norm - 1.0) < 1e-4

    def test_student_enrollment_and_verification(self, models_root, sample_face_frame):
        engine = FaceVerificationEngine(str(models_root / "face_verification" / "w600k_r50.onnx"))

        det = FaceDetection(
            bbox=(220.0, 110.0, 420.0, 370.0),
            score=0.99,
            landmarks=np.array([[285, 215], [355, 215], [320, 245], [295, 290], [345, 290]], dtype=np.float32),
            area=52000.0,
            center_dist=0.05,
            is_primary=True
        )

        aligned = align_face_112(sample_face_frame, det.landmarks)
        emb = engine.extract_embedding(aligned)

        # Enroll template with aligned embedding
        engine.enrolled_templates["student_001"] = emb

        res = engine.verify("student_001", sample_face_frame, [det])
        assert isinstance(res, VerificationResult)
        assert res.student_id == "student_001"
        assert res.similarity >= 0.35
        assert res.status == "MATCH"
        assert res.is_verified is True


class TestFacialLandmarks:
    """Validates 2D-106 landmark extraction and EAR calculation."""

    def test_landmark_extractor(self, models_root, sample_face_frame):
        lm = LandmarkExtractor(str(models_root / "facial_landmarks" / "2d106det.onnx"))
        bbox = (220.0, 110.0, 420.0, 370.0)
        res = lm.extract(sample_face_frame, bbox)
        assert isinstance(res, LandmarkResult)
        assert res.points.shape == (106, 2)
        assert res.left_eye_points.shape == (8, 2) or res.left_eye_points.shape == (10, 2)
        assert isinstance(res.left_ear, float)
        assert isinstance(res.is_blink, bool)


class TestHeadPoseEstimator:
    """Validates 6DRepNet continuous head pose inference."""

    def test_head_pose_estimation(self, models_root, sample_face_frame):
        hp = HeadPoseEstimator(str(models_root / "head_pose" / "6DRepNet_300W_LP_AFLW2000.pth"))
        bbox = (220.0, 110.0, 420.0, 370.0)
        res = hp.estimate(sample_face_frame, bbox)
        assert isinstance(res, HeadPoseResult)
        assert -90.0 <= res.yaw <= 90.0
        assert -90.0 <= res.pitch <= 90.0
        assert -90.0 <= res.roll <= 90.0
        assert res.direction in ("FORWARD", "LEFT", "RIGHT", "DOWN", "UP", "TILTED")
        assert res.rotation_matrix.shape == (3, 3)


class TestGazeEstimator:
    """Validates L2CS-Net eye gaze estimation."""

    def test_gaze_estimation(self, models_root, sample_face_frame):
        gaze = GazeEstimator(weights_path=str(models_root / "gaze" / "l2cs_scrfd_ft.pth"))
        bbox = (220.0, 110.0, 420.0, 370.0)
        res = gaze.estimate_from_frame(sample_face_frame, bbox)
        assert isinstance(res, GazeResult)
        assert -180.0 <= res.gaze_yaw <= 180.0
        assert -180.0 <= res.gaze_pitch <= 180.0
        assert res.direction in ("SCREEN", "ANSWER_SHEET", "LOOKING_LEFT", "LOOKING_RIGHT", "LOOKING_UP", "LOOKING_DOWN", "UNKNOWN")
        assert isinstance(res.is_on_screen, bool)


class TestAntiSpoofing:
    """Validates Presentation Attack Detection."""

    def test_anti_spoofing(self, models_root, sample_face_frame):
        pad_path = models_root / "anti_spoofing" / "pad_dual_v4.pth"
        if not pad_path.exists():
            pad_path = models_root / "anti_spoofing" / "minifas-v2.pth"
        engine = AntiSpoofingEngine(str(pad_path))
        bbox = (220.0, 110.0, 420.0, 370.0)
        res = engine.predict(sample_face_frame, bbox)
        assert isinstance(res, PADResult)
        assert 0.0 <= res.liveness_score <= 1.0
        assert 0.0 <= res.spoof_score <= 1.0
        assert res.decision in ("BONA_FIDE", "SPOOF_SUSPECTED", "UNCERTAIN")


class TestObjectDetector:
    """Validates unified YOLO11n person and phone detection."""

    def test_proctoring_detector(self, models_root, sample_face_frame):
        unified_path = models_root / "object_detection" / "proctoring_yolo11n_qualified_best.pt"
        detector = ProctoringDetector(unified_model_path=str(unified_path))
        res = detector.detect(sample_face_frame)
        assert isinstance(res, ObjectDetectionResult)
        assert res.person_count >= 0
        assert res.phone_count >= 0
        assert isinstance(res.candidate_present, bool)
        assert isinstance(res.mobile_phone_visible, bool)
        assert res.inference_time_ms > 0.0


class TestUnifiedAIAdapter:
    """Validates UnifiedFacialAIAdapter end-to-end functionality and telemetry."""

    def test_adapter_all_11_methods(self, shared_adapter, sample_face_frame):
        adapter = shared_adapter

        # 1. detect_faces
        dets = adapter.detect_faces(sample_face_frame)
        assert isinstance(dets, list)

        # 2. extract_face_embeddings
        emb = adapter.extract_face_embeddings(sample_face_frame)
        assert emb.shape == (512,)

        # 3. enroll_student_template
        tmpl = adapter.enroll_student_template("test_student", [sample_face_frame])
        assert tmpl.shape == (512,)
        assert "test_student" in adapter.enrolled_templates

        # 4. verify_student
        is_ver, score, status = adapter.verify_student(sample_face_frame, "test_student")
        assert isinstance(is_ver, bool)
        assert isinstance(score, float)
        assert status in ("MATCH", "MISMATCH", "UNCERTAIN", "FACE_UNAVAILABLE", "STUDENT_NOT_ENROLLED")

        # 5. detect_multiple_faces
        multi, count, _ = adapter.detect_multiple_faces(sample_face_frame)
        assert isinstance(multi, bool)
        assert isinstance(count, int)

        # 6. detect_student_absence
        absence = adapter.detect_student_absence(sample_face_frame)
        assert isinstance(absence, bool)

        # 7. estimate_head_pose
        bbox = (220.0, 110.0, 420.0, 370.0)
        hp = adapter.estimate_head_pose(sample_face_frame, bbox)
        assert isinstance(hp, HeadPoseResult)

        # 8. estimate_gaze
        gz = adapter.estimate_gaze(sample_face_frame, bbox)
        assert isinstance(gz, GazeResult)

        # 9. detect_spoof
        pad = adapter.detect_spoof(sample_face_frame, bbox)
        assert isinstance(pad, PADResult)

        # 10. detect_phone
        ph_vis, ph_cnt, ph_boxes = adapter.detect_phone(sample_face_frame)
        assert isinstance(ph_vis, bool)
        assert isinstance(ph_cnt, int)
        assert isinstance(ph_boxes, list)

        # 11. process_frame
        telemetry = adapter.process_frame(sample_face_frame, student_id="test_student", frame_idx=1)
        assert isinstance(telemetry, ProctoringUnifiedTelemetry)
        assert telemetry.frame_idx == 1
        assert telemetry.total_latency_ms > 0.0

        # Frame Context export
        ctx_dict = telemetry.to_frame_context_dict()
        assert "frame_number" in ctx_dict
        assert "detections" in ctx_dict
        assert "head_pose" in ctx_dict
        assert "gaze" in ctx_dict
        assert "suspicion_score" in ctx_dict


class TestMonitoringBridge:
    """Validates bridges into the FYP monitoring pipeline."""

    def test_monitoring_bridge(self, shared_adapter, sample_face_frame):
        bridge = UnifiedMonitoringBridge(shared_adapter)

        # Feed RGB frame
        rgb = cv2.cvtColor(sample_face_frame, cv2.COLOR_BGR2RGB)
        telemetry = bridge.process_rgb_frame(rgb, student_id="student_101", frame_idx=5)
        assert isinstance(telemetry, ProctoringUnifiedTelemetry)
        assert telemetry.frame_idx == 5
