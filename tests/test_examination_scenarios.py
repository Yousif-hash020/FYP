"""
NeuroProctor AI — Comprehensive Examination Scenarios & Behavior Verification Suite.
Automated testing for 10 synthetic student identities across realistic examination behaviors:
  Scenario 1: Normal screen reading
  Scenario 2: Normal answer-sheet writing
  Scenario 3: Repeated screen-to-paper gaze switching
  Scenario 4: Temporary face occlusion during writing
  Scenario 5: Natural head movement and thinking
  Scenario 6: Multiple-person presence (collusion)
  Scenario 7: Cell phone detection
  Scenario 8: Unknown / Impersonator face mismatch
  Scenario 9: Presentation attack / Spoofing attempt
  Scenario 10: Sustained unusual off-screen gaze

Also validates:
  - Answer-Sheet Detector & Dataset Collector
  - Examination-Aware Gaze & Head Pose
  - Multi-Frame Face Tracking
  - Standardized Telemetry Contract Serialization
  - Hardware Profile & CPU Fallback
"""

import sys
from pathlib import Path
import time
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
    MultiFrameFaceTracker,
    TrackedFace,
    LandmarkExtractor,
    HeadPoseEstimator,
    HeadPoseResult,
    GazeEstimator,
    GazeResult,
    AntiSpoofingEngine,
    PADResult,
    ProctoringDetector,
    ObjectDetectionResult,
    AnswerSheetDetectorInterface,
    CompositeAnswerSheetDetector,
    GeometricPaperDetector,
    WritingPostureEstimator,
    AnswerSheetDetectionResult,
    DeskZoneConfig,
    AnswerSheetDatasetCollector,
    ExamObservationTelemetry,
    VALID_EVENT_TYPES,
    BENIGN_EXAM_BEHAVIORS,
    ExaminationTemporalFusionEngine,
    FrameSignals,
    TemporalAnalysisResult,
    UnifiedFacialAIAdapter,
    ProctoringUnifiedTelemetry,
    detect_hardware_profile,
    BenchmarkHarness,
    MemoryHygiene,
    resolve_models_dir,
    get_model_path,
)

OPENIMAGES_DIR = Path("C:/Users/Hamza/Desktop/FYP/ml-face-pipeline/.local/optimization-pass-04/openimages")

STUDENT_IMAGE_FILES = [
    "08615fa70771c83a.jpg",  # Student 001 (gaze=SCREEN)
    "1c572cab521013e2.jpg",  # Student 002 (pitch=-10.2, gaze=ANSWER_SHEET)
    "1de13b77ef3f92a5.jpg",  # Student 003 (gaze=SCREEN, perfect for screen/paper switching)
    "3e479c3a144f6a33.jpg",  # Student 004 (pitch=-9.9, gaze=ANSWER_SHEET, writing with occlusion)
    "4db9e5402ba67d18.jpg",  # Student 005 (gaze=SCREEN, natural head movement)
    "162eaa7b57b2a566.jpg",  # Student 006 (gaze=LOOKING_RIGHT)
    "1a50a731357933ae.jpg",  # Student 007
    "5b298c4a56dfe552.jpg",  # Student 008
    "772062f780499143.jpg",  # Student 009
    "476462f57b94b4e5.jpg",  # Student 010 (multi-person, 6 persons / 4 faces)
]


@pytest.fixture(scope="session")
def models_root():
    return resolve_models_dir()


def get_student_base_frame(student_idx: int) -> np.ndarray:
    """Loads student image and normalizes to standard 640x480 webcam frame."""
    idx = max(0, min(len(STUDENT_IMAGE_FILES) - 1, student_idx - 1))
    p = OPENIMAGES_DIR / STUDENT_IMAGE_FILES[idx]
    if p.exists():
        img = cv2.imread(str(p))
        if img is not None:
            return cv2.resize(img, (640, 480))

    # Synthetic fallback with realistic human skin tone to avoid phone misclassification
    canvas = np.full((480, 640, 3), 160, dtype=np.uint8)
    # Head contour with flesh tone (BGR: 160, 180, 210)
    cv2.ellipse(canvas, (320, 200), (80, 110), 0, 0, 360, (160, 180, 210), -1)
    # Eyes
    cv2.circle(canvas, (290, 180), 10, (50, 50, 50), -1)
    cv2.circle(canvas, (350, 180), 10, (50, 50, 50), -1)
    # Pupils
    cv2.circle(canvas, (290, 180), 4, (10, 10, 10), -1)
    cv2.circle(canvas, (350, 180), 4, (10, 10, 10), -1)
    # Nose
    cv2.line(canvas, (320, 190), (320, 215), (140, 150, 180), 3)
    # Mouth
    cv2.ellipse(canvas, (320, 240), (25, 8), 0, 0, 180, (100, 110, 190), -1)
    return canvas


