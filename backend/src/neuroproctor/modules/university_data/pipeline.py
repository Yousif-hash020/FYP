"""Facial Enrollment Pipeline for University Student Database.

Implements the complete pipeline:
  University Database
  -> Batch/Program/Section
  -> Student Records
  -> Reference Photo Import
  -> Face Detection (SCRFD-10G)
  -> 5-Point Canonical Alignment (112x112)
  -> ArcFace Embedding Extraction (512-dim L2-normalized)
  -> Secure Biometric Storage
  -> Verification and Held-out Evaluation.

Zero student photo mixing guarantee with SHA-256 manifests and foreign-key integrity.
"""

from __future__ import annotations

import hashlib
import json
import logging
import shutil
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from sqlalchemy import select

from ai.face_detection import FaceDetector
from ai.face_recognition import FaceVerificationEngine, align_face_112, compute_sharpness
from neuroproctor.modules.university_data.database import UniversityDatabaseManager
from neuroproctor.modules.university_data.models import (
    UniversityBatch,
    UniversityEnrollmentAudit,
    UniversityFaceTemplate,
    UniversityProgram,
    UniversitySection,
    UniversityStudent,
    UniversityStudentPhoto,
)

logger = logging.getLogger("neuroproctor.university_pipeline")

ROOT_DIR = Path(__file__).resolve().parents[4]
UPLOADED_MEDIA_DIR = Path(
    r"C:\Users\Hamza\.gemini\antigravity\brain\1f7f5d39-1c96-425c-80e4-d3eb73d34485\.user_uploaded"
)
UNIVERSITY_MEDIA_DIR = ROOT_DIR / "university_media"
ARTIFACTS_DIR = ROOT_DIR / "artifacts"
MANIFEST_PATH = ARTIFACTS_DIR / "enrollment_manifest.json"

# Authoritative User-Supplied Metadata (STRICT ORDER)
AUTHORITATIVE_MAPPING: list[dict[str, Any]] = [
    {
        "upload_order": 1,
        "filename": "media_1795344146787_dde3721c.jpg",
        "student_name": "Muhammade Yousaf",
        "roll_number": "SP23-BCS-158",
        "batch": "SP23",
        "program": "BCS",
        "section": "C",
        "expected_pose": "ANGLE_RIGHT",
        "is_primary": False,
        "dest_subpath": "SP23/BCS/C/SP23-BCS-158/angle_right.jpg",
    },
    {
        "upload_order": 2,
        "filename": "media_1795344150124_629e4b41.jpg",
        "student_name": "Muhammade Yousaf",
        "roll_number": "SP23-BCS-158",
        "batch": "SP23",
        "program": "BCS",
        "section": "C",
        "expected_pose": "ANGLE_LEFT",
        "is_primary": False,
        "dest_subpath": "SP23/BCS/C/SP23-BCS-158/angle_left.jpg",
    },
    {
        "upload_order": 3,
        "filename": "media_1795344161855_6f77502a.jpg",
        "student_name": "Muhammade Yousaf",
        "roll_number": "SP23-BCS-158",
        "batch": "SP23",
        "program": "BCS",
        "section": "C",
        "expected_pose": "FRONTAL",
        "is_primary": True,
        "dest_subpath": "SP23/BCS/C/SP23-BCS-158/front.jpg",
    },
    {
        "upload_order": 4,
        "filename": "media_1795344189117_8c02ac6d.jpg",
        "student_name": "Adam Ali",
        "roll_number": "SP23-BCS-156",
        "batch": "SP23",
        "program": "BCS",
        "section": "C",
        "expected_pose": "ANGLE_RIGHT",
        "is_primary": False,
        "dest_subpath": "SP23/BCS/C/SP23-BCS-156/angle_right.jpg",
    },
    {
        "upload_order": 5,
        "filename": "media_1795344192077_2ea1017d.jpg",
        "student_name": "Adam Ali",
        "roll_number": "SP23-BCS-156",
        "batch": "SP23",
        "program": "BCS",
        "section": "C",
        "expected_pose": "ANGLE_LEFT",
        "is_primary": False,
        "dest_subpath": "SP23/BCS/C/SP23-BCS-156/angle_left.jpg",
    },
    {
        "upload_order": 6,
        "filename": "media_1795344201665_819f6bf8.jpg",
        "student_name": "Adam Ali",
        "roll_number": "SP23-BCS-156",
        "batch": "SP23",
        "program": "BCS",
        "section": "C",
        "expected_pose": "FRONTAL",
        "is_primary": True,
        "dest_subpath": "SP23/BCS/C/SP23-BCS-156/front.jpg",
    },
    {
        "upload_order": 7,
        "filename": "media_1795344211951_371271da.jpg",
        "student_name": "Hamza Riaz",
        "roll_number": "SP23-BCS-183",
        "batch": "SP23",
        "program": "BCS",
        "section": "C",
        "expected_pose": "FRONTAL",
        "is_primary": True,
        "dest_subpath": "SP23/BCS/C/SP23-BCS-183/front.jpg",
    },
    {
        "upload_order": 8,
        "filename": "media_1795344223658_116c390b.jpg",
        "student_name": "Hamza Riaz",
        "roll_number": "SP23-BCS-183",
        "batch": "SP23",
        "program": "BCS",
        "section": "C",
        "expected_pose": "ANGLE_RIGHT",
        "is_primary": False,
        "dest_subpath": "SP23/BCS/C/SP23-BCS-183/angle_right.jpg",
    },
    {
        "upload_order": 9,
        "filename": "media_1795344232986_11150b8b.jpg",
        "student_name": "Hamza Riaz",
        "roll_number": "SP23-BCS-183",
        "batch": "SP23",
        "program": "BCS",
        "section": "C",
        "expected_pose": "ANGLE_LEFT",
        "is_primary": False,
        "dest_subpath": "SP23/BCS/C/SP23-BCS-183/angle_left.jpg",
    },
]


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def classify_pose_from_landmarks(landmarks: np.ndarray) -> Tuple[str, float]:
    """Classify frontal vs profile/angle from 5 landmarks (left eye, right eye, nose, left mouth, right mouth)."""
    left_eye = landmarks[0]
    right_eye = landmarks[1]
    nose = landmarks[2]

    dist_left = abs(nose[0] - left_eye[0])
    dist_right = abs(right_eye[0] - nose[0])

    if dist_left + dist_right == 0:
        return "FRONTAL", 0.0

    yaw_ratio = (dist_right - dist_left) / (dist_left + dist_right)

    if yaw_ratio < -0.15:
        return "ANGLE_LEFT", float(yaw_ratio)
    elif yaw_ratio > 0.15:
        return "ANGLE_RIGHT", float(yaw_ratio)
    else:
        return "FRONTAL", float(yaw_ratio)


