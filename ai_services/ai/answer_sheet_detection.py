"""
NeuroProctor AI — Answer-Sheet Awareness & Desk-Region Detection.
Modular, technically rigorous solution for detecting handwritten answer sheets,
desk workspace regions, writing posture, and temporal writing activity during examinations.

Note: As verified in Model Inventory, existing trained YOLO weights do not contain
a dedicated answer-sheet or notebook class. This module implements a robust,
multi-modal architecture using:
  1. Configurable desk-region spatial context
  2. OpenCV geometric and visual photometric analysis (quadrilateral contour, aspect ratio, paper brightness)
  3. Biometric writing posture estimation (head pitch, downward gaze, desk zone proximity)
  4. Temporal correlation and smoothing
  5. Dataset collection and annotation exporter for future supervised training
"""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass, field, asdict
from typing import Optional, Tuple, List, Dict, Any
from pathlib import Path
import json
import time
import cv2
import numpy as np


@dataclass
class AnswerSheetDetectionResult:
    """Standardized result for answer sheet and writing workspace detection."""
    detected: bool
    confidence: float                        # [0.0, 1.0]
    status: str                              # "DETECTED", "NOT_DETECTED", "UNCERTAIN", "UNKNOWN"
    paper_bbox: Optional[Tuple[float, float, float, float]] = None  # (x1, y1, x2, y2) in pixels
    quad_contour: Optional[List[Tuple[float, float]]] = None        # 4 corner vertices
    aspect_ratio: float = 0.0
    area_ratio: float = 0.0                  # paper area / frame area
    desk_zone_bbox: Optional[Tuple[float, float, float, float]] = None
    writing_posture_score: float = 0.0       # [0.0, 1.0]
    is_writing_posture: bool = False
    writing_motion_detected: bool = False
    method: str = "COMPOSITE"
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["confidence"] = round(self.confidence, 4)
        d["aspect_ratio"] = round(self.aspect_ratio, 2)
        d["area_ratio"] = round(self.area_ratio, 4)
        d["writing_posture_score"] = round(self.writing_posture_score, 3)
        return d


class AnswerSheetDetectorInterface(ABC):
    """Abstract Base Class for Answer Sheet Detectors."""

    @abstractmethod
    def detect(
        self,
        frame: np.ndarray,
        face_bbox: Optional[Tuple[float, float, float, float]] = None,
        head_pitch: Optional[float] = None,
        gaze_direction: Optional[str] = None,
        prev_frame: Optional[np.ndarray] = None,
    ) -> AnswerSheetDetectionResult:
        """Analyzes frame for physical answer sheet presence and writing activity."""
        pass


@dataclass
class DeskZoneConfig:
    """Configurable desk region of interest (ROI) relative coordinates [0.0, 1.0]."""
    y_min: float = 0.50   # Desk typically begins at lower 50% of webcam frame
    y_max: float = 1.00   # Extends to bottom edge
    x_min: float = 0.05   # Margins left/right
    x_max: float = 0.95
    min_paper_area_ratio: float = 0.02   # At least 2% of frame area
    max_paper_area_ratio: float = 0.50   # At most 50% of frame area
    min_aspect_ratio: float = 0.65       # Standard paper/notebook aspect ratio range
    max_aspect_ratio: float = 2.80       # Allowing for perspective foreshortening
    brightness_threshold: float = 110.0  # Paper is typically lighter than desk surface
    saturation_threshold: float = 90.0   # Paper has lower color saturation (white/cream)