def add_exam_desk_and_paper(frame: np.ndarray, has_paper: bool = True) -> np.ndarray:
    """Adds a realistic dark examination desk and paper sheet to bottom of frame."""
    f = frame.copy()
    h, w = f.shape[:2]
    # Desk starts at y = 240 (bottom 50% of frame)
    desk_top = int(h * 0.50)
    cv2.rectangle(f, (0, desk_top), (w, h), (55, 45, 38), -1)
    if has_paper:
        # A4 answer sheet on desk: (200, 270) to (440, 450)
        cv2.rectangle(f, (200, 270), (440, 450), (245, 245, 245), -1)
        cv2.rectangle(f, (200, 270), (440, 450), (190, 190, 190), 1)
        for y_l in range(290, 440, 16):
            cv2.line(f, (215, y_l), (425, y_l), (210, 220, 230), 1)
    return f


class TestAnswerSheetAwareness:
    """Validates Section 4: Answer-Sheet and Desk Workspace Detection."""

    def test_geometric_paper_detection(self):
        canvas = np.full((480, 640, 3), 160, dtype=np.uint8)
        frame_with_paper = add_exam_desk_and_paper(canvas, has_paper=True)
        detector = GeometricPaperDetector()
        detected, conf, status, bbox, quad, metrics = detector.detect(frame_with_paper)

        assert detected is True
        assert conf >= 0.50
        assert status == "DETECTED"
        assert bbox is not None
        assert len(bbox) == 4
        assert quad is not None
        assert len(quad) >= 4

    def test_blank_frame_unknown_status(self):
        blank = np.zeros((480, 640, 3), dtype=np.uint8)
        detector = GeometricPaperDetector()
        detected, conf, status, bbox, quad, metrics = detector.detect(blank)

        assert detected is False
        assert status == "UNKNOWN"
        assert bbox is None

    def test_writing_posture_estimator(self):
        estimator = WritingPostureEstimator()
        canvas = np.full((480, 640, 3), 160, dtype=np.uint8)
        frame = add_exam_desk_and_paper(canvas, has_paper=True)

        # Student looking down at paper with -25° pitch
        is_writing, score, motion = estimator.estimate(
            frame,
            head_pitch=-25.0,
            gaze_direction="ANSWER_SHEET"
        )
        assert is_writing is True
        assert score >= 0.60

    def test_composite_answer_sheet_detector(self):
        detector = CompositeAnswerSheetDetector()
        canvas = np.full((480, 640, 3), 160, dtype=np.uint8)
        frame = add_exam_desk_and_paper(canvas, has_paper=True)

        res = detector.detect(frame, head_pitch=-22.0, gaze_direction="ANSWER_SHEET")
        assert isinstance(res, AnswerSheetDetectionResult)
        assert res.detected is True
        assert res.is_writing_posture is True
        assert res.status == "DETECTED"
        assert res.confidence > 0.60
        assert res.paper_bbox is not None

    def test_dataset_collector_pipeline(self, tmp_path):
        canvas = np.full((480, 640, 3), 160, dtype=np.uint8)
        frame = add_exam_desk_and_paper(canvas, has_paper=True)
        collector = AnswerSheetDatasetCollector(output_dir=str(tmp_path / "dataset"))

        paper_box = (200.0, 340.0, 440.0, 470.0)
        sample_id = collector.record_sample(frame, paper_box, label_class="answer_sheet")

        assert sample_id is not None
        assert (tmp_path / "dataset" / "images" / f"{sample_id}.jpg").exists()
        assert (tmp_path / "dataset" / "labels" / f"{sample_id}.txt").exists()

        lbl_content = (tmp_path / "dataset" / "labels" / f"{sample_id}.txt").read_text().strip().split()
        assert lbl_content[0] == "0"  # class 0: answer_sheet
        assert len(lbl_content) == 5  # cls, xc, yc, w, h
        summary = collector.export_summary()
        assert summary["total_samples"] == 1