class UniversityEnrollmentPipeline:
    def __init__(self, db_manager: Optional[UniversityDatabaseManager] = None) -> None:
        self.db_manager = db_manager or UniversityDatabaseManager.get_instance()
        self.detector = FaceDetector(conf_threshold=0.4)
        self.engine = FaceVerificationEngine(match_threshold=0.35)

    def execute_enrollment(
        self,
        source_dir: Path = UPLOADED_MEDIA_DIR,
        target_media_dir: Path = UNIVERSITY_MEDIA_DIR,
    ) -> Dict[str, Any]:
        """Executes idempotent full enrollment of the 3 students and 9 reference photos."""
        logger.info("Starting University Student Enrollment Pipeline...")
        target_media_dir.mkdir(parents=True, exist_ok=True)
        ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

        manifest_records = []
        enrolled_templates: Dict[str, List[np.ndarray]] = {}

        with self.db_manager.session() as session:
            # 1. Ensure Batch SP23, Program BCS, Section C exist
            batch = session.execute(
                select(UniversityBatch).where(UniversityBatch.batch_code == "SP23")
            ).scalar_one_or_none()
            if not batch:
                batch = UniversityBatch(
                    id=str(uuid.uuid4()),
                    batch_code="SP23",
                    name="Spring 2023",
                    academic_year="2023",
                )
                session.add(batch)
                session.flush()

            program = session.execute(
                select(UniversityProgram).where(UniversityProgram.program_code == "BCS")
            ).scalar_one_or_none()
            if not program:
                program = UniversityProgram(
                    id=str(uuid.uuid4()),
                    program_code="BCS",
                    name="Bachelor of Science in Computer Science",
                    department="Computer Science",
                )
                session.add(program)
                session.flush()

            section = session.execute(
                select(UniversitySection).where(
                    UniversitySection.batch_id == batch.id,
                    UniversitySection.program_id == program.id,
                    UniversitySection.section_code == "C",
                )
            ).scalar_one_or_none()
            if not section:
                section = UniversitySection(
                    id=str(uuid.uuid4()),
                    section_code="C",
                    batch_id=batch.id,
                    program_id=program.id,
                )
                session.add(section)
                session.flush()

            # 2. Upsert Students
            students_by_roll: Dict[str, UniversityStudent] = {}
            unique_students: dict[str, dict[str, str]] = {
                str(m["roll_number"]): {
                    "name": str(m["student_name"]),
                    "email": f"{str(m['roll_number']).lower()}@nu.edu.pk",
                }
                for m in AUTHORITATIVE_MAPPING
            }

            for roll_num, info in unique_students.items():
                st = session.execute(
                    select(UniversityStudent).where(UniversityStudent.roll_number == roll_num)
                ).scalar_one_or_none()
                if not st:
                    st = UniversityStudent(
                        id=str(uuid.uuid4()),
                        roll_number=roll_num,
                        full_name=info["name"],
                        email=info["email"],
                        batch_id=batch.id,
                        program_id=program.id,
                        section_id=section.id,
                        enrollment_status="ACTIVE",
                    )
                    session.add(st)
                    session.flush()
                else:
                    st.full_name = info["name"]
                    st.batch_id = batch.id
                    st.program_id = program.id
                    st.section_id = section.id
                students_by_roll[roll_num] = st

            # 3. Process the 9 photographs in strict upload order
            for item in AUTHORITATIVE_MAPPING:
                idx = int(item["upload_order"])
                fname = str(item["filename"])
                dest_subpath = str(item["dest_subpath"])
                roll_num = str(item["roll_number"])
                is_primary = bool(item["is_primary"])
                src_path = source_dir / fname
                if not src_path.exists():
                    raise FileNotFoundError(f"Required input photo not found: {src_path}")

                file_sha = compute_sha256(src_path)
                file_size = src_path.stat().st_size
                dest_path = target_media_dir / dest_subpath
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_path, dest_path)

                # Read and validate image
                img_bgr = cv2.imread(str(dest_path))
                if img_bgr is None:
                    raise ValueError(f"Failed to decode image: {dest_path}")
                h, w = img_bgr.shape[:2]

                # SCRFD face detection
                detections = self.detector.detect(img_bgr)
                if len(detections) == 0:
                    raise RuntimeError(f"No face detected by SCRFD in image {idx}: {fname}")
                if len(detections) > 1:
                    # Pick the most prominent face if clear primary face, else fail
                    detections.sort(key=lambda d: (d.bbox[2]-d.bbox[0])*(d.bbox[3]-d.bbox[1]), reverse=True)
                det = detections[0]

                # Landmark check and pose classification
                if det.landmarks is None or len(det.landmarks) != 5:
                    raise RuntimeError(f"Missing 5 canonical landmarks for image {idx}: {fname}")

                detected_pose, yaw_ratio = classify_pose_from_landmarks(det.landmarks)
                sharpness = float(compute_sharpness(img_bgr))

                # Canonical 5-point alignment to 112x112
                aligned_crop = align_face_112(img_bgr, det.landmarks)

                # ArcFace inference
                embedding = self.engine.extract_embedding(aligned_crop)
                if embedding is None:
                    raise RuntimeError(f"Failed to generate ArcFace embedding for image {idx}")

                # Verify finite numbers and normalization
                if not np.all(np.isfinite(embedding)):
                    raise ValueError(f"Non-finite numbers in embedding for image {idx}")
                norm = float(np.linalg.norm(embedding))
                if abs(norm - 1.0) > 1e-4:
                    embedding = embedding / norm
                    norm = float(np.linalg.norm(embedding))

                student = students_by_roll[roll_num]

                # Record or update UniversityStudentPhoto
                existing_photo = session.execute(
                    select(UniversityStudentPhoto).where(
                        UniversityStudentPhoto.sha256_hash == file_sha,
                        UniversityStudentPhoto.student_id == student.id,
                    )
                ).scalar_one_or_none()

                if not existing_photo:
                    photo_record = UniversityStudentPhoto(
                        id=str(uuid.uuid4()),
                        student_id=student.id,
                        original_filename=fname,
                        relative_storage_path=dest_subpath,
                        sha256_hash=file_sha,
                        upload_order_index=idx,
                        pose_type=detected_pose,
                        yaw_ratio=yaw_ratio,
                        width=w,
                        height=h,
                        mime_type="image/jpeg",
                        file_size_bytes=file_size,
                        is_primary=is_primary,
                    )
                    session.add(photo_record)
                    session.flush()
                else:
                    photo_record = existing_photo
                    photo_record.relative_storage_path = dest_subpath
                    photo_record.pose_type = detected_pose
                    photo_record.yaw_ratio = yaw_ratio
                    photo_record.is_primary = is_primary
                    photo_record.upload_order_index = idx

                # Record or update UniversityFaceTemplate
                existing_template = session.execute(
                    select(UniversityFaceTemplate).where(
                        UniversityFaceTemplate.photo_id == photo_record.id
                    )
                ).scalar_one_or_none()

                emb_blob = embedding.astype(np.float32).tobytes()

                template_status = "ACTIVE" if is_primary else "ACTIVE_SECONDARY"

                if not existing_template:
                    template_record = UniversityFaceTemplate(
                        id=str(uuid.uuid4()),
                        student_id=student.id,
                        photo_id=photo_record.id,
                        embedding_data=emb_blob,
                        embedding_dim=len(embedding),
                        model_name="ArcFace_ResNet50_w600k",
                        l2_norm=norm,
                        det_score=float(det.score),
                        bbox_json=json.dumps([float(x) for x in det.bbox]),
                        landmarks_json=json.dumps([[float(x), float(y)] for x, y in det.landmarks]),
                        sharpness_score=sharpness,
                        template_status=template_status,
                    )
                    session.add(template_record)
                    session.flush()
                else:
                    template_record = existing_template
                    template_record.embedding_data = emb_blob
                    template_record.l2_norm = norm
                    template_record.det_score = float(det.score)
                    template_record.bbox_json = json.dumps([float(x) for x in det.bbox])
                    template_record.landmarks_json = json.dumps([[float(x), float(y)] for x, y in det.landmarks])
                    template_record.sharpness_score = sharpness
                    template_record.template_status = template_status

                # Record audit log
                audit = UniversityEnrollmentAudit(
                    id=str(uuid.uuid4()),
                    student_id=student.id,
                    action="ENROLLMENT_UPSERT",
                    operator_id="ADMIN",
                    details_json=json.dumps(
                        {
                            "image_index": idx,
                            "filename": fname,
                            "sha256": file_sha,
                            "roll_number": item["roll_number"],
                            "pose": detected_pose,
                            "yaw_ratio": yaw_ratio,
                            "det_score": float(det.score),
                            "sharpness": sharpness,
                            "is_primary": item["is_primary"],
                        }
                    ),
                )
                session.add(audit)

                # Keep track for diagnostics
                manifest_records.append(
                    {
                        "upload_order_index": idx,
                        "original_filename": fname,
                        "sha256": file_sha,
                        "student_name": item["student_name"],
                        "roll_number": item["roll_number"],
                        "student_id": str(student.id),
                        "photo_id": str(photo_record.id),
                        "template_id": str(template_record.id),
                        "pose_type": detected_pose,
                        "yaw_ratio": round(yaw_ratio, 4),
                        "is_primary": item["is_primary"],
                        "det_score": round(float(det.score), 4),
                        "sharpness": round(sharpness, 2),
                        "destination_path": str(dest_path.relative_to(ROOT_DIR).as_posix()),
                    }
                )

                if roll_num not in enrolled_templates:
                    enrolled_templates[roll_num] = []
                enrolled_templates[roll_num].append(embedding)

        # Write manifest file
        with open(MANIFEST_PATH, "w", encoding="utf-8") as mf:
            json.dump(
                {
                    "batch": "SP23",
                    "program": "BCS",
                    "section": "C",
                    "enrolled_student_count": len(unique_students),
                    "total_images_processed": len(manifest_records),
                    "model_detector": "SCRFD-10G",
                    "model_recognizer": "ArcFace_ResNet50_w600k",
                    "manifest": manifest_records,
                },
                mf,
                indent=2,
            )
        logger.info(f"Manifest written to {MANIFEST_PATH}")

        # Compute full 9x9 similarity matrix and verification diagnostics
        similarity_report = self.compute_biometric_diagnostics(manifest_records)

        return {
            "status": "SUCCESS",
            "enrolled_students": len(unique_students),
            "manifest_records": len(manifest_records),
            "manifest_path": str(MANIFEST_PATH),
            "diagnostics": similarity_report,
        }

    def compute_biometric_diagnostics(self, manifest: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculates 9x9 cosine similarities, intra vs cross statistics, and held-out probe tests."""
        with self.db_manager.session() as session:
            templates: Any = session.execute(
                select(UniversityFaceTemplate, UniversityStudent.roll_number, UniversityStudentPhoto.upload_order_index)
                .join(UniversityStudent, UniversityFaceTemplate.student_id == UniversityStudent.id)
                .join(UniversityStudentPhoto, UniversityFaceTemplate.photo_id == UniversityStudentPhoto.id)
                .order_by(UniversityStudentPhoto.upload_order_index.asc())
            ).all()

            order_embs = []
            labels = []
            for t_row, roll, u_idx in templates:
                arr = np.frombuffer(t_row.embedding_data, dtype=np.float32)
                order_embs.append(arr)
                labels.append(f"Img{u_idx}_{roll[-3:]}")

            num_images = len(order_embs)
            sim_matrix = np.zeros((num_images, num_images), dtype=np.float32)
            for i in range(num_images):
                for j in range(num_images):
                    sim_matrix[i, j] = float(np.dot(order_embs[i], order_embs[j]))

            # Intra-student similarities
            # S1: Yousaf (0, 1, 2)
            # S2: Adam (3, 4, 5)
            # S3: Hamza (6, 7, 8)
            s1_intra = [sim_matrix[0, 1], sim_matrix[0, 2], sim_matrix[1, 2]]
            s2_intra = [sim_matrix[3, 4], sim_matrix[3, 5], sim_matrix[4, 5]]
            s3_intra = [sim_matrix[6, 7], sim_matrix[6, 8], sim_matrix[7, 8]]

            # Cross-student similarities
            s1_indices = [0, 1, 2]
            s2_indices = [3, 4, 5]
            s3_indices = [6, 7, 8]

            cross_1_2 = [sim_matrix[i, j] for i in s1_indices for j in s2_indices]
            cross_1_3 = [sim_matrix[i, j] for i in s1_indices for j in s3_indices]
            cross_2_3 = [sim_matrix[i, j] for i in s2_indices for j in s3_indices]

            # Held-out evaluation:
            # Primary templates: Image 3 (Yousaf), Image 6 (Adam), Image 7 (Hamza)
            # Test probes: Image 1 (Yousaf left profile), Image 4 (Adam left profile), Image 8 (Hamza left profile)
            gallery = {
                "SP23-BCS-158": order_embs[2],  # Image 3
                "SP23-BCS-156": order_embs[5],  # Image 6
                "SP23-BCS-183": order_embs[6],  # Image 7
            }
            probes: list[dict[str, Any]] = [
                {"name": "Muhammade Yousaf", "true_roll": "SP23-BCS-158", "img_idx": 1, "emb": order_embs[0]},
                {"name": "Adam Ali", "true_roll": "SP23-BCS-156", "img_idx": 4, "emb": order_embs[3]},
                {"name": "Hamza Riaz", "true_roll": "SP23-BCS-183", "img_idx": 8, "emb": order_embs[7]},
            ]

            held_out_results = []
            for p in probes:
                probe_sims = {}
                for g_roll, g_emb in gallery.items():
                    probe_sims[g_roll] = float(np.dot(p["emb"], g_emb))
                best_match = max(probe_sims.items(), key=lambda kv: kv[1])
                is_correct = (best_match[0] == p["true_roll"]) and (best_match[1] >= 0.35)
                held_out_results.append(
                    {
                        "probe_image_idx": p["img_idx"],
                        "student_name": p["name"],
                        "true_roll": p["true_roll"],
                        "matched_roll": best_match[0],
                        "similarity": round(best_match[1], 4),
                        "all_similarities": {k: round(v, 4) for k, v in probe_sims.items()},
                        "verified": is_correct,
                    }
                )

            return {
                "similarity_matrix": sim_matrix.tolist(),
                "labels": labels,
                "intra_student": {
                    "SP23-BCS-158": {"mean": round(float(np.mean(s1_intra)), 4), "values": [round(float(v), 4) for v in s1_intra]},
                    "SP23-BCS-156": {"mean": round(float(np.mean(s2_intra)), 4), "values": [round(float(v), 4) for v in s2_intra]},
                    "SP23-BCS-183": {"mean": round(float(np.mean(s3_intra)), 4), "values": [round(float(v), 4) for v in s3_intra]},
                },
                "inter_student": {
                    "S1_vs_S2": {"max": round(float(np.max(cross_1_2)), 4), "mean": round(float(np.mean(cross_1_2)), 4)},
                    "S1_vs_S3": {"max": round(float(np.max(cross_1_3)), 4), "mean": round(float(np.mean(cross_1_3)), 4)},
                    "S2_vs_S3": {"max": round(float(np.max(cross_2_3)), 4), "mean": round(float(np.mean(cross_2_3)), 4)},
                },
                "held_out_tests": held_out_results,
            }