class GeometricPaperDetector:
    """
    OpenCV photometric and geometric paper detector.
    Identifies rectangular/quadrilateral paper-like surfaces in the desk region.
    """

    def __init__(self, config: Optional[DeskZoneConfig] = None):
        self.config = config or DeskZoneConfig()

    def detect(self, frame: np.ndarray) -> Tuple[bool, float, str, Optional[Tuple[float, float, float, float]], Optional[List[Tuple[float, float]]], Dict[str, Any]]:
        """
        Extracts quadrilateral paper sheet candidates in desk ROI.
        Returns: (detected, confidence, status, bbox, quad_pts, metrics)
        """
        if frame is None or frame.size == 0 or frame.ndim != 3:
            return False, 0.0, "UNKNOWN", None, None, {"reason": "invalid_frame"}

        h, w = frame.shape[:2]
        frame_area = float(h * w)

        # Desk zone bounds
        dy1 = int(self.config.y_min * h)
        dy2 = int(self.config.y_max * h)
        dx1 = int(self.config.x_min * w)
        dx2 = int(self.config.x_max * w)

        if dy2 <= dy1 or dx2 <= dx1:
            return False, 0.0, "UNKNOWN", None, None, {"reason": "invalid_desk_zone"}

        desk_roi = frame[dy1:dy2, dx1:dx2]
        desk_h, desk_w = desk_roi.shape[:2]

        # Convert to HSV & Grayscale
        gray = cv2.cvtColor(desk_roi, cv2.COLOR_BGR2GRAY)
        hsv = cv2.cvtColor(desk_roi, cv2.COLOR_BGR2HSV)
        val = hsv[:, :, 2]
        sat = hsv[:, :, 1]

        # Paper mask: high value (brightness), low saturation (white / light-colored)
        paper_mask = (val >= self.config.brightness_threshold) & (sat <= self.config.saturation_threshold)
        paper_mask_uint8 = (paper_mask.astype(np.uint8)) * 255

        # Morphological closing to bridge text and ruled lines
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))
        closed = cv2.morphologyEx(paper_mask_uint8, cv2.MORPH_CLOSE, kernel, iterations=2)

        # Edge detection
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(blurred, 40, 120)
        combined = cv2.bitwise_or(closed, edges)

        contours, _ = cv2.findContours(combined, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        best_cand: Optional[Dict[str, Any]] = None
        best_bbox: Optional[Tuple[float, float, float, float]] = None
        best_quad: Optional[List[Tuple[float, float]]] = None
        best_score = 0.0

        for cnt in contours:
            area = cv2.contourArea(cnt)
            area_ratio = area / frame_area
            if area_ratio < self.config.min_paper_area_ratio or area_ratio > self.config.max_paper_area_ratio:
                continue

            peri = cv2.arcLength(cnt, True)
            approx = cv2.approxPolyDP(cnt, 0.03 * peri, True)

            # Accept 4-sided quadrilaterals (or 4-6 vertices due to minor occlusions by hands/pen)
            if len(approx) in (4, 5, 6) and cv2.isContourConvex(approx):
                # Compute bounding box and aspect ratio
                rect = cv2.minAreaRect(cnt)
                rw, rh = rect[1]
                if rw < 8 or rh < 8:
                    continue
                aspect = max(rw, rh) / min(rw, rh)

                if self.config.min_aspect_ratio <= aspect <= self.config.max_aspect_ratio:
                    # Evaluate paper surface homogeneity
                    mask_cand = np.zeros((desk_h, desk_w), dtype=np.uint8)
                    cv2.drawContours(mask_cand, [cnt], -1, 255, -1)
                    raw_mean_val = cv2.mean(val, mask=mask_cand)
                    raw_mean_sat = cv2.mean(sat, mask=mask_cand)
                    mean_val = float(raw_mean_val[0] if isinstance(raw_mean_val, Sequence) else raw_mean_val)
                    mean_sat = float(raw_mean_sat[0] if isinstance(raw_mean_sat, Sequence) else raw_mean_sat)

                    # Strict photometric reject for colored non-paper objects (e.g. red binders, books, dark screens)
                    if mean_sat > self.config.saturation_threshold:
                        continue

                    # Verify internal photometric fill (surface must be predominantly light/paper, not hollow edge)
                    cand_mask_area = float(cv2.countNonZero(mask_cand))
                    cand_paper_pixels = float(cv2.countNonZero(cv2.bitwise_and(closed, closed, mask=mask_cand)))
                    fill_ratio = (cand_paper_pixels / cand_mask_area) if cand_mask_area > 0 else 0.0
                    if fill_ratio < 0.35:
                        continue

                    # Score candidate based on brightness, low saturation, and reasonable area
                    score = (
                        0.35 * min(1.0, area_ratio / 0.15) +
                        0.30 * min(1.0, mean_val / 200.0) +
                        0.20 * max(0.0, 1.0 - (mean_sat / 100.0)) +
                        0.15 * fill_ratio
                    )

                    if score > best_score:
                        best_score = score
                        # Translate back to full frame coordinates
                        bx, by, bw_b, bh_b = cv2.boundingRect(cnt)
                        global_bbox = (
                            float(dx1 + bx),
                            float(dy1 + by),
                            float(dx1 + bx + bw_b),
                            float(dy1 + by + bh_b)
                        )
                        global_quad = [(float(dx1 + p[0][0]), float(dy1 + p[0][1])) for p in approx]
                        best_bbox = global_bbox
                        best_quad = global_quad
                        best_cand = {
                            "bbox": global_bbox,
                            "quad": global_quad,
                            "aspect": aspect,
                            "area_ratio": area_ratio,
                            "score": score,
                            "mean_val": mean_val,
                            "mean_sat": mean_sat,
                        }

        if best_cand is not None and best_score >= 0.55:
            conf = min(0.96, best_score * 0.95 + 0.10)
            return True, conf, "DETECTED", best_bbox, best_quad, best_cand
        elif best_cand is not None and best_score >= 0.35:
            conf = float(best_score * 0.8)
            return False, conf, "UNCERTAIN", best_bbox, best_quad, best_cand
        else:
            # Insufficient evidence to determine paper presence
            return False, 0.0, "UNKNOWN", None, None, {"reason": "no_paper_contour_meeting_constraints"}


class WritingPostureEstimator:
    """
    Estimates student writing posture and hand movement in desk zone.
    Combines biometric signals (downward head pitch, downward gaze) with motion.
    """

    def __init__(self) -> None:
        self.prev_gray_desk: Optional[np.ndarray] = None
        self.last_motion_score: float = 0.0

    def estimate(
        self,
        frame: np.ndarray,
        head_pitch: Optional[float] = None,
        gaze_direction: Optional[str] = None,
        desk_bbox: Optional[Tuple[float, float, float, float]] = None,
    ) -> Tuple[bool, float, bool]:
        """
        Returns: (is_writing_posture, posture_score, writing_motion_detected)
        """
        posture_score = 0.0
        motion_detected = False

        # 1. Biometric Downward Head Pitch
        # In examination writing, head pitch is typically tilted downward (-12° to -45°)
        if head_pitch is not None:
            if -48.0 <= head_pitch <= -10.0:
                # Prime writing angle
                posture_score += 0.45
            elif -10.0 < head_pitch <= 0.0:
                # Moderate forward-neutral angle
                posture_score += 0.15
            elif head_pitch < -48.0:
                # Very deep downward tilt (often writing near bottom of sheet)
                posture_score += 0.35

        # 2. Gaze Direction
        if gaze_direction in ("ANSWER_SHEET", "LOOKING_DOWN"):
            posture_score += 0.35
        elif gaze_direction == "SCREEN":
            posture_score += 0.05
        elif gaze_direction in ("LOOKING_LEFT", "LOOKING_RIGHT", "LOOKING_UP"):
            # Looking away from writing area
            posture_score = max(0.0, posture_score - 0.25)

        # 3. Motion / Optical Flow in Desk Zone
        if frame is not None and frame.size > 0:
            h, w = frame.shape[:2]
            dy1 = int(desk_bbox[1]) if desk_bbox else int(0.55 * h)
            dy2 = int(desk_bbox[3]) if desk_bbox else h
            dx1 = int(desk_bbox[0]) if desk_bbox else 0
            dx2 = int(desk_bbox[2]) if desk_bbox else w

            desk_crop = frame[dy1:dy2, dx1:dx2]
            if desk_crop.size > 0:
                gray_desk = cv2.cvtColor(desk_crop, cv2.COLOR_BGR2GRAY)
                if self.prev_gray_desk is not None and self.prev_gray_desk.shape == gray_desk.shape:
                    diff = cv2.absdiff(gray_desk, self.prev_gray_desk)
                    motion_pixels = np.sum(diff > 25)
                    motion_ratio = motion_pixels / float(desk_crop.shape[0] * desk_crop.shape[1])
                    # Subtle localized motion (typical of hand writing: 0.5% to 8% of desk area)
                    if 0.005 <= motion_ratio <= 0.12:
                        motion_detected = True
                        posture_score += 0.20
                    elif motion_ratio > 0.12:
                        # Large gross movement (shifting posture)
                        posture_score += 0.05
                    self.last_motion_score = float(motion_ratio)
                self.prev_gray_desk = gray_desk

        final_score = float(np.clip(posture_score, 0.0, 1.0))
        is_writing = (final_score >= 0.50)
        return is_writing, final_score, motion_detected


class CompositeAnswerSheetDetector(AnswerSheetDetectorInterface):
    """
    Production Examination-Aware Answer Sheet Detector.
    Integrates geometric analysis, desk context, writing posture estimation,
    and temporal smoothing.
    """

    def __init__(self, desk_config: Optional[DeskZoneConfig] = None):
        self.desk_config = desk_config or DeskZoneConfig()
        self.geometric_detector = GeometricPaperDetector(self.desk_config)
        self.posture_estimator = WritingPostureEstimator()

        # Temporal smoothing state
        self.history_detected: List[bool] = []
        self.history_confidence: List[float] = []
        self.history_len = 10
        self.last_stable_bbox: Optional[Tuple[float, float, float, float]] = None

    def detect(
        self,
        frame: np.ndarray,
        face_bbox: Optional[Tuple[float, float, float, float]] = None,
        head_pitch: Optional[float] = None,
        gaze_direction: Optional[str] = None,
        prev_frame: Optional[np.ndarray] = None,
    ) -> AnswerSheetDetectionResult:
        """Executes multi-modal answer sheet and writing workspace detection."""
        if frame is None or frame.size == 0 or frame.ndim != 3:
            return AnswerSheetDetectionResult(
                detected=False,
                confidence=0.0,
                status="UNKNOWN",
                method="INVALID_INPUT"
            )

        h, w = frame.shape[:2]
        desk_bbox = (
            float(self.desk_config.x_min * w),
            float(self.desk_config.y_min * h),
            float(self.desk_config.x_max * w),
            float(self.desk_config.y_max * h)
        )

        # 1. Geometric detection
        geom_detected, geom_conf, geom_status, paper_box, quad_pts, metrics = (
            self.geometric_detector.detect(frame)
        )

        # 2. Writing posture estimation
        is_writing, posture_score, motion_detected = self.posture_estimator.estimate(
            frame,
            head_pitch=head_pitch,
            gaze_direction=gaze_direction,
            desk_bbox=paper_box or desk_bbox,
        )

        # 3. Multi-modal fusion
        aspect_ratio = float(metrics.get("aspect", 0.0))
        area_ratio = float(metrics.get("area_ratio", 0.0))

        if geom_detected:
            # Paper contour verified geometrically
            combined_conf = min(0.98, geom_conf * 0.70 + posture_score * 0.30)
            status = "DETECTED"
            final_detected = True
            self.last_stable_bbox = paper_box
        elif is_writing and posture_score >= 0.65:
            # Writing posture confirmed with downward gaze and head pitch,
            # desk area active even if exact paper contour is partially occluded
            status = "DETECTED"
            final_detected = True
            combined_conf = min(0.85, 0.50 + posture_score * 0.35)
            paper_box = paper_box or self.last_stable_bbox or desk_bbox
        elif geom_status == "UNCERTAIN" or (is_writing and posture_score >= 0.40):
            status = "UNCERTAIN"
            final_detected = False
            combined_conf = max(geom_conf, posture_score * 0.6)
            paper_box = paper_box or self.last_stable_bbox
        else:
            status = "UNKNOWN"
            final_detected = False
            combined_conf = 0.0

        # Temporal smoothing
        self.history_detected.append(final_detected)
        self.history_confidence.append(combined_conf)
        if len(self.history_detected) > self.history_len:
            self.history_detected.pop(0)
            self.history_confidence.pop(0)

        smoothed_conf = float(np.mean(self.history_confidence))
        smoothed_detected = (sum(self.history_detected) >= len(self.history_detected) // 2)

        return AnswerSheetDetectionResult(
            detected=smoothed_detected,
            confidence=round(smoothed_conf, 4),
            status=status if smoothed_detected or status == "UNCERTAIN" else "UNKNOWN",
            paper_bbox=paper_box,
            quad_contour=quad_pts,
            aspect_ratio=round(aspect_ratio, 2),
            area_ratio=round(area_ratio, 4),
            desk_zone_bbox=desk_bbox,
            writing_posture_score=round(posture_score, 3),
            is_writing_posture=is_writing,
            writing_motion_detected=motion_detected,
            method="GEOMETRIC_AND_POSTURE_FUSION",
            details={
                "geom_status": geom_status,
                "geom_conf": round(geom_conf, 3),
                "posture_score": round(posture_score, 3),
                "motion_detected": motion_detected,
            }
        )


class AnswerSheetDatasetCollector:
    """
    Dataset collection and annotation exporter for future supervised YOLO/Vision models.
    Saves webcam frames along with YOLO-format annotations for:
      class 0: answer_sheet
      class 1: notebook
      class 2: writing_hand
    """

    def __init__(self, output_dir: Optional[str] = None):
        if output_dir is None:
            output_dir = str(Path(__file__).resolve().parent.parent / "data" / "answer_sheet_dataset")
        self.output_dir = Path(output_dir)
        self.images_dir = self.output_dir / "images"
        self.labels_dir = self.output_dir / "labels"
        self.manifest_file = self.output_dir / "dataset_manifest.json"

        self.images_dir.mkdir(parents=True, exist_ok=True)
        self.labels_dir.mkdir(parents=True, exist_ok=True)
        self.samples_collected = 0

    def record_sample(
        self,
        frame: np.ndarray,
        paper_bbox: Optional[Tuple[float, float, float, float]],
        label_class: str = "answer_sheet",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """Saves image and generates normalized YOLO format bounding box annotation."""
        if frame is None or frame.size == 0 or paper_bbox is None:
            return None

        h, w = frame.shape[:2]
        x1, y1, x2, y2 = paper_bbox
        x1, y1 = max(0.0, x1), max(0.0, y1)
        x2, y2 = min(float(w), x2), min(float(h), y2)

        if x2 <= x1 or y2 <= y1:
            return None

        # Normalized coordinates for YOLO
        x_center = ((x1 + x2) / 2.0) / w
        y_center = ((y1 + y2) / 2.0) / h
        box_w = (x2 - x1) / w
        box_h = (y2 - y1) / h

        class_map = {"answer_sheet": 0, "notebook": 1, "writing_hand": 2}
        cls_id = class_map.get(label_class, 0)

        sample_id = f"sample_{int(time.time() * 1000)}_{self.samples_collected:05d}"
        img_path = self.images_dir / f"{sample_id}.jpg"
        lbl_path = self.labels_dir / f"{sample_id}.txt"

        # Write image
        cv2.imwrite(str(img_path), frame)

        # Write YOLO annotation
        lbl_line = f"{cls_id} {x_center:.6f} {y_center:.6f} {box_w:.6f} {box_h:.6f}\n"
        with open(lbl_path, "w", encoding="utf-8") as f:
            f.write(lbl_line)

        self.samples_collected += 1
        return sample_id

    def export_summary(self) -> Dict[str, Any]:
        """Generates summary report of the collected dataset."""
        summary = {
            "dataset_path": str(self.output_dir),
            "total_samples": self.samples_collected,
            "classes": {0: "answer_sheet", 1: "notebook", 2: "writing_hand"},
            "format": "YOLO 1.0 (normalized x_center, y_center, width, height)",
            "purpose": "Future supervised fine-tuning of dedicated answer-sheet detector",
        }
        with open(self.manifest_file, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        return summary