class TestExaminationGazeAndHeadPose:
    """Validates Sections 5 & 6: Examination-Aware Gaze & Head Pose."""

    def test_head_pose_writing_posture_classification(self, models_root):
        estimator = HeadPoseEstimator()
        dummy_frame = np.full((200, 200, 3), 180, dtype=np.uint8)
        cv2.circle(dummy_frame, (100, 100), 50, (100, 100, 100), -1)

        res = estimator.estimate(dummy_frame, (20.0, 20.0, 180.0, 180.0))
        assert isinstance(res, HeadPoseResult)
        assert hasattr(res, "is_writing_posture")
        assert hasattr(res, "exam_posture")

    def test_gaze_direction_semantics(self):
        estimator = GazeEstimator()
        # 1. Screen reading: yaw=0, pitch=0
        d1, s1, a1, n1 = estimator._classify_exam_gaze(yaw_deg=2.0, pitch_deg=-3.0, conf=0.90)
        assert d1 == "SCREEN"
        assert s1 is True
        assert a1 is False
        assert n1 is True

        # 2. Answer-sheet focused: pitch=-25, yaw=5
        d2, s2, a2, n2 = estimator._classify_exam_gaze(yaw_deg=5.0, pitch_deg=-25.0, conf=0.85)
        assert d2 == "ANSWER_SHEET"
        assert s2 is False
        assert a2 is True
        assert n2 is True

        # 3. Off-screen left: yaw=-35, pitch=0
        d3, s3, a3, n3 = estimator._classify_exam_gaze(yaw_deg=-35.0, pitch_deg=0.0, conf=0.88)
        assert d3 == "LOOKING_LEFT"
        assert s3 is False
        assert a3 is False
        assert n3 is False

        # 4. Low confidence fallback to UNKNOWN
        d4, s4, a4, n4 = estimator._classify_exam_gaze(yaw_deg=35.0, pitch_deg=0.0, conf=0.20)
        assert d4 == "UNKNOWN"
        assert n4 is True


class TestMultiFrameFaceTracking:
    """Validates Section 7: Face Tracking Across Frames & Occlusion Handling."""

    def test_tracker_persistence_and_occlusion(self):
        tracker = MultiFrameFaceTracker(max_missed_frames=5, max_occlusion_frames=20)
        shape = (480, 640)

        det = FaceDetection(
            bbox=(220.0, 100.0, 420.0, 350.0),
            score=0.95,
            landmarks=np.zeros((5, 2), dtype=np.float32),
            area=50000.0,
            center_dist=0.05,
            is_primary=True,
        )

        tracks1 = tracker.update([det], shape, timestamp_ms=1000.0)
        assert len(tracks1) == 1
        t_id = tracks1[0].track_id
        assert tracks1[0].status == "ACTIVE"

        det2 = FaceDetection(
            bbox=(222.0, 102.0, 422.0, 352.0),
            score=0.94,
            landmarks=np.zeros((5, 2), dtype=np.float32),
            area=50000.0,
            center_dist=0.05,
            is_primary=True,
        )
        tracks2 = tracker.update([det2], shape, timestamp_ms=1033.0)
        assert len(tracks2) == 1
        assert tracks2[0].track_id == t_id
        assert tracks2[0].frames_active == 2

        tracks3 = tracker.update([], shape, timestamp_ms=1066.0, is_writing_posture=True)
        assert len(tracks3) == 1
        assert tracks3[0].track_id == t_id
        assert tracks3[0].status == "OCCLUDED"


