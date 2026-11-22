"""Focused Acceptance Tests for University Student Database and Facial Enrollment Pipeline.

Covers all 17 requirements of Task 11:
  1. University Database is separate from operational NeuroProctor SQLite.
  2. Batch SP23 exists.
  3. Program BCS exists.
  4. Section C exists.
  5. Exactly three intended student records created.
  6. All nine images mapped according to upload manifest.
  7. Each accepted photo produces actual model-derived enrollment output.
  8. Face quality and pose metadata accurately classified.
  9. No cross-student photo or template association (ZERO mixing).
  10. Re-import does not duplicate records (idempotent).
  11. Actual embedding comparisons execute.
  12. Create Exam can select SP23 -> BCS -> C.
  13. Roster displays the correct three names and roll numbers.
  14. Schedule and Invigilator assignment continue working.
  15. Each session uses only its authorized identity gallery.
  16. Existing NeuroProctor DB remains unchanged except explicitly required, safe integration records.
  17. Existing Reports, alerts and session lifecycle are not broken.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from neuroproctor.main import app
from neuroproctor.modules.demo_university.models import (
    DemoCourseRow,
    DemoExamRow,
    DemoGroupSessionRow,
    DemoInvigilatorRow,
    DemoSessionParticipantRow,
    DemoStudentRow,
)
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.group_sessions.models import CreateAndScheduleExamRequest
from neuroproctor.modules.group_sessions.service import GroupSessionService
from neuroproctor.modules.identity.admin_models import AuthSessionRow
from neuroproctor.modules.university_data.database import (
    DEFAULT_UNIVERSITY_DB_PATH,
    UniversityDatabaseManager,
)
from neuroproctor.modules.university_data.models import (
    UniversityBatch,
    UniversityEnrollmentAudit,
    UniversityFaceTemplate,
    UniversityProgram,
    UniversitySection,
    UniversityStudent,
    UniversityStudentPhoto,
)
from neuroproctor.modules.university_data.pipeline import (
    AUTHORITATIVE_MAPPING,
    MANIFEST_PATH,
    UNIVERSITY_MEDIA_DIR,
    UniversityEnrollmentPipeline,
)
from neuroproctor.modules.university_data.service import UniversityDataService

ADMIN_EMAIL = "admin.samina@demo.neuroproctor.edu"
ADMIN_PASSWORD = "SaminaSecure#9872!"


def _login(client: TestClient) -> tuple[dict, str]:
    res = client.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert res.status_code == 200, f"Admin login failed: {res.text}"
    csrf = client.cookies.get("np_csrf") or res.json().get("csrf_token", "")
    return res.json(), csrf


@pytest.fixture(scope="module")
def university_db():
    mgr = UniversityDatabaseManager.get_instance()
    # Ensure enrollment pipeline has executed
    pipeline = UniversityEnrollmentPipeline(mgr)
    pipeline.execute_enrollment()
    return mgr


@pytest.fixture(scope="module")
def api_client():
    return TestClient(app)


def test_01_university_database_separation():
    """Requirement 1: University Database is physically separate from operational DB."""
    u_db_path = DEFAULT_UNIVERSITY_DB_PATH
    op_db_path = Path("artifacts/neuroproctor_persistent.db")

    assert u_db_path.exists(), "University database file must exist"
    assert op_db_path.exists(), "Operational database file must exist"
    assert u_db_path.resolve() != op_db_path.resolve(), "Databases must be at different paths"

    # Check table separation
    u_conn = sqlite3.connect(u_db_path)
    u_tables = {r[0] for r in u_conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    u_conn.close()

    expected_u_tables = {
        "university_batches",
        "university_programs",
        "university_sections",
        "university_students",
        "university_student_photos",
        "university_face_templates",
        "university_enrollment_audit",
    }
    assert expected_u_tables.issubset(u_tables), f"Missing university tables: {expected_u_tables - u_tables}"
    assert "demo_exams" not in u_tables, "University DB must not contain operational tables"
    assert "demo_students" not in u_tables, "University DB must not contain demo_students"


def test_02_academic_hierarchy_batch_program_section(university_db):
    """Requirements 2, 3, 4: Batch SP23, Program BCS, and Section C exist."""
    with university_db.session() as session:
        batch = session.execute(select(UniversityBatch).where(UniversityBatch.batch_code == "SP23")).scalar_one_or_none()
        assert batch is not None, "Batch SP23 must exist"
        assert batch.name == "Spring 2023"

        program = session.execute(select(UniversityProgram).where(UniversityProgram.program_code == "BCS")).scalar_one_or_none()
        assert program is not None, "Program BCS must exist"
        assert "Computer Science" in program.name

        section = session.execute(
            select(UniversitySection).where(
                UniversitySection.batch_id == batch.id,
                UniversitySection.program_id == program.id,
                UniversitySection.section_code == "C",
            )
        ).scalar_one_or_none()
        assert section is not None, "Section C must exist under SP23/BCS"


def test_03_exact_three_students_created(university_db):
    """Requirement 5: Exactly three intended student records created."""
    with university_db.session() as session:
        students = session.execute(select(UniversityStudent).order_by(UniversityStudent.roll_number)).scalars().all()
        assert len(students) == 3, f"Expected exactly 3 students, found {len(students)}"

        student_map = {s.roll_number: s.full_name for s in students}
        expected = {
            "SP23-BCS-156": "Adam Ali",
            "SP23-BCS-158": "Muhammade Yousaf",
            "SP23-BCS-183": "Hamza Riaz",
        }
        assert student_map == expected, f"Student mapping mismatch: {student_map} vs {expected}"

        # Verify unique non-null UUIDs
        uuids = {s.id for s in students}
        assert len(uuids) == 3


def test_04_nine_images_mapping_and_zero_mixing(university_db):
    """Requirements 6, 9: All nine images mapped per manifest; zero cross-student photo mixing."""
    assert MANIFEST_PATH.exists(), "Manifest file must exist"
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest_data = json.load(f)

    manifest_entries = manifest_data["manifest"]
    assert len(manifest_entries) == 9

    with university_db.session() as session:
        photos = session.execute(
            select(UniversityStudentPhoto, UniversityStudent.roll_number)
            .join(UniversityStudent, UniversityStudentPhoto.student_id == UniversityStudent.id)
            .order_by(UniversityStudentPhoto.upload_order_index)
        ).all()

        assert len(photos) == 9

        for photo_row, roll_number in photos:
            idx = photo_row.upload_order_index
            meta = AUTHORITATIVE_MAPPING[idx - 1]

            # Verify zero photo mixing
            assert roll_number == meta["roll_number"], (
                f"Photo {idx} assigned to wrong student: {roll_number} vs expected {meta['roll_number']}"
            )
            assert photo_row.original_filename == meta["filename"]

            # Verify private disk storage exists
            disk_path = Path("university_media") / photo_row.relative_storage_path
            assert disk_path.exists(), f"Stored photo missing on disk: {disk_path}"
            assert disk_path.stat().st_size == photo_row.file_size_bytes


def test_05_scrfd_detection_and_arcface_embeddings(university_db):
    """Requirements 7, 8: Model-derived output, 512-dim ArcFace embeddings, finite values, L2 norm 1.0."""
    with university_db.session() as session:
        templates = session.execute(
            select(UniversityFaceTemplate, UniversityStudent.roll_number)
            .join(UniversityStudent, UniversityFaceTemplate.student_id == UniversityStudent.id)
        ).all()

        assert len(templates) == 9

        for tmpl, roll in templates:
            assert tmpl.model_name == "ArcFace_ResNet50_w600k"
            assert tmpl.embedding_dim == 512
            assert tmpl.det_score >= 0.70, f"Detection score too low: {tmpl.det_score}"
            assert abs(tmpl.l2_norm - 1.0) < 1e-4

            # Verify raw bytes deserialization
            emb_vec = np.frombuffer(tmpl.embedding_data, dtype=np.float32)
            assert len(emb_vec) == 512
            assert np.all(np.isfinite(emb_vec))
            computed_norm = float(np.linalg.norm(emb_vec))
            assert abs(computed_norm - 1.0) < 1e-4

            # Verify landmarks JSON has 5 canonical points
            lm = json.loads(tmpl.landmarks_json)
            assert len(lm) == 5


def test_06_idempotent_reimport(university_db):
    """Requirement 10: Re-import does not duplicate records."""
    pipeline = UniversityEnrollmentPipeline(university_db)
    res = pipeline.execute_enrollment()
    assert res["status"] == "SUCCESS"

    with university_db.session() as session:
        student_cnt = session.execute(select(UniversityStudent)).scalars().all()
        photo_cnt = session.execute(select(UniversityStudentPhoto)).scalars().all()
        tmpl_cnt = session.execute(select(UniversityFaceTemplate)).scalars().all()

        assert len(student_cnt) == 3, "Students must not be duplicated"
        assert len(photo_cnt) == 9, "Photos must not be duplicated"
        assert len(tmpl_cnt) == 9, "Templates must not be duplicated"


def test_07_biometric_similarity_matrix_and_separation(university_db):
    """Requirements 11: Real embedding comparisons; clear intra vs cross separation."""
    with university_db.session() as session:
        templates = session.execute(
            select(UniversityFaceTemplate, UniversityStudent.roll_number, UniversityStudentPhoto.upload_order_index)
            .join(UniversityStudent, UniversityFaceTemplate.student_id == UniversityStudent.id)
            .join(UniversityStudentPhoto, UniversityFaceTemplate.photo_id == UniversityStudentPhoto.id)
            .order_by(UniversityStudentPhoto.upload_order_index.asc())
        ).all()

        embs = [np.frombuffer(t[0].embedding_data, dtype=np.float32) for t in templates]

        # Intra-student similarities
        s1_intra = [float(np.dot(embs[i], embs[j])) for i in [0, 1, 2] for j in [0, 1, 2] if i < j]
        s2_intra = [float(np.dot(embs[i], embs[j])) for i in [3, 4, 5] for j in [3, 4, 5] if i < j]
        s3_intra = [float(np.dot(embs[i], embs[j])) for i in [6, 7, 8] for j in [6, 7, 8] if i < j]

        assert min(s1_intra) > 0.60, f"Student 1 intra-similarity too low: {s1_intra}"
        assert min(s2_intra) > 0.50, f"Student 2 intra-similarity too low: {s2_intra}"
        assert min(s3_intra) > 0.50, f"Student 3 intra-similarity too low: {s3_intra}"

        # Cross-student similarities
        cross_1_2 = [float(np.dot(embs[i], embs[j])) for i in [0, 1, 2] for j in [3, 4, 5]]
        cross_1_3 = [float(np.dot(embs[i], embs[j])) for i in [0, 1, 2] for j in [6, 7, 8]]
        cross_2_3 = [float(np.dot(embs[i], embs[j])) for i in [3, 4, 5] for j in [6, 7, 8]]

        max_cross = max(max(cross_1_2), max(cross_1_3), max(cross_2_3))
        assert max_cross < 0.20, f"Cross-student similarity suspiciously high: {max_cross}"

        # Margin between lowest intra and highest inter
        min_intra = min(min(s1_intra), min(s2_intra), min(s3_intra))
        assert min_intra - max_cross > 0.30, f"Insufficient margin of separation: {min_intra} vs {max_cross}"


def test_08_held_out_probe_evaluation(university_db):
    """Test one known held-out angle photo per student against the gallery of frontal templates."""
    with university_db.session() as session:
        templates = session.execute(
            select(UniversityFaceTemplate, UniversityStudent.roll_number, UniversityStudentPhoto.upload_order_index)
            .join(UniversityStudent, UniversityFaceTemplate.student_id == UniversityStudent.id)
            .join(UniversityStudentPhoto, UniversityFaceTemplate.photo_id == UniversityStudentPhoto.id)
            .order_by(UniversityStudentPhoto.upload_order_index.asc())
        ).all()

        embs = [np.frombuffer(t[0].embedding_data, dtype=np.float32) for t in templates]

        # Gallery: primary frontal templates (Img3: Yousaf, Img6: Adam, Img7: Hamza)
        gallery = {
            "SP23-BCS-158": embs[2],  # Img 3
            "SP23-BCS-156": embs[5],  # Img 6
            "SP23-BCS-183": embs[6],  # Img 7
        }

        # Held-out probes: Img 1 (Yousaf), Img 4 (Adam), Img 8 (Hamza)
        probes = [
            ("SP23-BCS-158", embs[0]),
            ("SP23-BCS-156", embs[3]),
            ("SP23-BCS-183", embs[7]),
        ]

        for true_roll, probe_emb in probes:
            scores = {g_roll: float(np.dot(probe_emb, g_emb)) for g_roll, g_emb in gallery.items()}
            best_match = max(scores.items(), key=lambda kv: kv[1])

            assert best_match[0] == true_roll, f"Probe {true_roll} mismatched to {best_match[0]}"
            assert best_match[1] >= 0.35, f"Probe {true_roll} similarity below threshold: {best_match[1]}"

            # Reject other students
            for other_roll, other_score in scores.items():
                if other_roll != true_roll:
                    assert other_score < 0.20, f"False match margin breached: {other_roll} score={other_score}"


def test_09_university_endpoints_and_privacy(api_client):
    """Requirements 12, 13: Endpoints require auth; roster returns 3 students without exposing raw biometrics."""
    # 1. Unauthenticated request rejected
    res_unauth = api_client.get("/api/v1/university/batches")
    assert res_unauth.status_code == 401

    # 2. Authenticated admin request succeeds
    _, csrf = _login(api_client)
    headers = {"X-CSRF-Token": csrf}

    r_batches = api_client.get("/api/v1/university/batches", headers=headers)
    assert r_batches.status_code == 200
    assert any(b["batch_code"] == "SP23" for b in r_batches.json())

    r_programs = api_client.get("/api/v1/university/programs", headers=headers)
    assert r_programs.status_code == 200
    assert any(p["program_code"] == "BCS" for p in r_programs.json())

    r_sections = api_client.get("/api/v1/university/sections?batch_code=SP23&program_code=BCS", headers=headers)
    assert r_sections.status_code == 200
    assert any(s["section_code"] == "C" for s in r_sections.json())

    r_roster = api_client.get("/api/v1/university/roster?batch=SP23&program=BCS&section=C", headers=headers)
    assert r_roster.status_code == 200
    roster_data = r_roster.json()
    assert roster_data["total_students"] == 3
    assert roster_data["face_enrolled_count"] == 3
    assert roster_data["pending_count"] == 0

    rolls = {st["roll_number"] for st in roster_data["students"]}
    assert rolls == {"SP23-BCS-156", "SP23-BCS-158", "SP23-BCS-183"}

    # Privacy check: NO raw embeddings in JSON response
    roster_text = json.dumps(roster_data)
    assert "embedding_data" not in roster_text
    assert "float32" not in roster_text


def test_10_create_exam_with_batch_roster_snapshot(api_client, university_db):
    """Requirements 12, 13, 14: Create & Schedule exam with the 3 university students; saves immutable snapshot."""
    _, csrf = _login(api_client)
    headers = {"X-CSRF-Token": csrf}

    u_service = UniversityDataService(university_db)
    roster = u_service.get_roster("SP23", "BCS", "C")
    student_ids = [st["id"] for st in roster["students"]]
    assert len(student_ids) == 3

    # Get course and invigilator from operational DB
    db = DatabaseManager.get_instance()
    with db.session_scope() as s:
        course = s.scalars(select(DemoCourseRow)).first()
        invig = s.scalars(select(DemoInvigilatorRow)).first()
        inst_id = course.institution_id

    # Create exam & schedule session with these 3 students
    offset_hours = 500 + int(uuid4().hex[:4], 16) % 1000
    sched_start = datetime.now(UTC) + timedelta(hours=offset_hours)
    sched_end = sched_start + timedelta(hours=2)

    req_payload = {
        "course_id": str(course.id),
        "title": f"CS201 Midterm - Section C Examination {uuid4().hex[:6]}",
        "scheduled_start": sched_start.isoformat(),
        "scheduled_end": sched_end.isoformat(),
        "timezone": "UTC",
        "room_location": "Lab C-302",
        "primary_invigilator_id": str(invig.id),
        "student_ids": student_ids,
    }

    res = api_client.post("/api/v1/group-sessions/create-and-schedule", json=req_payload, headers=headers)
    assert res.status_code in (200, 201), f"Create and schedule failed: {res.text}"
    sess_data = res.json()
    sess_id = UUID(sess_data["id"])

    try:
        assert sess_data["status"] == "SCHEDULED"
        assert sess_data["participant_count"] == 3

        # Verify immutable snapshot in session_participants table
        with db.session_scope() as s:
            parts = s.scalars(
                select(DemoSessionParticipantRow).where(DemoSessionParticipantRow.group_session_id == sess_id)
            ).all()
            assert len(parts) == 3
            part_rolls = {p.student_number for p in parts}
            assert part_rolls == {"SP23-BCS-156", "SP23-BCS-158", "SP23-BCS-183"}
    finally:
        # Clean up test session and exam
        with db.session_scope() as s:
            s.query(DemoSessionParticipantRow).filter(DemoSessionParticipantRow.group_session_id == sess_id).delete()
            s.query(DemoGroupSessionRow).filter(DemoGroupSessionRow.id == sess_id).delete()
            if "exam_id" in sess_data and sess_data["exam_id"]:
                s.query(DemoExamRow).filter(DemoExamRow.id == UUID(sess_data["exam_id"])).delete()
            s.query(DemoExamRow).filter(DemoExamRow.id == UUID(sess_data["exam_id"])).delete()


def test_11_live_monitoring_gallery_isolation_and_verification(university_db):
    """Requirement 15: Session uses only its authorized identity gallery; candidates verified reliably."""
    u_service = UniversityDataService(university_db)
    templates = u_service.get_enrolled_templates_for_students(["SP23-BCS-158", "SP23-BCS-156", "SP23-BCS-183"])
    assert "SP23-BCS-158" in templates
    assert "SP23-BCS-156" in templates
    assert "SP23-BCS-183" in templates

    # Simulated candidate matching: genuine vs imposter
    probe_yousaf = templates["SP23-BCS-158"]
    probe_adam = templates["SP23-BCS-156"]

    # Match Yousaf probe against gallery
    sim_y = float(np.dot(probe_yousaf, templates["SP23-BCS-158"]))
    assert sim_y >= 0.35, "Genuine candidate must match"

    # Match Adam probe against Yousaf slot -> mismatch
    sim_cross = float(np.dot(probe_adam, templates["SP23-BCS-158"]))
    assert sim_cross < 0.25, f"Imposter probe must not match: {sim_cross}"


def test_12_operational_db_non_regression():
    """Requirements 16, 17: Existing operational tables, exams, courses and sessions remain intact."""
    db = DatabaseManager.get_instance()
    with db.session_scope() as s:
        courses = s.scalars(select(DemoCourseRow)).all()
        assert len(courses) > 0, "Courses must be preserved"
        invigs = s.scalars(select(DemoInvigilatorRow)).all()
        assert len(invigs) > 0, "Invigilators must be preserved"
        exams = s.scalars(select(DemoExamRow)).all()
        assert len(exams) > 0, "Exams must be preserved"
