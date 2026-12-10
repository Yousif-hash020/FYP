"""Deterministic synthetic generator for NeuroProctor Demo University."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from neuroproctor.modules.alerts.contracts import InvigilatorAlert
from neuroproctor.modules.demo_university.models import (
    DemoAdministrator,
    DemoAIEvent,
    DemoCourse,
    DemoExam,
    DemoGroupSession,
    DemoInvigilator,
    DemoKnowledgeDoc,
    DemoReport,
    DemoSession,
    DemoStudent,
)

INSTITUTION_ID = UUID("00000000-0000-0000-0000-000000000001")
INSTITUTION_NAME = "NeuroProctor Demo University"

FIRST_NAMES = [
    "Amina", "Zainab", "Bilal", "Tariq", "Fatima", "Hamza", "Ayesha", "Omar", "Sara", "Ali",
    "Maryam", "Ibrahim", "Hassan", "Hussein", "Khadija", "Mustafa", "Noor", "Saad", "Hiba", "Usman",
    "Layla", "Yusuf", "Zahra", "Farhan", "Mahnoor", "Adnan", "Rabia", "Rehan", "Sana", "Waqas",
    "Samina", "Kamran", "Asma", "Junaid", "Nadia", "Kashif", "Tahira", "Shahid", "Bushra", "Arsalan",
    "Sumera", "Adeel", "Sadia", "Rizwan", "Farah", "Imran", "Mehwish", "Nasir", "Faiza", "Daniyal"
]
LAST_NAMES = [
    "Khan", "Ahmed", "Malik", "Chaudhry", "Qureshi", "Sheikh", "Mirza", "Siddiqui", "Bhatti", "Rehman",
    "Farooq", "Ashraf", "Javed", "Akhtar", "Rasheed", "Iqbal", "Abbasi", "Butt", "Zafar", "Nawaz"
]

COURSES_DATA = [
    ("CS101", "Introduction to Computing", "Computer Science", 3, "Fall 2026"),
    ("CS201", "Data Structures & Algorithms", "Computer Science", 4, "Fall 2026"),
    ("CS301", "Database Systems", "Computer Science", 3, "Fall 2026"),
    ("CS401", "Operating Systems", "Computer Science", 4, "Fall 2026"),
    ("CS402", "Computer Networks", "Computer Science", 3, "Fall 2026"),
    ("EE201", "Digital Logic Design", "Electrical Engineering", 4, "Fall 2026"),
    ("MATH101", "Calculus I", "Mathematics", 3, "Fall 2026"),
    ("MATH201", "Linear Algebra", "Mathematics", 3, "Fall 2026"),
    ("PHYS101", "Physics for Engineers", "Physics", 4, "Fall 2026"),
    ("AI301", "Machine Learning Fundamentals", "Artificial Intelligence", 3, "Fall 2026"),
    ("AI401", "Deep Neural Networks", "Artificial Intelligence", 4, "Fall 2026"),
    ("SE301", "Software Engineering", "Software Engineering", 3, "Fall 2026"),
    ("CYBER301", "Information Security", "Cybersecurity", 3, "Fall 2026"),
    ("STAT201", "Probability & Statistics", "Mathematics", 3, "Fall 2026"),
    ("ENG101", "Professional Communication", "Humanities", 2, "Fall 2026"),
]

SCENARIOS = [
    "Normal examination",
    "Face temporarily absent",
    "Multiple people detected",
    "Unknown identity",
    "Identity mismatch",
    "Phone detection",
    "Repeated gaze deviation",
    "Excessive head movement",
    "Suspected spoofing",
    "Uncertain liveness",
    "Camera disconnection",
    "AI model failure",
    "Multiple simultaneous events",
    "Interrupted examination",
    "Incomplete examination",
    "Examination completed successfully",
    "Session requiring manual review",
    "Session with no suspicious events",
]


class DemoDataGenerator:
    """Generates the full synthetic dataset for Demo University."""

    def __init__(self, seed: int = 42) -> None:
        self.rng = random.Random(seed)
        self.base_time = datetime(2026, 11, 10, 9, 0, 0, tzinfo=UTC)

    def generate_all(self) -> dict[str, list[Any]]:
        students = self.generate_students(50)
        invigilators = self.generate_invigilators(10)
        admins = self.generate_admins(5)
        courses = self.generate_courses()
        exams = self.generate_exams(courses, invigilators)
        sessions, events = self.generate_sessions_and_events(exams, students, invigilators, 60)
        group_sessions = self.generate_group_sessions(exams, invigilators, students)
        alerts = self.generate_alerts(sessions, events)
        reports = self.generate_reports(sessions, events, 35)
        docs = self.generate_knowledge_docs()

        return {
            "students": students,
            "invigilators": invigilators,
            "admins": admins,
            "courses": courses,
            "exams": exams,
            "sessions": sessions,
            "group_sessions": group_sessions,
            "alerts": alerts,
            "events": events,
            "reports": reports,
            "knowledge_docs": docs,
        }

    def generate_group_sessions(
        self,
        exams: list[DemoExam],
        invigilators: list[DemoInvigilator],
        students: list[DemoStudent],
    ) -> list[DemoGroupSession]:
        group_sessions = []
        for i, exam in enumerate(exams):
            inv = invigilators[i % len(invigilators)]
            # Distinct assignment statuses: accepted vs pending vs declined
            if i < 7:
                assign_status = "ACCEPTED"
                responded = exam.scheduled_start - timedelta(days=2)
            elif i < 10:
                assign_status = "PENDING"
                responded = None
            else:
                assign_status = "DECLINED"
                responded = exam.scheduled_start - timedelta(days=1)

            group_sess = DemoGroupSession(
                institution_id=INSTITUTION_ID,
                session_code=f"GRP-2026-{i+1:03d}",
                title=f"{exam.title} - Group Proctoring Session",
                exam_id=exam.id,
                exam_title=exam.title,
                course_id=exam.course_id,
                course_code=exam.course_code,
                primary_invigilator_id=inv.id,
                primary_invigilator_name=inv.full_name,
                scheduled_start=exam.scheduled_start,
                scheduled_end=exam.scheduled_end,
                duration_minutes=exam.duration_minutes,
                status=exam.status,
                assignment_status=assign_status,
                decline_reason="Schedule conflict with department meeting" if assign_status == "DECLINED" else None,
                assigned_at=exam.scheduled_start - timedelta(days=5),
                responded_at=responded,
                room_location=f"Examination Hall {chr(65 + (i % 4))}",
                is_demo=True,
            )
            group_sessions.append(group_sess)
        return group_sessions

    def generate_alerts(
        self,
        sessions: list[DemoSession],
        events: list[DemoAIEvent],
    ) -> list[InvigilatorAlert]:
        alerts: list[InvigilatorAlert] = []
        # Map session_id to session
        sess_map = {s.id: s for s in sessions}

        for ev in events:
            if ev.severity in ("MEDIUM", "HIGH", "CRITICAL"):
                sess = sess_map.get(ev.session_id)
                if not sess:
                    continue

                # Varied alert statuses: unacknowledged (unresolved), acknowledged, dismissed
                hash_val = hash(ev.event_code) % 100
                if hash_val < 55:
                    status = "UNACKNOWLEDGED"
                    ack_time = None
                    ack_by = None
                elif hash_val < 85:
                    status = "ACKNOWLEDGED"
                    ack_time = ev.wall_clock_time + timedelta(minutes=3)
                    ack_by = sess.invigilator_id
                else:
                    status = "DISMISSED"
                    ack_time = ev.wall_clock_time + timedelta(minutes=5)
                    ack_by = sess.invigilator_id

                alert_type = (
                    "INCIDENT_FLAG"
                    if ev.category in ("multiple_persons", "phone_detected", "presentation_attack")
                    else "TEMPORAL_SIGNAL"
                )

                mins = int(ev.timestamp_offset_seconds // 60)
                secs = int(ev.timestamp_offset_seconds % 60)
                timecode = f"{mins:02d}:{secs:02d}"

                alerts.append(
                    InvigilatorAlert(
                        institution_id=sess.institution_id,
                        exam_id=sess.exam_id,
                        attempt_id=sess.id,
                        student_id=sess.student_id,
                        severity=ev.severity,
                        alert_type=alert_type,
                        title=f"{ev.category.replace('_', ' ').title()} Flagged ({ev.event_code})",
                        message=f"{ev.description} Observed at timecode {timecode} (confidence: {ev.confidence:.2f}).",
                        source_id=sess.id,
                        payload={
                            "event_code": ev.event_code,
                            "category": ev.category,
                            "confidence": ev.confidence,
                            "timecode": timecode,
                            "session_code": sess.session_code,
                            "student_name": sess.student_name,
                            "student_number": sess.student_number,
                            "evidence_frame_url": ev.evidence_frame_url,
                        },
                        status=status,
                        requires_action=(status == "UNACKNOWLEDGED"),
                        created_at=ev.wall_clock_time,
                        acknowledged_at=ack_time,
                        acknowledged_by=ack_by,
                    )
                )
        return alerts

    def generate_students(self, count: int = 50) -> list[DemoStudent]:
        students = []
        for i in range(count):
            first = FIRST_NAMES[i % len(FIRST_NAMES)]
            last = LAST_NAMES[(i * 3 + 7) % len(LAST_NAMES)]
            num = f"STU-2026-{i+1:03d}"
            email = f"{first.lower()}.{last.lower()}@demo.neuroproctor.edu"
            dept = COURSES_DATA[i % len(COURSES_DATA)][2]
            year = (i % 4) + 1
            students.append(
                DemoStudent(
                    student_number=num,
                    full_name=f"{first} {last}",
                    email=email,
                    department=dept,
                    program=f"Bachelor of Science in {dept}",
                    year_of_study=year,
                    is_demo=True,
                    enrolled_at=self.base_time - timedelta(days=90 - i),
                    biometric_enrolled=True,
                    compliance_rating=round(0.92 + (self.rng.random() * 0.08), 3),
                )
            )
        return students

    def generate_invigilators(self, count: int = 10) -> list[DemoInvigilator]:
        invigilators = []
        for i in range(count):
            first = FIRST_NAMES[(i + 15) % len(FIRST_NAMES)]
            last = LAST_NAMES[(i * 2 + 1) % len(LAST_NAMES)]
            num = f"INV-2026-{i+1:03d}"
            email = f"prof.{first.lower()}@demo.neuroproctor.edu"
            dept = COURSES_DATA[i % len(COURSES_DATA)][2]
            invigilators.append(
                DemoInvigilator(
                    staff_number=num,
                    full_name=f"Dr. {first} {last}",
                    email=email,
                    department=dept,
                    assigned_exams_count=2,
                    is_demo=True,
                )
            )
        return invigilators

    def generate_admins(self, count: int = 5) -> list[DemoAdministrator]:
        roles = ["university_admin", "exam_admin", "exam_admin", "university_admin", "exam_admin"]
        admins = []
        for i in range(count):
            first = FIRST_NAMES[(i + 30) % len(FIRST_NAMES)]
            last = LAST_NAMES[(i + 5) % len(LAST_NAMES)]
            num = f"ADM-2026-{i+1:03d}"
            email = f"admin.{first.lower()}@demo.neuroproctor.edu"
            admins.append(
                DemoAdministrator(
                    staff_number=num,
                    full_name=f"{first} {last}",
                    email=email,
                    role=roles[i],
                    is_demo=True,
                )
            )
        return admins

    def generate_courses(self) -> list[DemoCourse]:
        return [
            DemoCourse(
                code=code,
                name=name,
                department=dept,
                credits=cred,
                term=term,
                is_demo=True,
            )
            for code, name, dept, cred, term in COURSES_DATA
        ]

    def generate_exams(self, courses: list[DemoCourse], invigilators: list[DemoInvigilator]) -> list[DemoExam]:
        exams = []
        for i, course in enumerate(courses[:12]):
            inv = invigilators[i % len(invigilators)]
            start = self.base_time + timedelta(days=i, hours=10)
            exams.append(
                DemoExam(
                    course_id=course.id,
                    course_code=course.code,
                    title=f"{course.name} - Midterm Examination",
                    duration_minutes=60,
                    scheduled_start=start,
                    scheduled_end=start + timedelta(minutes=60),
                    invigilator_id=inv.id,
                    invigilator_name=inv.full_name,
                    ruleset={
                        "allow_second_monitor": False,
                        "allow_calculator": True if "MATH" in course.code or "PHYS" in course.code else False,
                        "max_gaze_divergence_seconds": 5.0,
                        "face_absent_tolerance_seconds": 10.0,
                        "phone_detection_strictness": "HIGH",
                        "anti_spoofing_threshold": 0.85,
                    },
                    status="COMPLETED" if i < 9 else ("IN_PROGRESS" if i == 9 else "SCHEDULED"),
                    is_demo=True,
                )
            )
        return exams

    def generate_sessions_and_events(
        self,
        exams: list[DemoExam],
        students: list[DemoStudent],
        invigilators: list[DemoInvigilator],
        count: int = 60,
    ) -> tuple[list[DemoSession], list[DemoAIEvent]]:
        sessions: list[DemoSession] = []
        all_events: list[DemoAIEvent] = []

        for i in range(count):
            exam = exams[i % len(exams)]
            student = students[i % len(students)]
            inv = invigilators[i % len(invigilators)]
            scenario = SCENARIOS[i % len(SCENARIOS)]
            sess_code = f"SESS-2026-{i+1:03d}"

            start_t = exam.scheduled_start + timedelta(minutes=self.rng.randint(0, 5))
            duration = 3600.0  # 60 mins

            session_events = self._generate_scenario_events(
                sess_code=sess_code,
                scenario=scenario,
                start_time=start_t,
                duration=duration,
            )
            all_events.extend(session_events)

            crit_count = sum(1 for e in session_events if e.severity in ("HIGH", "CRITICAL"))
            tot_count = len(session_events)

            # Determine compliance score and review status
            if crit_count > 2 or scenario in ("Multiple people detected", "Suspected spoofing", "Phone detection"):
                compliance = round(max(0.40, 0.95 - (crit_count * 0.15)), 2)
                status = "FLAGGED_FOR_REVIEW"
                review_status = "PENDING"
            elif crit_count > 0:
                compliance = round(max(0.70, 0.95 - (crit_count * 0.08)), 2)
                status = "FLAGGED_FOR_REVIEW"
                review_status = "PENDING"
            else:
                compliance = round(0.96 + (self.rng.random() * 0.04), 2)
                status = "COMPLETED"
                review_status = "APPROVED"

            session = DemoSession(
                session_code=sess_code,
                exam_id=exam.id,
                exam_title=exam.title,
                course_code=exam.course_code,
                student_id=student.id,
                student_name=student.full_name,
                student_number=student.student_number,
                invigilator_id=inv.id,
                invigilator_name=inv.full_name,
                scenario_type=scenario,
                status=status,
                start_time=start_t,
                end_time=start_t + timedelta(seconds=duration),
                duration_seconds=duration,
                total_events=tot_count,
                critical_events=crit_count,
                compliance_score=compliance,
                video_url=f"/api/v1/evidence/recordings/{sess_code}/stream.mp4",
                video_duration_seconds=duration,
                human_review_status=review_status,
                human_decision_notes=None if review_status == "PENDING" else "Reviewed by invigilator: telemetry consistent.",
                is_demo=True,
            )
            # Link events to session id
            for ev in session_events:
                ev.session_id = session.id

            sessions.append(session)

        return sessions, all_events

    def _generate_scenario_events(
        self,
        sess_code: str,
        scenario: str,
        start_time: datetime,
        duration: float,
    ) -> list[DemoAIEvent]:
        events: list[DemoAIEvent] = []
        ev_id = 1

        def add_event(
            offset: float,
            cat: str,
            sev: str,
            conf: float,
            desc: str,
            bbox: list[float] | None = None,
        ) -> None:
            nonlocal ev_id
            events.append(
                DemoAIEvent(
                    event_code=f"EV-{sess_code}-{ev_id:03d}",
                    session_id=uuid4(),  # updated in caller
                    timestamp_offset_seconds=round(offset, 1),
                    wall_clock_time=start_time + timedelta(seconds=offset),
                    category=cat,
                    severity=sev,
                    confidence=conf,
                    bounding_box=bbox,
                    description=desc,
                    evidence_frame_url=f"/api/v1/evidence/frames/{sess_code}_t{int(offset)}.jpg",
                    is_demo=True,
                )
            )
            ev_id += 1

        # Baseline verification at start of all sessions
        add_event(2.5, "face_verification", "INFO", 0.985, "Initial biometric identity match confirmed (ArcFace 512-d).")
        add_event(15.0, "presentation_attack", "INFO", 0.97, "Anti-spoofing check passed: genuine physical texture.")
        add_event(30.0, "face_presence", "INFO", 0.99, "Face presence tracking active: high confidence SCRFD-10G bounding box.")

        # Scenario-specific injected events
        if scenario == "Normal examination" or scenario == "Session with no suspicious events":
            add_event(720.0, "face_verification", "INFO", 0.978, "Periodic biometric verification: consistent match.")
            add_event(1800.0, "face_verification", "INFO", 0.982, "Midterm identity checkpoint confirmed.")
            add_event(2800.0, "gaze_deviation", "LOW", 0.72, "Brief off-screen look (2.1s), returned to workspace.")

        elif scenario == "Face temporarily absent":
            add_event(650.0, "face_presence", "MEDIUM", 0.99, "Face missing from camera frame for 42 seconds (candidate stood up).")
            add_event(692.0, "face_presence", "INFO", 0.98, "Face reappeared in camera frame.")
            add_event(695.0, "face_verification", "INFO", 0.981, "Re-identity verified upon return.")

        elif scenario == "Multiple people detected":
            add_event(810.0, "multiple_persons", "CRITICAL", 0.94, "Multiple persons detected in webcam frame (2 candidate faces detected).", [0.15, 0.65, 0.55, 0.95])
            add_event(818.0, "multiple_persons", "HIGH", 0.91, "Secondary individual visible in background upper right quadrant.")
            add_event(835.0, "multiple_persons", "INFO", 0.88, "Secondary person exited camera field of view.")

        elif scenario == "Phone detection":
            add_event(1110.0, "phone_detected", "CRITICAL", 0.92, "Cell phone detected in bottom center desk area.", [0.70, 0.40, 0.92, 0.60])
            add_event(1115.0, "phone_detected", "HIGH", 0.89, "Phone interaction continuous for 5.2 seconds.")
            add_event(1125.0, "gaze_deviation", "MEDIUM", 0.88, "Gaze fixed downwards towards concealed phone.")

        elif scenario == "Repeated gaze deviation":
            for offset in (400.0, 950.0, 1500.0, 2100.0, 2700.0):
                add_event(offset, "gaze_deviation", "MEDIUM", 0.86, "Gaze sustained off-screen towards left lateral field (>4.5s).")

        elif scenario == "Excessive head movement":
            for offset in (500.0, 520.0, 540.0, 1200.0, 1220.0):
                add_event(offset, "head_pose_deviation", "MEDIUM", 0.91, "Rapid Euler yaw rotation (>48 degrees) exceeding focal angle.")

        elif scenario == "Suspected spoofing":
            add_event(700.0, "presentation_attack", "CRITICAL", 0.93, "Presentation attack detected by Dual-Branch PAD: high screen replay reflection.")
            add_event(710.0, "presentation_attack", "HIGH", 0.89, "Secondary MiniFASNet probe confirms abnormal 2D specular patterns.")

        elif scenario == "Camera disconnection":
            add_event(1500.0, "camera_dropout", "HIGH", 1.0, "Webcam video track dropped; WebRTC media heartbeat lost.")
            add_event(1620.0, "camera_dropout", "INFO", 1.0, "Webcam media connection restored after 120 seconds.")
            add_event(1625.0, "face_verification", "INFO", 0.975, "Biometric identity verified upon camera reconnection.")

        elif scenario == "Multiple simultaneous events":
            add_event(900.0, "phone_detected", "CRITICAL", 0.93, "Cell phone detected in student hand.", [0.65, 0.35, 0.88, 0.55])
            add_event(903.0, "multiple_persons", "CRITICAL", 0.91, "Second individual visible assisting candidate.")
            add_event(905.0, "gaze_deviation", "HIGH", 0.95, "Candidate looking away and talking.")

        else:
            # Standard realistic baseline with 4-8 events
            for t in range(300, int(duration) - 300, 450):
                add_event(float(t), "face_verification", "INFO", 0.97 + (self.rng.random() * 0.02), "Periodic identity verification check.")
                if self.rng.random() > 0.6:
                    add_event(float(t + 25), "gaze_deviation", "LOW", 0.70, "Minor gaze divergence towards keyboard.")

        return events

    def generate_reports(
        self,
        sessions: list[DemoSession],
        events: list[DemoAIEvent],
        count: int = 35,
    ) -> list[DemoReport]:
        reports: list[DemoReport] = []
        events_by_session: dict[UUID, list[DemoAIEvent]] = {}
        for ev in events:
            events_by_session.setdefault(ev.session_id, []).append(ev)

        for i, sess in enumerate(sessions[:count]):
            sess_events = events_by_session.get(sess.id, [])
            rep_code = f"REP-2026-{i+1:03d}"

            # Compute category breakdowns
            cats: dict[str, int] = {}
            for e in sess_events:
                cats[e.category] = cats.get(e.category, 0) + 1

            summary = (
                f"Automated Examination Intelligence Report for {sess.student_name} ({sess.student_number}) "
                f"taking {sess.exam_title}. Session duration was {sess.duration_seconds/60:.0f} minutes with "
                f"{len(sess_events)} total events ({sess.critical_events} critical). "
                f"Compliance Score: {sess.compliance_score*100:.1f}%. "
                f"Scenario Profile: {sess.scenario_type}. Status: {sess.human_review_status}."
            )

            sections = {
                "student_info": {
                    "name": sess.student_name,
                    "number": sess.student_number,
                    "institution": INSTITUTION_NAME,
                },
                "exam_info": {
                    "title": sess.exam_title,
                    "code": sess.course_code,
                    "duration_minutes": 60,
                },
                "identity_verification": {
                    "status": "VERIFIED",
                    "model": "ArcFace ResNet-50 (512-d)",
                    "cosine_similarity": 0.982,
                },
                "face_presence": {
                    "tracking_rate": "99.2%",
                    "absence_events": cats.get("face_presence", 0),
                },
                "multiple_person": {
                    "detected": cats.get("multiple_persons", 0) > 0,
                    "count": cats.get("multiple_persons", 0),
                },
                "phone_detection": {
                    "detected": cats.get("phone_detected", 0) > 0,
                    "count": cats.get("phone_detected", 0),
                },
                "head_pose": {
                    "deviations": cats.get("head_pose_deviation", 0),
                    "mean_yaw": 3.4,
                    "mean_pitch": 4.1,
                },
                "gaze_monitoring": {
                    "diversions": cats.get("gaze_deviation", 0),
                    "model": "L2CS-Net",
                },
                "anti_spoofing": {
                    "passed": cats.get("presentation_attack", 0) == 0,
                    "attacks": cats.get("presentation_attack", 0),
                },
                "timeline_summary": [
                    {
                        "time": f"{int(e.timestamp_offset_seconds//60):02d}:{int(e.timestamp_offset_seconds%60):02d}",
                        "code": e.event_code,
                        "category": e.category,
                        "severity": e.severity,
                        "desc": e.description,
                    }
                    for e in sess_events[:8]
                ],
                "human_review": {
                    "status": sess.human_review_status,
                    "notes": sess.human_decision_notes or "Awaiting final invigilator signoff.",
                },
            }

            reports.append(
                DemoReport(
                    report_code=rep_code,
                    session_id=sess.id,
                    student_id=sess.student_id,
                    student_name=sess.student_name,
                    exam_id=sess.exam_id,
                    exam_title=sess.exam_title,
                    generated_at=sess.end_time + timedelta(minutes=2),
                    sections=sections,
                    ai_summary=summary,
                    compliance_score=sess.compliance_score,
                    human_status=sess.human_review_status,
                    is_demo=True,
                )
            )

        return reports

    def generate_knowledge_docs(self) -> list[DemoKnowledgeDoc]:
        docs = [
            ("DOC-SYS-001", "NeuroProctor Platform Architecture & Core AI Subsystems", "technical_documentation", "admin",
             "NeuroProctor is an enterprise AI-powered examination intelligence platform. The architecture separates real-time computer vision inference (executed locally on client edge GPUs) from high-level reasoning and report synthesis (powered by Google Gemini models). The CV subsystem includes SCRFD-10G for face detection, ArcFace ResNet-50 for 512-d normalized facial embeddings, InsightFace 2D-106 for facial landmarks, 6DRepNet for continuous SO(3) Euler angles, L2CS-Net for 3D gaze yaw/pitch vectors, Dual-Branch MobileNetV3 for presentation attack detection, and fine-tuned YOLO11n models for candidate and cell phone detection."),

            ("DOC-SYS-002", "Unified AI Adapter & Proctoring Telemetry Pipeline", "technical_documentation", "admin",
             "The Unified AI Adapter (FYP/ai/unified_ai_adapter.py) exposes standardized interfaces for multi-model frame analysis. Every analyzed video frame produces a ProctoringUnifiedTelemetry object containing detected faces, 512-d biometric embeddings, 106 2D landmarks, eye aspect ratios (EAR), head yaw/pitch/roll angles, eye gaze yaw/pitch angles, anti-spoofing liveness probability, and cell phone bounding boxes."),

            ("DOC-POL-001", "Demo University Examination Code of Academic Integrity", "examination_policy", "public",
             "All students appearing for proctored examinations at NeuroProctor Demo University must adhere to strict academic honesty standards. Unauthorized reference materials, electronic communication devices, secondary computer monitors, and third-party assistance are strictly prohibited. Violations recorded by AI telemetry are escalated for formal faculty review."),

            ("DOC-POL-002", "Invigilator Response & Incident Review Protocols", "invigilator_protocol", "invigilator",
             "Invigilators must monitor real-time incident feeds during live examinations. Critical alerts (such as Cell Phone Detected or Multiple Persons Detected) require immediate event verification via video playback. Invigilators can pause an active examination attempt, issue a live candidate warning, or flag the session for post-examination disciplinary review. AI models never issue final penalties automatically."),

            ("DOC-GD-001", "Student Pre-Exam Setup & Environmental Checklist", "student_guide", "student",
             "Before commencing an examination, students must: 1. Ensure their webcam is centered at eye level with unobstructed facial lighting. 2. Verify their identity by looking straight into the camera for the 3-second biometric baseline scan. 3. Close all background applications, messaging software, and browser extensions. 4. Ensure no other individuals are present in the room."),

            ("DOC-GD-002", "Troubleshooting Webcam, WebRTC & Network Dropout", "troubleshooting", "student",
             "If the video feed drops during an exam: 1. Do not close the browser window. 2. Check the browser permissions icon in the address bar and verify Camera access is set to 'Allow'. 3. The platform automatically attempts connection recovery for up to 120 seconds. 4. Once reconnected, look into the camera to re-verify identity."),

            ("DOC-MOD-001", "Model Card: ArcFace ResNet-50 Face Verification", "ai_model_card", "admin",
             "The ArcFace ResNet-50 ONNX model extracts 512-dimensional facial embeddings using additive angular margin loss. Embeddings are L2 normalized. Verified baseline accuracy reaches 100% Rank-1 accuracy with 0% False Acceptance Rate at a cosine similarity threshold of 0.35. The model requires an aligned 112x112 face crop generated by SCRFD-10G."),

            ("DOC-MOD-002", "Model Card: L2CS-Net 3D Eye Gaze Estimation", "ai_model_card", "admin",
             "L2CS-Net estimates 3D gaze yaw and pitch directly from face bounding boxes using a ResNet-50 backbone with continuous binned classification and regression. The model achieves a mean angular error under 8.4 degrees. Screen boundary gaze diversion triggers when pitch deviates beyond -18 to +15 degrees or yaw exceeds +/- 25 degrees for longer than 3 seconds."),

            ("DOC-MOD-003", "Model Card: Dual-Branch MobileNetV3 Anti-Spoofing (PAD)", "ai_model_card", "admin",
             "Dual-Branch MobileNetV3 Presentation Attack Detection processes both high-frequency Fourier residual texture and RGB spatial features. It distinguishes live human skin from 2D printed photographs, digital screen replays, and silicone masks. It achieves an Attack Classification Error Rate (ACER) below 2.5%."),

            ("DOC-MOD-004", "Model Card: Qualified YOLO11n Proctoring & Phone Detection", "ai_model_card", "admin",
             "The specialized YOLO11n proctoring model detects candidates and cell phones at 640x640 resolution in sub-20ms on mobile GTX 1650 Ti hardware. The model achieves an F1 score of 86.2% on challenging cell phone geometries, screen glares, and partial occlusions."),

            ("DOC-PRIV-001", "Biometric Data Isolation & Privacy Governance", "governance_privacy", "admin",
             "Under NeuroProctor privacy governance, 512-dimensional facial embedding vectors are stored in isolated encrypted tables and are NEVER transmitted to external LLM providers or indexed into public semantic vector stores. All video segments are retained according to the institution's data retention policy (default 90 days) and purged automatically."),

            ("DOC-LMS-001", "LTI 1.3 Advantage & Universal LMS Synchronization", "technical_documentation", "admin",
             "NeuroProctor supports LTI 1.3 Advantage integration with Canvas, Moodle, Blackboard Learn, and D2L Brightspace. Institutional student IDs remain authoritative. Grade passback, roster synchronization, and deep linking of proctored examinations are handled via asynchronous queuing with exponential backoff."),

            ("DOC-SUP-001", "Frequently Asked Questions for Invigilators", "invigilator_protocol", "invigilator",
             "Q: How do I handle a false-positive gaze flag? A: Review the video segment at the cited timestamp. If the student was reading an exam question or writing on scratch paper permitted by the exam rules, click 'Dismiss Event - False Positive'. Q: Can I export reports to PDF? A: Yes, click 'Export PDF' on any generated report."),

            ("DOC-SUP-002", "Student Appeals Process & Forensic Re-investigation", "examination_policy", "student",
             "If a student's examination is flagged for academic integrity violations, the student has 14 calendar days to file an appeal. An independent committee reviews the full event timeline, video timecodes, biometric verification logs, and invigilator notes. The AI findings serve strictly as supportive evidence."),

            ("DOC-ENG-001", "Hardware Requirements & GTX 1650 Ti GPU Optimization", "technical_documentation", "admin",
             "NeuroProctor is optimized for edge-tier hardware including NVIDIA GTX 1650 Ti Mobile (4GB VRAM) and Intel Core i5-10300H CPUs. Frame scheduling executes heavy models (ArcFace, PAD) on a throttled 2-second cadence while lightweight models (YOLO11n, SCRFD) execute at 5-10 FPS to prevent GPU memory saturation."),

            ("DOC-ENG-002", "Multi-Tenant Architecture & Data Segregation", "technical_documentation", "admin",
             "Every database entity, vector embedding, and session recording is scoped by institution_id using PostgreSQL Row-Level Security (RLS). Cross-institution data retrieval is cryptographically and logically prohibited at both the repository and database layers."),

            ("DOC-ENG-003", "YouTube-Style Video Intelligence & Timecode Indexing", "technical_documentation", "invigilator",
             "The Session Intelligence engine generates temporal video segments mapped to localized detection events. Invigilators can query any event by natural language (e.g., 'show phone detection') and instantly seek to the exact second in the examination recording."),

            ("DOC-ENG-004", "Report Generation Engine & 15-Point Structure", "technical_documentation", "admin",
             "NeuroProctor automatically compiles a comprehensive 15-point invigilator report when a session concludes: Student Info, Exam Info, Identity Verification, Face Presence, Multiple Persons, Phone Detection, Head Pose, Gaze Monitoring, Anti-Spoofing, Chronological Timeline, Evidence References, AI Summary, Invigilator Notes, Human Review Status, and Final Human Decision."),

            ("DOC-POL-003", "Special Accommodation Protocols (Disabilities & Medical Needs)", "examination_policy", "invigilator",
             "Students with approved accommodations (such as frequent breaks, mobility variations, or assistive devices) have custom rulesets configured in the exam settings. Invigilators must cross-reference accommodation flags before confirming AI alerts."),

            ("DOC-MOD-005", "Gemini 3.5 Flash & 3.1 Flash-Lite Model Integration", "ai_model_card", "admin",
             "NeuroProctor utilizes Google Gemini 3.5 Flash for multimodal session comprehension and fast conversational responses, alongside Gemini 3.1 Flash-Lite for low-latency intent routing and metadata extraction. Gemini Embedding 001 produces 3072-dimensional embeddings for hybrid RAG retrieval.")
        ]

        return [
            DemoKnowledgeDoc(
                doc_id=doc_id,
                title=title,
                category=cat,
                scope=scope,
                content=content,
                last_updated=self.base_time - timedelta(days=5),
                version="2.0.0",
                is_demo=True,
            )
            for doc_id, title, cat, scope, content in docs
        ]