class TestStandardizedTelemetryContract:
    """Validates Section 11: Standardized Telemetry Contract."""

    def test_telemetry_serialization_and_rule_enforcement(self):
        normal_event = ExamObservationTelemetry.create(
            event_type="writing_posture",
            confidence=0.85,
            signals={"pitch": -22.0},
            student_id="student_001",
        )
        assert normal_event.event_type == "writing_posture"
        assert normal_event.requires_human_review is False
        d_normal = normal_event.to_dict()
        assert d_normal["requires_human_review"] is False
        assert "event_id" in d_normal
        assert "observed_at" in d_normal

        suspicious_event = ExamObservationTelemetry.create(
            event_type="phone_detected",
            confidence=0.92,
            signals={"phone_count": 1},
            student_id="student_001",
        )
        assert suspicious_event.event_type == "phone_detected"
        assert suspicious_event.requires_human_review is True
        d_susp = suspicious_event.to_dict()
        assert d_susp["requires_human_review"] is True

    def test_invalid_event_type_rejection(self):
        with pytest.raises(ValueError):
            ExamObservationTelemetry(
                event_id="test",
                institution_id=None,
                group_session_id=None,
                student_id=None,
                event_type="arbitrary_fabricated_event",
                observed_at=1000.0,
                confidence=0.9,
                signals={},
                observation_window_seconds=1.0,
                model_name="test",
                model_version="1.0",
                evidence_ref=None,
                requires_human_review=False,
            )


class TestHardwareProfileAndOptimization:
    """Validates Section 12: Hardware Profile & Optimization."""

    def test_hardware_detection(self):
        profile = detect_hardware_profile()
        assert profile.device_name in ("cuda", "cpu")
        assert profile.cpu_cores_logical >= 1
        assert isinstance(profile.onnx_providers, list)
        d = profile.to_dict()
        assert "device_name" in d
        assert "vram_total_mb" in d


class TestTenSyntheticStudentExaminationScenarios:
    """
    Validates Section 13: 10 Synthetic Student Identities Across Key Examination Behaviors.
    CRITICAL RULE: Looking down and writing must NEVER automatically generate suspicion!
    """

    @classmethod
    @pytest.fixture(scope="class")
    def adapter(cls, models_root):
        return UnifiedFacialAIAdapter(models_dir=str(models_root), simulate_liveness=True)

    @classmethod
    @pytest.fixture(scope="class")
    def enrolled_students(cls, adapter):
        """Enrolls 10 distinct student identities using representative images."""
        students = {}
        for i in range(1, 11):
            s_id = f"student_{i:03d}"
            base_frame = get_student_base_frame(i)
            # Desk and paper frame for enrollment
            enroll_frame = add_exam_desk_and_paper(base_frame, has_paper=True)
            adapter.enroll_student_template(s_id, [enroll_frame])
            students[s_id] = enroll_frame
        return students

    def test_scenario_1_normal_screen_reading(self, adapter, enrolled_students):
        """Scenario 1: Student looks at screen and reads questions."""
        adapter.reset_temporal_state()
        frame = get_student_base_frame(1)

        res = None
        for f_idx in range(1, 12):
            res = adapter.process_frame(frame, student_id="student_001", frame_idx=f_idx)

        assert res.face_detected is True
        assert res.is_verified is True
        assert res.verification_status == "MATCH"
        assert res.suspicion_score <= 10.0
        assert res.behaviour_state in ("NORMAL_SCREEN_READING", "NATURAL_MOVEMENT")
        assert len([e for e in res.exam_telemetry_events if e.requires_human_review]) == 0

    def test_scenario_2_normal_answer_sheet_writing(self, adapter, enrolled_students):
        """Scenario 2: Student looks down at physical paper and writes answers."""
        adapter.reset_temporal_state()
        base = get_student_base_frame(2)
        frame = add_exam_desk_and_paper(base, has_paper=True)

        res = None
        for f_idx in range(1, 15):
            res = adapter.process_frame(frame, student_id="student_002", frame_idx=f_idx)

        # CRITICAL RULE: Writing while looking down must NEVER be classified as cheating!
        assert res.face_detected is True
        assert res.paper_detected is True
        assert res.suspicion_score == 0.0
        assert res.behaviour_state in ("NORMAL_WRITING", "NATURAL_MOVEMENT")
        assert len([e for e in res.exam_telemetry_events if e.requires_human_review]) == 0

    def test_scenario_3_repeated_screen_to_paper_switching(self, adapter, enrolled_students):
        """Scenario 3: Student alternates between reading on screen and writing on paper."""
        adapter.reset_temporal_state()
        base = get_student_base_frame(3)
        screen_frame = base
        paper_frame = add_exam_desk_and_paper(base, has_paper=True)

        res = None
        for f_idx in range(1, 20):
            f = screen_frame if (f_idx % 4 < 2) else paper_frame
            res = adapter.process_frame(f, student_id="student_003", frame_idx=f_idx)

        assert res.suspicion_score <= 10.0
        assert res.behaviour_state in ("READING_WRITING_TRANSITION", "NORMAL_WRITING", "NORMAL_SCREEN_READING", "NATURAL_MOVEMENT")
        assert len([e for e in res.exam_telemetry_events if e.requires_human_review]) == 0

    def test_scenario_4_temporary_face_occlusion_during_writing(self, adapter, enrolled_students):
        """Scenario 4: Face visibility is temporarily reduced while writing head-down."""
        adapter.reset_temporal_state()
        base = get_student_base_frame(4)
        paper_frame = add_exam_desk_and_paper(base, has_paper=True)
        # Blank/dark frame simulating camera obscured or head deeply turned down
        occluded_frame = np.zeros((480, 640, 3), dtype=np.uint8)

        # 8 frames writing
        for f_idx in range(1, 9):
            _ = adapter.process_frame(paper_frame, student_id="student_004", frame_idx=f_idx)

        # 4 frames temporarily occluded (< 2.0s)
        res = None
        for f_idx in range(9, 13):
            res = adapter.process_frame(occluded_frame, student_id="student_004", frame_idx=f_idx)

        # Temporary occlusion during writing must NOT immediately trigger a cheating alert!
        assert res.suspicion_score == 0.0
        assert res.behaviour_state in ("TEMPORARY_OCCLUSION", "NORMAL_WRITING")
        assert len([e for e in res.exam_telemetry_events if e.event_type == "face_missing"]) == 0

    def test_scenario_5_natural_head_movement(self, adapter, enrolled_students):
        """Scenario 5: Student naturally adjusts posture and briefly tilts head."""
        adapter.reset_temporal_state()
        frame = get_student_base_frame(5)

        res = None
        for f_idx in range(1, 12):
            res = adapter.process_frame(frame, student_id="student_005", frame_idx=f_idx)

        assert res.suspicion_score <= 10.0
        assert res.behaviour_state in ("NORMAL_SCREEN_READING", "NATURAL_MOVEMENT")
        assert len([e for e in res.exam_telemetry_events if e.requires_human_review]) == 0

    def test_scenario_6_multiple_person_presence(self, adapter, enrolled_students):
        """Scenario 6: Second person enters examination area (collusion attempt)."""
        adapter.reset_temporal_state()
        # Student 10 has multiple persons in frame
        multi_frame = get_student_base_frame(10)

        res = None
        for f_idx in range(1, 15):
            res = adapter.process_frame(multi_frame, student_id="student_006", frame_idx=f_idx)

        assert res.multiple_faces is True or res.additional_person_visible is True
        assert res.face_count >= 2 or res.person_count >= 2
        assert res.suspicion_score >= 50.0

    def test_scenario_6b_three_registered_candidates_group_exam(self, adapter, enrolled_students):
        """Scenario 6B: Three registered examinees in group examination hall view."""
        adapter.reset_temporal_state()

        # Create a realistic composite frame containing 3 enrolled students side by side
        img1 = enrolled_students["student_001"]
        img2 = enrolled_students["student_002"]
        img3 = enrolled_students["student_003"]

        h, w = 480, 640
        group_frame = np.full((h, w, 3), 200, dtype=np.uint8)

        # Place 3 candidate headshots across 3 desk sectors
        sub1 = cv2.resize(img1, (160, 240))
        sub2 = cv2.resize(img2, (160, 240))
        sub3 = cv2.resize(img3, (160, 240))

        group_frame[100:340, 30:190] = sub1
        group_frame[100:340, 240:400] = sub2
        group_frame[100:340, 450:610] = sub3

        res = None
        for f_idx in range(1, 12):
            res = adapter.process_frame(group_frame, student_id="student_001", frame_idx=f_idx)

        # In a group exam hall, 3 registered examinees must NOT trigger an unauthorized-person cheating alert!
        assert res.face_count >= 2
        assert res.suspicion_score <= 15.0
        # Telemetry must verify benign group exam or registered candidates
        cheat_events = [e for e in res.exam_telemetry_events if e.event_type in ("multiple_faces", "unauthorized_person") and e.requires_human_review]
        assert len(cheat_events) == 0

    def test_scenario_6c_tracking_stability_during_occlusion_and_crossing(self, adapter):
        """Scenario 6C: Multi-candidate tracking stability during writing occlusion and crossing."""
        from ai.face_tracker import MultiFrameFaceTracker
        from ai.face_detection import FaceDetection

        tracker = MultiFrameFaceTracker()
        dummy_landmarks = np.zeros((106, 2), dtype=np.float32)

        # Frame 1-5: 3 distinct candidates
        for f in range(1, 6):
            dets = [
                FaceDetection(bbox=(50.0, 100.0, 150.0, 220.0), score=0.95, landmarks=dummy_landmarks, area=12000.0, center_dist=0.3, is_primary=True),
                FaceDetection(bbox=(250.0, 100.0, 350.0, 220.0), score=0.95, landmarks=dummy_landmarks, area=12000.0, center_dist=0.1),
                FaceDetection(bbox=(450.0, 100.0, 550.0, 220.0), score=0.95, landmarks=dummy_landmarks, area=12000.0, center_dist=0.3),
            ]
            tracks = tracker.update(dets, (480, 640), timestamp_ms=f * 100.0)
            assert len(tracks) == 3

        track_ids = sorted([t.track_id for t in tracks])
        assert len(track_ids) == 3

        # Frame 6-8: Candidate 2 enters writing posture (head-down occlusion, detection disappears)
        for f in range(6, 9):
            dets = [
                FaceDetection(bbox=(50.0, 100.0, 150.0, 220.0), score=0.95, landmarks=dummy_landmarks, area=12000.0, center_dist=0.3, is_primary=True),
                FaceDetection(bbox=(450.0, 100.0, 550.0, 220.0), score=0.95, landmarks=dummy_landmarks, area=12000.0, center_dist=0.3),
            ]
            tracks = tracker.update(dets, (480, 640), timestamp_ms=f * 100.0, is_writing_posture=True)
            active_or_occluded = [t for t in tracks if t.status in ("ACTIVE", "OCCLUDED")]
            assert len(active_or_occluded) == 3

        # Frame 9: Candidate 2 looks up again
        dets = [
            FaceDetection(bbox=(50.0, 100.0, 150.0, 220.0), score=0.95, landmarks=dummy_landmarks, area=12000.0, center_dist=0.3, is_primary=True),
            FaceDetection(bbox=(252.0, 102.0, 352.0, 222.0), score=0.95, landmarks=dummy_landmarks, area=12000.0, center_dist=0.1),
            FaceDetection(bbox=(450.0, 100.0, 550.0, 220.0), score=0.95, landmarks=dummy_landmarks, area=12000.0, center_dist=0.3),
        ]
        tracks = tracker.update(dets, (480, 640), timestamp_ms=900.0)
        final_ids = sorted([t.track_id for t in tracks if t.status == "ACTIVE"])
        assert final_ids == track_ids  # Track ID preserved through occlusion!

    def test_scenario_7_phone_detection(self, adapter, enrolled_students):
        """Scenario 7: Cell phone appears in exam frame."""
        engine = ExaminationTemporalFusionEngine()
        res_t = None
        all_events = []
        signals = FrameSignals(
            timestamp_ms=10000.0,
            frame_idx=1,
            face_detected=True,
            face_count=1,
            student_id="student_007",
            verification_status="MATCH",
            similarity=0.82,
            head_yaw=0.0,
            head_pitch=0.0,
            head_roll=0.0,
            head_direction="FORWARD",
            gaze_direction="SCREEN",
            is_gaze_on_screen=True,
            paper_detected=False,
            paper_confidence=0.0,
            is_writing_posture=False,
            writing_posture_score=0.0,
            person_count=1,
            phone_detected=True,
            phone_count=1,
            phone_max_conf=0.88,
            is_bona_fide=True,
            liveness_score=0.95,
            spoof_score=0.05,
        )
        for i in range(5):
            signals.timestamp_ms = 10000.0 + i * 100.0
            signals.frame_idx = i + 1
            res_t = engine.process_frame(signals)
            all_events.extend(res_t.telemetry_events)

        assert res_t.behavior_state == "PHONE_DETECTED_CONFIRMED"
        assert res_t.suspicion_score >= 70.0
        events = [e for e in all_events if e.event_type == "phone_detected"]
        assert len(events) >= 1
        assert events[0].requires_human_review is True

    def test_scenario_8_unknown_face_impersonation(self, adapter, enrolled_students):
        """Scenario 8: Unenrolled face / impersonation mismatch."""
        adapter.reset_temporal_state()
        impersonator_frame = get_student_base_frame(9)

        # Verify against student_008 (who looks completely different)
        res = adapter.process_frame(impersonator_frame, student_id="student_008", frame_idx=1)
        assert res.face_detected is True
        assert res.verification_status in ("MISMATCH", "UNCERTAIN")
        assert res.is_verified is False

    def test_scenario_9_possible_spoofing(self, adapter, enrolled_students):
        """Scenario 9: Presentation attack (print or screen replay spoof)."""
        engine = ExaminationTemporalFusionEngine()
        res_t = None
        all_events = []
        for i in range(10):
            signals = FrameSignals(
                timestamp_ms=10000.0 + i * 100.0,
                frame_idx=i + 1,
                face_detected=True,
                face_count=1,
                student_id="student_009",
                verification_status="MATCH",
                similarity=0.75,
                head_yaw=0.0,
                head_pitch=0.0,
                head_roll=0.0,
                head_direction="FORWARD",
                gaze_direction="SCREEN",
                is_gaze_on_screen=True,
                paper_detected=False,
                paper_confidence=0.0,
                is_writing_posture=False,
                writing_posture_score=0.0,
                person_count=1,
                phone_detected=False,
                phone_count=0,
                phone_max_conf=0.0,
                is_bona_fide=False,
                liveness_score=0.15,
                spoof_score=0.85,
            )
            res_t = engine.process_frame(signals)
            all_events.extend(res_t.telemetry_events)

        assert res_t.behavior_state == "SPOOF_SUSPECTED_CONFIRMED"
        assert res_t.suspicion_score >= 70.0
        events = [e for e in all_events if e.event_type == "possible_spoof"]
        assert len(events) >= 1
        assert events[0].requires_human_review is True

    def test_scenario_10_sustained_unusual_gaze(self, adapter, enrolled_students):
        """Scenario 10: Student sustains off-screen gaze away from screen & paper (> 2.5s)."""
        engine = ExaminationTemporalFusionEngine(offscreen_gaze_threshold_seconds=2.0)
        res_t = None
        all_events = []
        for i in range(25):
            signals = FrameSignals(
                timestamp_ms=10000.0 + i * 100.0,
                frame_idx=i + 1,
                face_detected=True,
                face_count=1,
                student_id="student_010",
                verification_status="MATCH",
                similarity=0.80,
                head_yaw=35.0,
                head_pitch=0.0,
                head_roll=0.0,
                head_direction="LEFT",
                gaze_direction="LOOKING_LEFT",
                is_gaze_on_screen=False,
                paper_detected=False,
                paper_confidence=0.0,
                is_writing_posture=False,
                writing_posture_score=0.0,
                person_count=1,
                phone_detected=False,
                phone_count=0,
                phone_max_conf=0.0,
                is_bona_fide=True,
                liveness_score=0.90,
                spoof_score=0.10,
            )
            res_t = engine.process_frame(signals)
            all_events.extend(res_t.telemetry_events)

        assert res_t.behavior_state == "SUSTAINED_OFFSCREEN_GAZE_CONFIRMED"
        assert res_t.suspicion_score >= 40.0
        events = [e for e in all_events if e.event_type == "sustained_offscreen_gaze"]
        assert len(events) >= 1
        assert events[0].requires_human_review is True
