"""Service layer for Group Examination and Session Management."""

from __future__ import annotations

import logging
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import delete, func, or_, select, String

from neuroproctor.common.email_service import EmailService
from neuroproctor.common.errors import ApiError
from neuroproctor.modules.demo_university.models import (
    DemoCourseRow,
    DemoExamRow,
    DemoGroupSessionAssignmentHistoryRow,
    DemoGroupSessionRow,
    DemoInvigilatorRow,
    DemoSessionParticipantRow,
    DemoStudentRow,
    SessionLifecycleEventRow,
    ExamSessionAttendanceRow,
    ExamSessionAttendance,
    _to_utc,
)
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.group_sessions.models import (
    AssignmentHistoryEntry,
    ConflictCheckRequest,
    ConflictCheckResponse,
    CourseSummary,
    CreateAndScheduleExamRequest,
    CreateExamRequest,
    CreateGroupSessionRequest,
    ExamSummary,
    FinishGroupSessionRequest,
    GroupSessionResponse,
    InvigilatorConflictDetail,
    InvigilatorSummary,
    ParticipantDetail,
    SessionAttendanceSummary,
    StartGroupSessionRequest,
    StudentAttendanceItem,
    StudentConflictDetail,
    StudentSummary,
    UpdateGroupSessionRequest,
    UpdateGroupSessionScheduleRequest,
)
from neuroproctor.modules.invigilators.models import InvigilatorCredentialRow

logger = logging.getLogger("neuroproctor.group_sessions")


def _parse_uuid(val: Any) -> UUID | None:
    if val is None:
        return None
    if isinstance(val, UUID):
        return val
    try:
        return UUID(str(val).strip())
    except Exception:
        return None


def _parse_scheduled_datetime(dt: datetime | str | None, tz_name: str | None = None) -> datetime | None:
    if dt is None:
        return None
    if isinstance(dt, str):
        try:
            dt = datetime.fromisoformat(dt)
        except Exception:
            return None
    if dt.tzinfo is None:
        if tz_name and tz_name.strip() and tz_name.strip().upper() != "UTC":
            try:
                import zoneinfo
                tz = zoneinfo.ZoneInfo(tz_name.strip())
                dt = dt.replace(tzinfo=tz)
            except Exception:
                dt = dt.replace(tzinfo=UTC)
        else:
            dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _record_session_lifecycle_event(
    session: Any,
    institution_id: UUID,
    group_session_id: UUID,
    event_type: str,
    actor_id: UUID | None = None,
    actor_role: str | None = None,
    actor_email: str | None = None,
    previous_values: dict[str, Any] | None = None,
    new_values: dict[str, Any] | None = None,
    reason: str | None = None,
    created_at: datetime | None = None,
) -> SessionLifecycleEventRow:
    row = SessionLifecycleEventRow(
        id=uuid4(),
        institution_id=institution_id,
        group_session_id=group_session_id,
        event_type=event_type,
        actor_id=actor_id,
        actor_role=actor_role,
        actor_email=actor_email,
        previous_values=previous_values,
        new_values=new_values,
        reason=reason,
        created_at=created_at or datetime.now(UTC),
    )
    session.add(row)
    return row


class GroupSessionService:
    """Manages group examinations, participant rosters, scheduling conflict checks,

    and the complete invigilator assignment lifecycle.
    """

    _instance: "GroupSessionService | None" = None

    @classmethod
    def get_instance(cls) -> "GroupSessionService":
        """Return the singleton group session service instance."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, db_manager: DatabaseManager | None = None) -> None:
        self.db_manager = db_manager or DatabaseManager.get_instance()
        self.email_service = EmailService.get_instance()
        self.early_start_window_seconds = 900  # 15 minutes grace period

    def reconcile_expired_assignments(self, session: Any, institution_id: UUID | None = None) -> int:
        """Check all pending scheduled assignments and automatically expire those past the 24h/start deadline."""
        now_utc = datetime.now(UTC)
        conds = [
            DemoGroupSessionRow.status == "SCHEDULED",
            DemoGroupSessionRow.assignment_status == "PENDING",
        ]
        if institution_id:
            conds.append(DemoGroupSessionRow.institution_id == institution_id)
        pending_sessions = session.scalars(select(DemoGroupSessionRow).where(*conds)).all()
        expired_count = 0
        for gs in pending_sessions:
            assigned = _to_utc(gs.assigned_at) or _to_utc(gs.created_at)
            sched_start = _to_utc(gs.scheduled_start)
            deadline = _to_utc(gs.acceptance_deadline) if getattr(gs, "acceptance_deadline", None) else None
            if not deadline and assigned:
                raw_dl = assigned + timedelta(hours=24)
                deadline = min(raw_dl, sched_start) if sched_start else raw_dl
            if deadline and now_utc >= deadline:
                gs.assignment_status = "EXPIRED"
                gs.responded_at = now_utc
                expired_count += 1
                hist = DemoGroupSessionAssignmentHistoryRow(
                    id=uuid4(),
                    institution_id=gs.institution_id,
                    group_session_id=gs.id,
                    invigilator_id=gs.primary_invigilator_id,
                    invigilator_name=gs.primary_invigilator_name,
                    assigned_by=None,
                    assigned_at=gs.assigned_at or now_utc,
                    status="EXPIRED",
                    responded_at=now_utc,
                    decline_reason="Automatic 24-hour acceptance window expired without invigilator response.",
                    created_at=now_utc,
                )
                session.add(hist)
                _record_session_lifecycle_event(
                    session=session,
                    institution_id=gs.institution_id,
                    group_session_id=gs.id,
                    event_type="DUTY_EXPIRED",
                    actor_id=None,
                    actor_role="system",
                    actor_email="system@neuroproctor.internal",
                    new_values={"assignment_status": "EXPIRED", "expired_at": now_utc.isoformat()},
                    reason="24-hour invigilator assignment acceptance deadline passed without response.",
                    created_at=now_utc,
                )
                logger.warning(
                    "AUDIT EXPIRED [DUTY_EXPIRED]: Group session %s duty assignment expired at %s",
                    gs.session_code,
                    deadline.isoformat(),
                )
        if expired_count > 0:
            session.flush()
        return expired_count

    def list_courses(self, institution_id: UUID) -> list[CourseSummary]:
        with self.db_manager.session_scope() as session:
            rows = session.scalars(
                select(DemoCourseRow)
                .where(DemoCourseRow.institution_id == institution_id)
                .order_by(DemoCourseRow.code)
            ).all()
            return [
                CourseSummary(
                    id=r.id,
                    code=r.code,
                    name=r.name,
                    department=r.department,
                    credits=r.credits,
                    term=r.term,
                )
                for r in rows
            ]

    def list_exams(
        self,
        institution_id: UUID,
        role: str = "university_admin",
        user_id: UUID | str | None = None,
        user_email: str | None = None,
    ) -> list[ExamSummary]:
        role_lower = role.lower()
        if role_lower not in {"university_admin", "exam_admin", "admin", "superadmin", "invigilator"}:
            raise ApiError(
                "ACCESS_DENIED",
                "Students and unauthorized identities cannot access protected examination information.",
                403,
            )

        with self.db_manager.session_scope() as session:
            if role_lower == "invigilator":
                # Resolve invigilator IDs
                target_ids: list[UUID] = []
                invig_cred = session.scalar(
                    select(InvigilatorCredentialRow).where(
                        InvigilatorCredentialRow.institution_id == institution_id,
                        or_(
                            func.lower(InvigilatorCredentialRow.email) == (user_email or "").lower().strip(),
                            func.cast(InvigilatorCredentialRow.id, String) == str(user_id),
                        ),
                    )
                )
                if invig_cred:
                    target_ids.append(invig_cred.id)
                    if invig_cred.invigilator_id:
                        target_ids.append(invig_cred.invigilator_id)
                elif user_id:
                    parsed = _parse_uuid(user_id)
                    if parsed:
                        target_ids.append(parsed)

                if not target_ids:
                    return []

                # Find exam IDs from group sessions assigned to this invigilator with active assignment
                assigned_exam_ids = session.scalars(
                    select(DemoGroupSessionRow.exam_id).where(
                        DemoGroupSessionRow.institution_id == institution_id,
                        DemoGroupSessionRow.primary_invigilator_id.in_(target_ids),
                        DemoGroupSessionRow.assignment_status.in_(["PENDING", "ACCEPTED"]),
                        DemoGroupSessionRow.status != "CANCELLED",
                    )
                ).all()

                if not assigned_exam_ids:
                    return []

                rows = session.scalars(
                    select(DemoExamRow)
                    .where(
                        DemoExamRow.institution_id == institution_id,
                        DemoExamRow.id.in_(assigned_exam_ids),
                    )
                    .order_by(DemoExamRow.title)
                ).all()

                # For invigilators: return only necessary examination metadata, redacting administrative ruleset
                return [
                    ExamSummary(
                        id=r.id,
                        course_id=r.course_id,
                        course_code=r.course_code,
                        title=r.title,
                        duration_minutes=r.duration_minutes,
                        scheduled_start=_to_utc(r.scheduled_start),
                        scheduled_end=_to_utc(r.scheduled_end),
                        status=r.status,
                        ruleset={},  # Redacted: internal administrative ruleset details not exposed to invigilators
                    )
                    for r in rows
                ]

            rows = session.scalars(
                select(DemoExamRow)
                .where(DemoExamRow.institution_id == institution_id)
                .order_by(DemoExamRow.title)
            ).all()
            return [
                ExamSummary(
                    id=r.id,
                    course_id=r.course_id,
                    course_code=r.course_code,
                    title=r.title,
                    duration_minutes=r.duration_minutes,
                    scheduled_start=_to_utc(r.scheduled_start),
                    scheduled_end=_to_utc(r.scheduled_end),
                    status=r.status,
                    ruleset=r.ruleset or {},
                )
                for r in rows
            ]

    def create_exam(self, institution_id: UUID, req: CreateExamRequest) -> ExamSummary:
        with self.db_manager.session_scope() as session:
            course = session.scalar(
                select(DemoCourseRow).where(
                    DemoCourseRow.id == req.course_id,
                    DemoCourseRow.institution_id == institution_id,
                )
            )
            if not course:
                raise ApiError("COURSE_NOT_FOUND", "Specified course does not exist in institution.", 404)

            # Assign first active invigilator as initial course lead or dummy lead
            invig = session.scalar(
                select(DemoInvigilatorRow).where(DemoInvigilatorRow.institution_id == institution_id)
            )
            invig_id = invig.id if invig else uuid4()
            invig_name = invig.full_name if invig else "Staff Office"

            now = datetime.now(UTC)
            start = req.scheduled_start or now
            end = req.scheduled_end or (start + timedelta(minutes=max(15, req.duration_minutes)))

            exam = DemoExamRow(
                id=uuid4(),
                institution_id=institution_id,
                course_id=course.id,
                course_code=course.code,
                title=req.title.strip(),
                duration_minutes=req.duration_minutes,
                scheduled_start=start,
                scheduled_end=end,
                invigilator_id=invig_id,
                invigilator_name=invig_name,
                ruleset=req.ruleset or {"camera_required": True, "screen_required": True},
                status="SCHEDULED",
                is_demo=True,
            )
            session.add(exam)
            session.flush()

            logger.info(
                "AUDIT SUCCESS [EXAM_CREATED]: Exam '%s' created for course %s by institution %s",
                exam.title,
                exam.course_code,
                institution_id,
            )
            return ExamSummary(
                id=exam.id,
                course_id=exam.course_id,
                course_code=exam.course_code,
                title=exam.title,
                duration_minutes=exam.duration_minutes,
                scheduled_start=_to_utc(exam.scheduled_start),
                scheduled_end=_to_utc(exam.scheduled_end),
                status=exam.status,
                ruleset=exam.ruleset or {},
            )

    def list_students(
        self,
        institution_id: UUID,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[StudentSummary]:
        with self.db_manager.session_scope() as session:
            stmt = select(DemoStudentRow).where(DemoStudentRow.institution_id == institution_id)
            if search:
                term = f"%{search.strip().lower()}%"
                stmt = stmt.where(
                    or_(
                        func.lower(DemoStudentRow.full_name).like(term),
                        func.lower(DemoStudentRow.student_number).like(term),
                        func.lower(DemoStudentRow.email).like(term),
                    )
                )
            stmt = stmt.order_by(DemoStudentRow.student_number).offset(offset).limit(limit)
            rows = session.scalars(stmt).all()
            return [
                StudentSummary(
                    id=r.id,
                    student_number=r.student_number,
                    full_name=r.full_name,
                    email=r.email,
                    department=r.department,
                    program=r.program,
                    year_of_study=r.year_of_study,
                    biometric_enrolled=r.biometric_enrolled,
                    face_enrolled=bool(r.face_encoding is not None and len(r.face_encoding) == 512),
                )
                for r in rows
            ]

    def enroll_student_face(
        self,
        institution_id: UUID,
        student_id: UUID | str,
        image_bytes: bytes,
    ) -> dict[str, Any]:
        """Runs SCRFD face detection, validates 1 face, extracts ArcFace 512-d embedding, and persists."""
        import cv2
        import numpy as np
        from neuroproctor.common.errors import ApiError
        from ai.face_recognition import align_face_112
        from neuroproctor.modules.ai_orchestrator.inference_service import CentralFaceAIService

        np_arr = np.frombuffer(image_bytes, np.uint8)
        img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        if img is None or img.size == 0:
            raise ApiError("INVALID_IMAGE", "Could not decode photograph. Accepted formats are JPEG and PNG.", 400)

        # 1. Validate student
        parsed_id = _parse_uuid(student_id)
        with self.db_manager.session_scope() as session:
            conds = [DemoStudentRow.institution_id == institution_id]
            if parsed_id:
                conds.append(or_(DemoStudentRow.id == parsed_id, DemoStudentRow.student_number == str(student_id)))
            else:
                conds.append(DemoStudentRow.student_number == str(student_id))

            student = session.scalar(select(DemoStudentRow).where(*conds))
            if not student:
                raise ApiError("STUDENT_NOT_FOUND", f"Student '{student_id}' does not exist in institution.", 404)

            # 2. Initialize warm AI pipeline
            ai_service = CentralFaceAIService.get_instance()
            if not ai_service._is_initialized or ai_service.adapter is None:
                ai_service.initialize_models()
            adapter = ai_service.adapter
            assert adapter is not None

            # 3. SCRFD Face Detection
            dets = adapter.detector.detect(img)
            if len(dets) == 0:
                raise ApiError(
                    "NO_FACE_DETECTED",
                    "No human face was detected in the uploaded photograph. Please ensure the student is facing the camera directly in clear lighting.",
                    400,
                )
            if len(dets) > 1:
                raise ApiError(
                    "MULTIPLE_FACES_DETECTED",
                    f"Multiple faces ({len(dets)}) detected in the uploaded photograph. Face enrollment requires a reference picture with exactly one individual.",
                    400,
                )

            primary_det = dets[0]
            # 4. Landmark alignment & 512-d ArcFace feature extraction
            aligned = align_face_112(img, primary_det.landmarks)
            emb = adapter.verification.extract_embedding(aligned, input_color_format="BGR")
            emb_norm = float(np.linalg.norm(emb))
            if emb_norm < 0.5:
                raise ApiError("LOW_QUALITY_FACE", "Facial embedding extraction produced a low-confidence feature vector.", 400)

            # Normalize embedding
            emb_normalized = (emb / emb_norm).astype(np.float32)

            # 5. Persist to student record
            student.face_encoding = emb_normalized.tolist()
            student.biometric_enrolled = True
            student.enrolled_at = datetime.now(UTC)
            session.flush()

            # 6. Update AI memory cache immediately
            str_id = str(student.id)
            stu_num = student.student_number
            adapter.enrolled_templates[str_id] = emb_normalized
            adapter.enrolled_templates[stu_num] = emb_normalized
            adapter.verification.enrolled_templates[str_id] = emb_normalized
            adapter.verification.enrolled_templates[stu_num] = emb_normalized

            return {
                "status": "ENROLLED",
                "student_id": student.id,
                "student_number": stu_num,
                "student_name": student.full_name,
                "face_quality": round(float(primary_det.score), 3),
                "embedding_dimensions": 512,
                "message": f"Biometric face profile successfully enrolled for {student.full_name} ({stu_num}).",
            }

    def get_student_face_status(
        self,
        institution_id: UUID,
        student_id: UUID | str,
    ) -> dict[str, Any]:
        parsed_id = _parse_uuid(student_id)
        with self.db_manager.session_scope() as session:
            conds = [DemoStudentRow.institution_id == institution_id]
            if parsed_id:
                conds.append(or_(DemoStudentRow.id == parsed_id, DemoStudentRow.student_number == str(student_id)))
            else:
                conds.append(DemoStudentRow.student_number == str(student_id))

            student = session.scalar(select(DemoStudentRow).where(*conds))
            if not student:
                raise ApiError("STUDENT_NOT_FOUND", f"Student '{student_id}' does not exist in institution.", 404)

            enrolled = bool(student.face_encoding is not None and len(student.face_encoding) == 512)
            return {
                "enrolled": enrolled,
                "student_id": student.id,
                "student_number": student.student_number,
                "student_name": student.full_name,
                "enrolled_at": student.enrolled_at.isoformat() if student.enrolled_at else None,
            }

    def list_invigilators(self, institution_id: UUID, active_only: bool = False) -> list[InvigilatorSummary]:
        with self.db_manager.session_scope() as session:
            invigs = session.scalars(
                select(DemoInvigilatorRow)
                .where(DemoInvigilatorRow.institution_id == institution_id)
                .order_by(DemoInvigilatorRow.full_name)
            ).all()

            # Map credential statuses
            creds = session.scalars(
                select(InvigilatorCredentialRow).where(
                    InvigilatorCredentialRow.institution_id == institution_id
                )
            ).all()
            cred_by_invig_id = {c.invigilator_id: c.status for c in creds if c.invigilator_id}
            cred_by_email = {c.email.lower(): c.status for c in creds}

            results: list[InvigilatorSummary] = []
            for i in invigs:
                status = cred_by_invig_id.get(i.id) or cred_by_email.get(i.email.lower(), "ACTIVE")
                if active_only and status != "ACTIVE":
                    continue
                results.append(
                    InvigilatorSummary(
                        id=i.id,
                        staff_number=i.staff_number,
                        full_name=i.full_name,
                        email=i.email,
                        department=i.department,
                        status=status,
                    )
                )
            return results

    def check_conflicts(self, institution_id: UUID, req: ConflictCheckRequest) -> ConflictCheckResponse:
        start = _parse_scheduled_datetime(req.scheduled_start, getattr(req, "timezone", None))
        end = _parse_scheduled_datetime(req.scheduled_end, getattr(req, "timezone", None))
        if not start or not end or end <= start:
            raise ApiError("INVALID_SCHEDULE", "scheduled_end must be greater than scheduled_start.", 400)

        student_conflicts: list[StudentConflictDetail] = []
        invig_conflict: InvigilatorConflictDetail | None = None

        with self.db_manager.session_scope() as session:
            # 1. Check Student Conflicts
            if req.student_ids:
                stmt = (
                    select(
                        DemoSessionParticipantRow.student_id,
                        DemoSessionParticipantRow.student_name,
                        DemoSessionParticipantRow.student_number,
                        DemoGroupSessionRow.id.label("session_id"),
                        DemoGroupSessionRow.session_code,
                        DemoGroupSessionRow.title,
                        DemoGroupSessionRow.scheduled_start,
                        DemoGroupSessionRow.scheduled_end,
                    )
                    .join(
                        DemoGroupSessionRow,
                        DemoSessionParticipantRow.group_session_id == DemoGroupSessionRow.id,
                    )
                    .where(
                        DemoGroupSessionRow.institution_id == institution_id,
                        DemoGroupSessionRow.status.notin_(["CANCELLED", "COMPLETED"]),
                        DemoSessionParticipantRow.student_id.in_(req.student_ids),
                        # Time overlap condition: (start < existing_end) and (end > existing_start)
                        DemoGroupSessionRow.scheduled_start < end,
                        DemoGroupSessionRow.scheduled_end > start,
                    )
                )
                if req.exclude_session_id:
                    stmt = stmt.where(DemoGroupSessionRow.id != req.exclude_session_id)

                for row in session.execute(stmt):
                    student_conflicts.append(
                        StudentConflictDetail(
                            student_id=row.student_id,
                            student_name=row.student_name,
                            student_number=row.student_number,
                            conflicting_session_id=row.session_id,
                            conflicting_session_code=row.session_code,
                            conflicting_session_title=row.title,
                            conflict_start=_to_utc(row.scheduled_start),
                            conflict_end=_to_utc(row.scheduled_end),
                        )
                    )

            # 2. Check Invigilator Conflicts
            if req.invigilator_id:
                # Also resolve linked credential / invigilator id
                invig_ids = [req.invigilator_id]
                cred = session.scalar(
                    select(InvigilatorCredentialRow).where(
                        InvigilatorCredentialRow.institution_id == institution_id,
                        or_(
                            InvigilatorCredentialRow.id == req.invigilator_id,
                            InvigilatorCredentialRow.invigilator_id == req.invigilator_id,
                        ),
                    )
                )
                if cred:
                    if cred.invigilator_id and cred.invigilator_id not in invig_ids:
                        invig_ids.append(cred.invigilator_id)
                    if cred.id not in invig_ids:
                        invig_ids.append(cred.id)

                inv_stmt = select(DemoGroupSessionRow).where(
                    DemoGroupSessionRow.institution_id == institution_id,
                    DemoGroupSessionRow.status.notin_(["CANCELLED", "COMPLETED"]),
                    DemoGroupSessionRow.assignment_status != "DECLINED",
                    DemoGroupSessionRow.primary_invigilator_id.in_(invig_ids),
                    DemoGroupSessionRow.scheduled_start < end,
                    DemoGroupSessionRow.scheduled_end > start,
                )
                if req.exclude_session_id:
                    inv_stmt = inv_stmt.where(DemoGroupSessionRow.id != req.exclude_session_id)

                conflicting_session = session.scalar(inv_stmt)
                if conflicting_session:
                    invig_conflict = InvigilatorConflictDetail(
                        invigilator_id=conflicting_session.primary_invigilator_id,
                        invigilator_name=conflicting_session.primary_invigilator_name,
                        conflicting_session_id=conflicting_session.id,
                        conflicting_session_code=conflicting_session.session_code,
                        conflicting_session_title=conflicting_session.title,
                        conflict_start=_to_utc(conflicting_session.scheduled_start),
                        conflict_end=_to_utc(conflicting_session.scheduled_end),
                    )

        has_conflicts = bool(student_conflicts or invig_conflict)
        return ConflictCheckResponse(
            has_conflicts=has_conflicts,
            student_conflicts=student_conflicts,
            invigilator_conflict=invig_conflict,
        )

    async def create_group_session(
        self,
        institution_id: UUID,
        admin_id: UUID | None,
        admin_email: str | None,
        req: CreateGroupSessionRequest,
    ) -> GroupSessionResponse:
        start = _parse_scheduled_datetime(req.scheduled_start, getattr(req, "timezone", None))
        end = _parse_scheduled_datetime(req.scheduled_end, getattr(req, "timezone", None))
        if not start or not end or end <= start:
            raise ApiError("INVALID_SCHEDULE", "scheduled_end must be later than scheduled_start.", 400)

        duration = int((end - start).total_seconds() / 60)
        if duration < 5:
            raise ApiError("INVALID_DURATION", "Session duration must be at least 5 minutes.", 400)

        now = datetime.now(UTC)

        with self.db_manager.session_scope() as session:
            # 1. Validate Exam
            exam = session.scalar(
                select(DemoExamRow).where(
                    DemoExamRow.id == req.exam_id,
                    DemoExamRow.institution_id == institution_id,
                )
            )
            if not exam:
                raise ApiError("EXAM_NOT_FOUND", "Specified examination does not exist in institution.", 404)

            # 2. Validate Invigilator
            invig = session.scalar(
                select(DemoInvigilatorRow).where(
                    DemoInvigilatorRow.id == req.primary_invigilator_id,
                    DemoInvigilatorRow.institution_id == institution_id,
                )
            )
            if not invig:
                raise ApiError("INVIGILATOR_NOT_FOUND", "Specified invigilator does not exist in institution.", 404)

            # Check invigilator active credential status
            cred = session.scalar(
                select(InvigilatorCredentialRow).where(
                    InvigilatorCredentialRow.institution_id == institution_id,
                    or_(
                        InvigilatorCredentialRow.invigilator_id == invig.id,
                        InvigilatorCredentialRow.email == invig.email,
                    ),
                )
            )
            if cred and cred.status != "ACTIVE":
                raise ApiError(
                    "INVIGILATOR_NOT_ACTIVE",
                    f"Cannot assign invigilator '{invig.full_name}'. Account status is '{cred.status}'.",
                    400,
                )

            # 3. Check Scheduling Conflicts
            conflicts = self.check_conflicts(
                institution_id,
                ConflictCheckRequest(
                    scheduled_start=start,
                    scheduled_end=end,
                    student_ids=req.student_ids,
                    invigilator_id=invig.id,
                ),
            )
            if conflicts.invigilator_conflict:
                raise ApiError(
                    "INVIGILATOR_SCHEDULE_CONFLICT",
                    f"Invigilator '{invig.full_name}' is already assigned to session '{conflicts.invigilator_conflict.conflicting_session_code}' at overlapping time.",
                    409,
                )
            if conflicts.student_conflicts:
                sc = conflicts.student_conflicts[0]
                raise ApiError(
                    "STUDENT_SCHEDULE_CONFLICT",
                    f"Student '{sc.student_name}' ({sc.student_number}) has an overlapping session '{sc.conflicting_session_code}'.",
                    409,
                )

            # 4. Validate all student IDs
            if req.student_ids:
                from neuroproctor.modules.university_data.router import get_university_service
                get_university_service().sync_students_to_operational(institution_id, req.student_ids, session)

            students = session.scalars(
                select(DemoStudentRow).where(
                    DemoStudentRow.institution_id == institution_id,
                    DemoStudentRow.id.in_(req.student_ids),
                )
            ).all()
            if len(students) != len(req.student_ids):
                raise ApiError(
                    "STUDENT_NOT_FOUND",
                    "One or more selected students do not exist or belong to another institution.",
                    404,
                )

            # 5. Atomic Transaction: Create Group Session, Participants, and Initial Assignment
            session_code = f"GS-{secrets.token_hex(4).upper()}"
            group_session = DemoGroupSessionRow(
                id=uuid4(),
                institution_id=institution_id,
                session_code=session_code,
                title=req.title.strip(),
                exam_id=exam.id,
                exam_title=exam.title,
                course_id=exam.course_id,
                course_code=exam.course_code,
                primary_invigilator_id=invig.id,
                primary_invigilator_name=invig.full_name,
                scheduled_start=start,
                scheduled_end=end,
                duration_minutes=duration,
                actual_start=None,
                actual_end=None,
                status="SCHEDULED",
                assignment_status="PENDING",
                assigned_at=now,
                acceptance_deadline=(
                    min(now + timedelta(hours=24), _utc_start)
                    if (_utc_start := _to_utc(start)) is not None
                    else (now + timedelta(hours=24))
                ),
                room_location=req.room_location.strip() if req.room_location else None,
                is_demo=False,
                created_at=now,
            )
            session.add(group_session)
            session.flush()

            participants: list[ParticipantDetail] = []
            for st in students:
                p = DemoSessionParticipantRow(
                    id=uuid4(),
                    institution_id=institution_id,
                    group_session_id=group_session.id,
                    student_id=st.id,
                    student_name=st.full_name,
                    student_number=st.student_number,
                    attendance_status="SCHEDULED",
                    individual_monitoring_status="ACTIVE",
                    compliance_score=1.0,
                    is_demo=False,
                )
                session.add(p)
                # Session-specific attendance record initialized (NP-FEATURE-21)
                att_row = ExamSessionAttendanceRow(
                    attendance_id=uuid4(),
                    institution_id=institution_id,
                    session_id=group_session.id,
                    student_id=st.id,
                    university_student_uuid=str(st.id),
                    canonical_roll_number=st.student_number,
                    attendance_status="NOT_STARTED",
                    verification_observation_count=0,
                    last_updated_at=now,
                )
                session.add(att_row)
                participants.append(
                    ParticipantDetail(
                        id=p.id,
                        student_id=st.id,
                        student_name=st.full_name,
                        student_number=st.student_number,
                        attendance_status="SCHEDULED",
                        individual_monitoring_status="ACTIVE",
                    )
                )

            history_row = DemoGroupSessionAssignmentHistoryRow(
                id=uuid4(),
                institution_id=institution_id,
                group_session_id=group_session.id,
                invigilator_id=invig.id,
                invigilator_name=invig.full_name,
                assigned_by=admin_id,
                assigned_at=now,
                status="PENDING",
                created_at=now,
            )
            session.add(history_row)
            session.flush()

            _record_session_lifecycle_event(
                session=session,
                institution_id=institution_id,
                group_session_id=group_session.id,
                event_type="SESSION_CREATED",
                actor_id=admin_id,
                actor_role="admin",
                actor_email=admin_email,
                new_values={"title": group_session.title, "session_code": group_session.session_code},
                created_at=now,
            )
            _record_session_lifecycle_event(
                session=session,
                institution_id=institution_id,
                group_session_id=group_session.id,
                event_type="SESSION_SCHEDULED",
                actor_id=admin_id,
                actor_role="admin",
                actor_email=admin_email,
                new_values={"start": str(start), "end": str(end), "duration": duration, "timezone": getattr(req, "timezone", "UTC") or "UTC"},
                created_at=now,
            )
            _record_session_lifecycle_event(
                session=session,
                institution_id=institution_id,
                group_session_id=group_session.id,
                event_type="INVIGILATOR_ASSIGNED",
                actor_id=admin_id,
                actor_role="admin",
                actor_email=admin_email,
                new_values={"invigilator_id": str(invig.id), "invigilator_name": invig.full_name},
                created_at=now,
            )

            history = [
                AssignmentHistoryEntry(
                    id=history_row.id,
                    group_session_id=group_session.id,
                    invigilator_id=invig.id,
                    invigilator_name=invig.full_name,
                    assigned_by=admin_id,
                    assigned_at=now,
                    status="PENDING",
                    created_at=now,
                )
            ]

            logger.info(
                "AUDIT SUCCESS [GROUP_SESSION_CREATED]: Session %s ('%s') created with %d students assigned to invigilator %s",
                group_session.session_code,
                group_session.title,
                len(students),
                invig.full_name,
            )

            # Snapshot response data before session closes
            resp = GroupSessionResponse(
                id=group_session.id,
                institution_id=group_session.institution_id,
                session_code=group_session.session_code,
                title=group_session.title,
                exam_id=group_session.exam_id,
                exam_title=group_session.exam_title,
                course_id=group_session.course_id,
                course_code=group_session.course_code,
                primary_invigilator_id=group_session.primary_invigilator_id,
                primary_invigilator_name=group_session.primary_invigilator_name,
                primary_invigilator_email=invig.email,
                scheduled_start=_to_utc(group_session.scheduled_start),
                scheduled_end=_to_utc(group_session.scheduled_end),
                duration_minutes=group_session.duration_minutes,
                actual_start=None,
                actual_end=None,
                status=group_session.status,
                assignment_status="PENDING",
                assigned_at=now,
                acceptance_deadline=_to_utc(group_session.acceptance_deadline),
                room_location=group_session.room_location,
                participant_count=len(participants),
                participants=participants,
                history=history,
                created_at=_to_utc(group_session.created_at),
            )

        # 6. Dispatch Notification Email Asynchronously
        try:
            await self.email_service.send_assignment_notification(
                to_email=invig.email,
                recipient_name=invig.full_name,
                session_title=resp.title,
                exam_title=resp.exam_title,
                scheduled_start=start.strftime("%Y-%m-%d %H:%M UTC"),
                scheduled_end=end.strftime("%Y-%m-%d %H:%M UTC"),
                student_count=len(participants),
            )
        except Exception as exc:
            logger.warning("Could not dispatch assignment notification email: %s", exc)

        return resp

    async def create_and_schedule_exam(
        self,
        institution_id: UUID,
        admin_id: UUID | None,
        admin_email: str | None,
        req: CreateAndScheduleExamRequest,
    ) -> GroupSessionResponse:
        start = _parse_scheduled_datetime(req.scheduled_start, getattr(req, "timezone", None))
        end = _parse_scheduled_datetime(req.scheduled_end, getattr(req, "timezone", None))
        if not start or not end or end <= start:
            raise ApiError("INVALID_SCHEDULE", "scheduled_end must be later than scheduled_start.", 400)

        duration = int((end - start).total_seconds() / 60)
        if duration < 5:
            raise ApiError("INVALID_DURATION", "Examination duration must be at least 5 minutes.", 400)

        if not req.primary_invigilator_id:
            raise ApiError("INVIGILATOR_REQUIRED", "Assigned primary invigilator is required.", 400)

        if not req.student_ids:
            raise ApiError("STUDENTS_REQUIRED", "At least one student participant is required.", 400)

        now = datetime.now(UTC)

        with self.db_manager.session_scope() as session:
            # 1. Validate Course
            course = session.scalar(
                select(DemoCourseRow).where(
                    DemoCourseRow.id == req.course_id,
                    DemoCourseRow.institution_id == institution_id,
                )
            )
            if not course:
                raise ApiError("COURSE_NOT_FOUND", "Specified course does not exist in institution.", 404)

            # 2. Validate Invigilator
            invig = session.scalar(
                select(DemoInvigilatorRow).where(
                    DemoInvigilatorRow.id == req.primary_invigilator_id,
                    DemoInvigilatorRow.institution_id == institution_id,
                )
            )
            if not invig:
                raise ApiError("INVIGILATOR_NOT_FOUND", "Specified invigilator does not exist in institution.", 404)

            # Check invigilator active credential status
            cred = session.scalar(
                select(InvigilatorCredentialRow).where(
                    InvigilatorCredentialRow.institution_id == institution_id,
                    or_(
                        InvigilatorCredentialRow.invigilator_id == invig.id,
                        InvigilatorCredentialRow.email == invig.email,
                    ),
                )
            )
            if cred and cred.status != "ACTIVE":
                raise ApiError(
                    "INVIGILATOR_NOT_ACTIVE",
                    f"Cannot assign invigilator '{invig.full_name}'. Account status is '{cred.status}'.",
                    400,
                )

            # 3. Check Scheduling Conflicts
            conflicts = self.check_conflicts(
                institution_id,
                ConflictCheckRequest(
                    scheduled_start=start,
                    scheduled_end=end,
                    student_ids=req.student_ids,
                    invigilator_id=invig.id,
                ),
            )
            if conflicts.invigilator_conflict:
                raise ApiError(
                    "INVIGILATOR_SCHEDULE_CONFLICT",
                    f"Invigilator '{invig.full_name}' is already assigned to session '{conflicts.invigilator_conflict.conflicting_session_code}' at overlapping time.",
                    409,
                )
            if conflicts.student_conflicts:
                sc = conflicts.student_conflicts[0]
                raise ApiError(
                    "STUDENT_SCHEDULE_CONFLICT",
                    f"Student '{sc.student_name}' ({sc.student_number}) has an overlapping session '{sc.conflicting_session_code}'.",
                    409,
                )

            # 4. Validate all student IDs
            if req.student_ids:
                from neuroproctor.modules.university_data.router import get_university_service
                get_university_service().sync_students_to_operational(institution_id, req.student_ids, session)

            students = session.scalars(
                select(DemoStudentRow).where(
                    DemoStudentRow.institution_id == institution_id,
                    DemoStudentRow.id.in_(req.student_ids),
                )
            ).all()
            if len(students) != len(req.student_ids):
                raise ApiError(
                    "STUDENT_NOT_FOUND",
                    "One or more selected students do not exist or belong to another institution.",
                    404,
                )

            # 5. Atomic Transaction: Create Exam, Group Session, Participants, and Initial Assignment
            exam_id = uuid4()
            demo_exam = DemoExamRow(
                id=exam_id,
                institution_id=institution_id,
                course_id=course.id,
                course_code=course.code,
                title=req.title.strip(),
                duration_minutes=duration,
                scheduled_start=start,
                scheduled_end=end,
                invigilator_id=invig.id,
                invigilator_name=invig.full_name,
                ruleset=req.ruleset or {"camera_required": True, "screen_required": True},
                status="SCHEDULED",
                timezone=req.timezone or "UTC",
                is_demo=True,
            )
            session.add(demo_exam)
            session.flush()

            session_code = f"GS-{secrets.token_hex(4).upper()}"
            group_session = DemoGroupSessionRow(
                id=uuid4(),
                institution_id=institution_id,
                session_code=session_code,
                title=req.title.strip(),
                exam_id=demo_exam.id,
                exam_title=demo_exam.title,
                course_id=course.id,
                course_code=course.code,
                primary_invigilator_id=invig.id,
                primary_invigilator_name=invig.full_name,
                scheduled_start=start,
                scheduled_end=end,
                duration_minutes=duration,
                actual_start=None,
                actual_end=None,
                status="SCHEDULED",
                assignment_status="PENDING",
                assigned_at=now,
                acceptance_deadline=(
                    min(now + timedelta(hours=24), _utc_start)
                    if (_utc_start := _to_utc(start)) is not None
                    else (now + timedelta(hours=24))
                ),
                room_location=req.room_location.strip() if req.room_location else None,
                timezone=req.timezone or "UTC",
                is_demo=False,
                created_at=now,
            )
            session.add(group_session)
            session.flush()

            participants: list[ParticipantDetail] = []
            for st in students:
                p = DemoSessionParticipantRow(
                    id=uuid4(),
                    institution_id=institution_id,
                    group_session_id=group_session.id,
                    student_id=st.id,
                    student_name=st.full_name,
                    student_number=st.student_number,
                    attendance_status="SCHEDULED",
                    individual_monitoring_status="ACTIVE",
                    compliance_score=1.0,
                    is_demo=False,
                )
                session.add(p)
                # Session-specific attendance record initialized (NP-FEATURE-21)
                att_row = ExamSessionAttendanceRow(
                    attendance_id=uuid4(),
                    institution_id=institution_id,
                    session_id=group_session.id,
                    student_id=st.id,
                    university_student_uuid=str(st.id),
                    canonical_roll_number=st.student_number,
                    attendance_status="NOT_STARTED",
                    verification_observation_count=0,
                    last_updated_at=now,
                )
                session.add(att_row)
                participants.append(
                    ParticipantDetail(
                        id=p.id,
                        student_id=st.id,
                        student_name=st.full_name,
                        student_number=st.student_number,
                        attendance_status="SCHEDULED",
                        individual_monitoring_status="ACTIVE",
                    )
                )

            history_row = DemoGroupSessionAssignmentHistoryRow(
                id=uuid4(),
                institution_id=institution_id,
                group_session_id=group_session.id,
                invigilator_id=invig.id,
                invigilator_name=invig.full_name,
                assigned_by=admin_id,
                assigned_at=now,
                status="PENDING",
                created_at=now,
            )
            session.add(history_row)
            session.flush()

            _record_session_lifecycle_event(
                session=session,
                institution_id=institution_id,
                group_session_id=group_session.id,
                event_type="SESSION_CREATED",
                actor_id=admin_id,
                actor_role="admin",
                actor_email=admin_email,
                new_values={"title": group_session.title, "session_code": group_session.session_code},
                created_at=now,
            )
            _record_session_lifecycle_event(
                session=session,
                institution_id=institution_id,
                group_session_id=group_session.id,
                event_type="SESSION_SCHEDULED",
                actor_id=admin_id,
                actor_role="admin",
                actor_email=admin_email,
                new_values={"start": str(start), "end": str(end), "duration": duration, "timezone": getattr(req, "timezone", "UTC") or "UTC"},
                created_at=now,
            )
            _record_session_lifecycle_event(
                session=session,
                institution_id=institution_id,
                group_session_id=group_session.id,
                event_type="INVIGILATOR_ASSIGNED",
                actor_id=admin_id,
                actor_role="admin",
                actor_email=admin_email,
                new_values={"invigilator_id": str(invig.id), "invigilator_name": invig.full_name},
                created_at=now,
            )

            history = [
                AssignmentHistoryEntry(
                    id=history_row.id,
                    group_session_id=group_session.id,
                    invigilator_id=invig.id,
                    invigilator_name=invig.full_name,
                    assigned_by=admin_id,
                    assigned_at=now,
                    status="PENDING",
                    created_at=now,
                )
            ]

            logger.info(
                "AUDIT SUCCESS [EXAM_AND_SESSION_CREATED]: Exam %s & Session %s ('%s') created with %d students assigned to invigilator %s",
                demo_exam.id,
                group_session.session_code,
                group_session.title,
                len(students),
                invig.full_name,
            )

            resp = GroupSessionResponse(
                id=group_session.id,
                institution_id=group_session.institution_id,
                session_code=group_session.session_code,
                title=group_session.title,
                exam_id=group_session.exam_id,
                exam_title=group_session.exam_title,
                course_id=group_session.course_id,
                course_code=group_session.course_code,
                primary_invigilator_id=group_session.primary_invigilator_id,
                primary_invigilator_name=group_session.primary_invigilator_name,
                primary_invigilator_email=invig.email,
                scheduled_start=_to_utc(group_session.scheduled_start),
                scheduled_end=_to_utc(group_session.scheduled_end),
                duration_minutes=group_session.duration_minutes,
                actual_start=None,
                actual_end=None,
                status=group_session.status,
                assignment_status="PENDING",
                assigned_at=now,
                acceptance_deadline=_to_utc(group_session.acceptance_deadline),
                room_location=group_session.room_location,
                timezone=req.timezone or "UTC",
                participant_count=len(participants),
                participants=participants,
                history=history,
                created_at=_to_utc(group_session.created_at),
            )

        # Notify invigilator
        try:
            await self.email_service.send_assignment_notification(
                to_email=invig.email,
                recipient_name=invig.full_name,
                session_title=resp.title,
                exam_title=resp.exam_title,
                scheduled_start=start.strftime("%Y-%m-%d %H:%M UTC"),
                scheduled_end=end.strftime("%Y-%m-%d %H:%M UTC"),
                student_count=len(participants),
            )
        except Exception as exc:
            logger.warning("Could not dispatch assignment notification email: %s", exc)

        return resp

    def update_group_session_schedule(
        self,
        institution_id: UUID,
        session_identifier: str | UUID,
        req: UpdateGroupSessionScheduleRequest,
    ) -> GroupSessionResponse:
        start = _parse_scheduled_datetime(req.scheduled_start, getattr(req, "timezone", None))
        end = _parse_scheduled_datetime(req.scheduled_end, getattr(req, "timezone", None))
        if not start or not end or end <= start:
            raise ApiError("INVALID_SCHEDULE", "scheduled_end must be later than scheduled_start.", 400)

        duration = int((end - start).total_seconds() / 60)
        if duration < 5:
            raise ApiError("INVALID_DURATION", "Session duration must be at least 5 minutes.", 400)

        sess_str = str(session_identifier).strip()
        parsed_id = _parse_uuid(sess_str)

        with self.db_manager.session_scope() as session:
            self.reconcile_expired_assignments(session, institution_id)
            gs_conds = [DemoGroupSessionRow.session_code == sess_str]
            if parsed_id:
                gs_conds.append(DemoGroupSessionRow.id == parsed_id)
            gs = session.scalar(
                select(DemoGroupSessionRow).where(
                    DemoGroupSessionRow.institution_id == institution_id,
                    or_(*gs_conds),
                )
            )
            if not gs:
                raise ApiError("SESSION_NOT_FOUND", f"Group session '{sess_str}' was not found.", 404)

            if gs.status in ("COMPLETED", "CANCELLED"):
                raise ApiError("INVALID_SESSION_STATE", f"Cannot edit schedule for session in status '{gs.status}'.", 400)

            # Check conflicts for assigned invigilator and enrolled students (excluding this session)
            student_ids = session.scalars(
                select(DemoSessionParticipantRow.student_id).where(
                    DemoSessionParticipantRow.group_session_id == gs.id
                )
            ).all()

            conflicts = self.check_conflicts(
                institution_id,
                ConflictCheckRequest(
                    scheduled_start=start,
                    scheduled_end=end,
                    student_ids=list(student_ids),
                    invigilator_id=gs.primary_invigilator_id,
                    exclude_session_id=gs.id,
                ),
            )
            if conflicts.invigilator_conflict:
                raise ApiError(
                    "INVIGILATOR_SCHEDULE_CONFLICT",
                    f"Invigilator '{gs.primary_invigilator_name}' has a conflicting session at updated time.",
                    409,
                )
            if conflicts.student_conflicts:
                sc = conflicts.student_conflicts[0]
                raise ApiError(
                    "STUDENT_SCHEDULE_CONFLICT",
                    f"Student '{sc.student_name}' ({sc.student_number}) has an overlapping session at updated time.",
                    409,
                )

            gs.scheduled_start = start
            gs.scheduled_end = end
            gs.duration_minutes = duration
            if req.room_location is not None:
                gs.room_location = req.room_location.strip() if req.room_location else None

            # Also sync with linked DemoExamRow if present
            if gs.exam_id:
                exam = session.get(DemoExamRow, gs.exam_id)
                if exam:
                    exam.scheduled_start = start
                    exam.scheduled_end = end
                    exam.duration_minutes = duration

            session.flush()

            now = datetime.now(UTC)
            _record_session_lifecycle_event(
                session=session,
                institution_id=institution_id,
                group_session_id=gs.id,
                event_type="SESSION_UPDATED",
                previous_values=None,
                new_values={
                    "scheduled_start": str(start),
                    "scheduled_end": str(end),
                    "duration_minutes": duration,
                    "room_location": gs.room_location,
                },
                reason="Schedule updated",
                created_at=now,
            )

            logger.info(
                "AUDIT SUCCESS [SCHEDULE_UPDATED]: Session %s schedule updated to %s - %s",
                gs.session_code,
                start,
                end,
            )

        return self.get_group_session(institution_id, gs.id, role="university_admin")

    def update_group_session(
        self,
        institution_id: UUID,
        session_identifier: str | UUID,
        admin_id: UUID | None,
        admin_email: str | None,
        req: UpdateGroupSessionRequest,
    ) -> GroupSessionResponse:
        sess_str = str(session_identifier).strip()
        parsed_id = _parse_uuid(sess_str)
        now = datetime.now(UTC)

        with self.db_manager.session_scope() as session:
            self.reconcile_expired_assignments(session, institution_id)
            gs_conds = [DemoGroupSessionRow.session_code == sess_str]
            if parsed_id:
                gs_conds.append(DemoGroupSessionRow.id == parsed_id)
            gs = session.scalar(
                select(DemoGroupSessionRow).where(
                    DemoGroupSessionRow.institution_id == institution_id,
                    or_(*gs_conds),
                )
            )
            if not gs:
                raise ApiError("SESSION_NOT_FOUND", f"Group session '{sess_str}' was not found.", 404)

            # Enforce status rules
            if gs.status in ("COMPLETED", "CANCELLED"):
                raise ApiError(
                    "SESSION_LOCKED_HISTORICAL",
                    f"Cannot edit examination session with status '{gs.status}'. Completed and canceled sessions are immutable historical records.",
                    400,
                )

            if gs.status in ("LIVE", "IN_PROGRESS"):
                # Active sessions: roster and timing locked
                if (
                    req.title is not None
                    or req.scheduled_start is not None
                    or req.scheduled_end is not None
                    or req.primary_invigilator_id is not None
                    or req.student_ids is not None
                ):
                    raise ApiError(
                        "ACTIVE_SESSION_LOCKED",
                        "Live and in-progress sessions cannot have schedule, title, invigilator, or participant roster modified.",
                        400,
                    )
                if req.room_location is not None:
                    prev_loc = gs.room_location
                    gs.room_location = req.room_location.strip() or None
                    _record_session_lifecycle_event(
                        session=session,
                        institution_id=institution_id,
                        group_session_id=gs.id,
                        event_type="SESSION_UPDATED",
                        actor_id=admin_id,
                        actor_role="admin",
                        actor_email=admin_email,
                        previous_values={"room_location": prev_loc},
                        new_values={"room_location": gs.room_location},
                        reason="Room location update during active session",
                        created_at=now,
                    )
                return self.get_group_session(institution_id, gs.id, role="university_admin")

            # Status is SCHEDULED -> full update allowed
            prev_values: dict[str, Any] = {}
            new_values: dict[str, Any] = {}

            # 1. Update Title
            if req.title and req.title.strip() and req.title.strip() != gs.title:
                prev_values["title"] = gs.title
                gs.title = req.title.strip()
                new_values["title"] = gs.title
                if gs.exam_id:
                    exam = session.get(DemoExamRow, gs.exam_id)
                    if exam:
                        exam.title = gs.title

            # 2. Update Timezone
            if req.timezone and req.timezone.strip() and req.timezone.strip() != getattr(gs, "timezone", "UTC"):
                prev_values["timezone"] = getattr(gs, "timezone", "UTC")
                gs.timezone = req.timezone.strip()
                new_values["timezone"] = gs.timezone
                if gs.exam_id:
                    exam = session.get(DemoExamRow, gs.exam_id)
                    if exam:
                        exam.timezone = gs.timezone

            # 3. Update Room Location
            if req.room_location is not None:
                new_loc = req.room_location.strip() or None
                if new_loc != gs.room_location:
                    prev_values["room_location"] = gs.room_location
                    gs.room_location = new_loc
                    new_values["room_location"] = new_loc

            # 4. Update Schedule & Duration
            eff_tz = req.timezone or getattr(gs, "timezone", None)
            eff_start = _parse_scheduled_datetime(req.scheduled_start, eff_tz) if req.scheduled_start else gs.scheduled_start
            eff_end = _parse_scheduled_datetime(req.scheduled_end, eff_tz) if req.scheduled_end else gs.scheduled_end
            if eff_start is None or eff_end is None:
                raise ApiError("INVALID_SCHEDULE", "Both scheduled_start and scheduled_end are required.", 400)
            if eff_end <= eff_start:
                raise ApiError("INVALID_SCHEDULE", "scheduled_end must be later than scheduled_start.", 400)
            dur = int((eff_end - eff_start).total_seconds() / 60)
            if dur < 5:
                raise ApiError("INVALID_DURATION", "Session duration must be at least 5 minutes.", 400)

            if req.scheduled_start or req.scheduled_end:
                prev_values["scheduled_start"] = str(gs.scheduled_start)
                prev_values["scheduled_end"] = str(gs.scheduled_end)
                prev_values["duration_minutes"] = gs.duration_minutes
                gs.scheduled_start = eff_start
                gs.scheduled_end = eff_end
                gs.duration_minutes = dur
                new_values["scheduled_start"] = str(gs.scheduled_start)
                new_values["scheduled_end"] = str(gs.scheduled_end)
                new_values["duration_minutes"] = dur
                if gs.exam_id:
                    exam = session.get(DemoExamRow, gs.exam_id)
                    if exam:
                        exam.scheduled_start = eff_start
                        exam.scheduled_end = eff_end
                        exam.duration_minutes = dur

            # 5. Update Primary Invigilator
            reassigned = False
            old_invig_name = gs.primary_invigilator_name
            if req.primary_invigilator_id and req.primary_invigilator_id != gs.primary_invigilator_id:
                new_invig = session.scalar(
                    select(DemoInvigilatorRow).where(
                        DemoInvigilatorRow.id == req.primary_invigilator_id,
                        DemoInvigilatorRow.institution_id == institution_id,
                    )
                )
                if not new_invig:
                    raise ApiError("INVIGILATOR_NOT_FOUND", "Specified invigilator does not exist in institution.", 404)

                cred = session.scalar(
                    select(InvigilatorCredentialRow).where(
                        InvigilatorCredentialRow.institution_id == institution_id,
                        or_(
                            InvigilatorCredentialRow.invigilator_id == new_invig.id,
                            InvigilatorCredentialRow.email == new_invig.email,
                        ),
                    )
                )
                if cred and cred.status != "ACTIVE":
                    raise ApiError(
                        "INVIGILATOR_NOT_ACTIVE",
                        f"Cannot assign invigilator '{new_invig.full_name}'. Account status is '{cred.status}'.",
                        400,
                    )

                prev_values["primary_invigilator_name"] = old_invig_name
                gs.primary_invigilator_id = new_invig.id
                gs.primary_invigilator_name = new_invig.full_name
                gs.assignment_status = "PENDING"
                gs.assigned_at = now
                gs.responded_at = None
                gs.decline_reason = None
                new_values["primary_invigilator_name"] = new_invig.full_name

                if gs.exam_id:
                    exam = session.get(DemoExamRow, gs.exam_id)
                    if exam:
                        exam.invigilator_id = new_invig.id
                        exam.invigilator_name = new_invig.full_name

                hist = DemoGroupSessionAssignmentHistoryRow(
                    id=uuid4(),
                    institution_id=institution_id,
                    group_session_id=gs.id,
                    invigilator_id=new_invig.id,
                    invigilator_name=new_invig.full_name,
                    assigned_by=admin_id,
                    assigned_at=now,
                    status="PENDING",
                    created_at=now,
                )
                session.add(hist)
                reassigned = True

            # 6. Update Student Participant Roster
            if req.student_ids is not None:
                if not req.student_ids:
                    raise ApiError("STUDENTS_REQUIRED", "At least one student participant is required for examination session.", 400)
                from neuroproctor.modules.university_data.router import get_university_service
                get_university_service().sync_students_to_operational(institution_id, req.student_ids, session)
                target_students = session.scalars(
                    select(DemoStudentRow).where(
                        DemoStudentRow.institution_id == institution_id,
                        DemoStudentRow.id.in_(req.student_ids),
                    )
                ).all()
                if len(target_students) != len(set(req.student_ids)):
                    raise ApiError("STUDENT_NOT_FOUND", "One or more student IDs are invalid or belong to another institution.", 404)

                current_parts = session.scalars(
                    select(DemoSessionParticipantRow).where(
                        DemoSessionParticipantRow.group_session_id == gs.id
                    )
                ).all()
                current_student_ids = {p.student_id: p for p in current_parts}
                new_student_ids_set = set(req.student_ids)

                prev_values["participant_count"] = len(current_parts)

                # Remove students no longer in roster
                for sid, part_row in current_student_ids.items():
                    if sid not in new_student_ids_set:
                        session.delete(part_row)
                        session.execute(
                            delete(ExamSessionAttendanceRow).where(
                                ExamSessionAttendanceRow.session_id == gs.id,
                                ExamSessionAttendanceRow.student_id == sid,
                            )
                        )

                # Add new students
                for st in target_students:
                    if st.id not in current_student_ids:
                        new_p = DemoSessionParticipantRow(
                            id=uuid4(),
                            institution_id=institution_id,
                            group_session_id=gs.id,
                            student_id=st.id,
                            student_name=st.full_name,
                            student_number=st.student_number,
                            attendance_status="SCHEDULED",
                            individual_monitoring_status="ACTIVE",
                            compliance_score=1.0,
                            is_demo=True,
                        )
                        session.add(new_p)
                        att_status = "PENDING_VERIFICATION" if gs.status in ("LIVE", "IN_PROGRESS") else "NOT_STARTED"
                        new_att = ExamSessionAttendanceRow(
                            attendance_id=uuid4(),
                            institution_id=institution_id,
                            session_id=gs.id,
                            student_id=st.id,
                            university_student_uuid=str(st.id),
                            canonical_roll_number=st.student_number,
                            attendance_status=att_status,
                            verification_observation_count=0,
                            last_updated_at=now,
                        )
                        session.add(new_att)

                new_values["participant_count"] = len(req.student_ids)

            # 7. Perform conflict checks excluding current session
            effective_invig_id = gs.primary_invigilator_id
            effective_student_ids = req.student_ids if req.student_ids is not None else list(
                session.scalars(
                    select(DemoSessionParticipantRow.student_id).where(
                        DemoSessionParticipantRow.group_session_id == gs.id
                    )
                ).all()
            )

            conflicts = self.check_conflicts(
                institution_id,
                ConflictCheckRequest(
                    scheduled_start=eff_start,
                    scheduled_end=eff_end,
                    student_ids=effective_student_ids,
                    invigilator_id=effective_invig_id,
                    exclude_session_id=gs.id,
                ),
            )
            if conflicts.invigilator_conflict:
                raise ApiError(
                    "INVIGILATOR_SCHEDULE_CONFLICT",
                    f"Invigilator '{gs.primary_invigilator_name}' has a conflicting session '{conflicts.invigilator_conflict.conflicting_session_code}' at updated time.",
                    409,
                )
            if conflicts.student_conflicts:
                sc = conflicts.student_conflicts[0]
                raise ApiError(
                    "STUDENT_SCHEDULE_CONFLICT",
                    f"Student '{sc.student_name}' ({sc.student_number}) has an overlapping session '{sc.conflicting_session_code}' at updated time.",
                    409,
                )

            session.flush()

            # Record audit events
            if reassigned:
                _record_session_lifecycle_event(
                    session=session,
                    institution_id=institution_id,
                    group_session_id=gs.id,
                    event_type="INVIGILATOR_REASSIGNED",
                    actor_id=admin_id,
                    actor_role="admin",
                    actor_email=admin_email,
                    previous_values={"primary_invigilator_name": old_invig_name},
                    new_values={"primary_invigilator_name": gs.primary_invigilator_name},
                    reason="Updated via Admin Session Editor",
                    created_at=now,
                )

            if prev_values or new_values:
                _record_session_lifecycle_event(
                    session=session,
                    institution_id=institution_id,
                    group_session_id=gs.id,
                    event_type="SESSION_UPDATED",
                    actor_id=admin_id,
                    actor_role="admin",
                    actor_email=admin_email,
                    previous_values=prev_values,
                    new_values=new_values,
                    reason="Admin examination session update",
                    created_at=now,
                )

            logger.info(
                "AUDIT SUCCESS [SESSION_UPDATED]: Session %s ('%s') updated by admin %s",
                gs.session_code,
                gs.title,
                admin_email or admin_id,
            )

        return self.get_group_session(institution_id, gs.id, role="university_admin")

    def list_group_sessions(
        self,
        institution_id: UUID,
        role: str,
        user_id: UUID | str | None = None,
        user_email: str | None = None,
        status: str | None = None,
        assignment_status: str | None = None,
        invigilator_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[GroupSessionResponse]:
        role_lower = role.lower()
        if role_lower not in {"university_admin", "exam_admin", "admin", "superadmin", "invigilator"}:
            raise ApiError(
                "ACCESS_DENIED",
                "Students and unauthorized identities cannot access examination sessions.",
                403,
            )

        with self.db_manager.session_scope() as session:
            self.reconcile_expired_assignments(session, institution_id)
            stmt = select(DemoGroupSessionRow).where(
                DemoGroupSessionRow.institution_id == institution_id
            )

            # Role restriction: invigilator sees only their assigned sessions
            if role.lower() == "invigilator":
                # Find invigilator IDs for user
                target_ids: list[UUID] = []
                invig_cred = session.scalar(
                    select(InvigilatorCredentialRow).where(
                        InvigilatorCredentialRow.institution_id == institution_id,
                        or_(
                            func.lower(InvigilatorCredentialRow.email) == (user_email or "").lower().strip(),
                            func.cast(InvigilatorCredentialRow.id, String) == str(user_id),
                        ),
                    )
                )
                if invig_cred:
                    target_ids.append(invig_cred.id)
                    if invig_cred.invigilator_id:
                        target_ids.append(invig_cred.invigilator_id)
                demo_invig = session.scalar(
                    select(DemoInvigilatorRow).where(
                        DemoInvigilatorRow.institution_id == institution_id,
                        or_(
                            func.lower(DemoInvigilatorRow.email) == (user_email or "").lower().strip(),
                            func.cast(DemoInvigilatorRow.id, String) == str(user_id),
                        ),
                    )
                )
                if demo_invig and demo_invig.id not in target_ids:
                    target_ids.append(demo_invig.id)
                elif user_id and not target_ids:
                    try:
                        target_ids.append(UUID(str(user_id)))
                    except Exception:
                        pass

                if target_ids:
                    stmt = stmt.where(
                        DemoGroupSessionRow.primary_invigilator_id.in_(target_ids),
                        ~DemoGroupSessionRow.title.like("Session % - %")
                    )
                else:
                    return []

            if status:
                stmt = stmt.where(DemoGroupSessionRow.status == status.upper())
            if assignment_status:
                stmt = stmt.where(DemoGroupSessionRow.assignment_status == assignment_status.upper())
            if invigilator_id and role.lower() != "invigilator":
                stmt = stmt.where(DemoGroupSessionRow.primary_invigilator_id == invigilator_id)

            stmt = stmt.order_by(
                DemoGroupSessionRow.created_at.desc(),
                DemoGroupSessionRow.scheduled_start.desc()
            ).offset(offset).limit(limit)
            sessions = session.scalars(stmt).all()

            results: list[GroupSessionResponse] = []
            for s in sessions:
                part_count = session.scalar(
                    select(func.count(DemoSessionParticipantRow.id)).where(
                        DemoSessionParticipantRow.group_session_id == s.id
                    )
                ) or 0

                results.append(
                    GroupSessionResponse(
                        id=s.id,
                        institution_id=s.institution_id,
                        session_code=s.session_code,
                        title=s.title,
                        exam_id=s.exam_id,
                        exam_title=s.exam_title,
                        course_id=s.course_id,
                        course_code=s.course_code,
                        primary_invigilator_id=s.primary_invigilator_id,
                        primary_invigilator_name=s.primary_invigilator_name,
                        scheduled_start=_to_utc(s.scheduled_start),
                        scheduled_end=_to_utc(s.scheduled_end),
                        duration_minutes=s.duration_minutes,
                        actual_start=_to_utc(s.actual_start),
                        actual_end=_to_utc(s.actual_end),
                        actual_duration_seconds=(
                            (s.actual_end - s.actual_start).total_seconds()
                            if s.actual_start and s.actual_end
                            else None
                        ),
                        status=s.status,
                        assignment_status=s.assignment_status,
                        decline_reason=s.decline_reason,
                        assigned_at=_to_utc(s.assigned_at),
                        responded_at=_to_utc(s.responded_at),
                        acceptance_deadline=_to_utc(getattr(s, "acceptance_deadline", None)),
                        room_location=s.room_location,
                        timezone=getattr(s, "timezone", None) or "UTC",
                        participant_count=part_count,
                        created_at=_to_utc(s.created_at),
                    )
                )
            return results

    def get_group_session(
        self,
        institution_id: UUID,
        session_identifier: str | UUID,
        role: str,
        user_id: UUID | str | None = None,
        user_email: str | None = None,
    ) -> GroupSessionResponse:
        role_lower = role.lower()
        if role_lower not in {"university_admin", "exam_admin", "admin", "superadmin", "invigilator"}:
            raise ApiError(
                "ACCESS_DENIED",
                f"Role '{role}' is not authorized to access examination session details.",
                403,
            )
        sess_str = str(session_identifier).strip()
        parsed_id = _parse_uuid(sess_str)
        with self.db_manager.session_scope() as session:
            self.reconcile_expired_assignments(session, institution_id)
            gs_conds = [DemoGroupSessionRow.session_code == sess_str]
            if parsed_id:
                gs_conds.append(DemoGroupSessionRow.id == parsed_id)
            gs = session.scalar(
                select(DemoGroupSessionRow).where(
                    DemoGroupSessionRow.institution_id == institution_id,
                    or_(*gs_conds),
                )
            )
            if not gs:
                raise ApiError("SESSION_NOT_FOUND", f"Group session '{sess_str}' was not found.", 404)

            # Enforce invigilator assignment check
            if role.lower() == "invigilator":
                parsed_user_id = _parse_uuid(user_id)
                cred_conds = [func.lower(InvigilatorCredentialRow.email) == (user_email or "").lower().strip()]
                if parsed_user_id:
                    cred_conds.append(InvigilatorCredentialRow.id == parsed_user_id)
                    cred_conds.append(InvigilatorCredentialRow.invigilator_id == parsed_user_id)

                invig_cred = session.scalar(
                    select(InvigilatorCredentialRow).where(
                        InvigilatorCredentialRow.institution_id == institution_id,
                        or_(*cred_conds),
                    )
                )
                target_ids = []
                if invig_cred:
                    target_ids.append(invig_cred.id)
                    if invig_cred.invigilator_id:
                        target_ids.append(invig_cred.invigilator_id)
                demo_invig = session.scalar(
                    select(DemoInvigilatorRow).where(
                        DemoInvigilatorRow.institution_id == institution_id,
                        or_(
                            func.lower(DemoInvigilatorRow.email) == (user_email or "").lower().strip(),
                            func.cast(DemoInvigilatorRow.id, String) == str(user_id),
                        ),
                    )
                )
                if demo_invig and demo_invig.id not in target_ids:
                    target_ids.append(demo_invig.id)
                elif parsed_user_id and not target_ids:
                    target_ids.append(parsed_user_id)

                if gs.primary_invigilator_id not in target_ids:
                    raise ApiError("ACCESS_DENIED", "You are not assigned to this examination session.", 403)

                if gs.assignment_status in ("DECLINED", "REVOKED"):
                    raise ApiError(
                        "ACCESS_DENIED",
                        f"Forbidden: You do not have access to this session because the assignment is {gs.assignment_status.lower()}.",
                        403,
                    )

            # Load participants (Redacted if invigilator has not accepted the assignment yet)
            if role.lower() == "invigilator" and gs.assignment_status != "ACCEPTED":
                participants = []
            else:
                participants = [
                    ParticipantDetail(
                        id=p.id,
                        student_id=p.student_id,
                        student_name=p.student_name,
                        student_number=p.student_number,
                        attendance_status=p.attendance_status,
                        individual_monitoring_status=p.individual_monitoring_status,
                        join_time=_to_utc(p.join_time),
                        leave_time=_to_utc(p.leave_time),
                        compliance_score=p.compliance_score,
                        total_events=p.total_events,
                        critical_events=p.critical_events,
                    )
                    for p in session.scalars(
                        select(DemoSessionParticipantRow)
                        .where(DemoSessionParticipantRow.group_session_id == gs.id)
                        .order_by(DemoSessionParticipantRow.student_number)
                    ).all()
                ]

            # Load history
            history = [
                AssignmentHistoryEntry(
                    id=h.id,
                    group_session_id=h.group_session_id,
                    invigilator_id=h.invigilator_id,
                    invigilator_name=h.invigilator_name,
                    assigned_by=h.assigned_by,
                    assigned_at=_to_utc(h.assigned_at),
                    status=h.status,
                    responded_at=_to_utc(h.responded_at),
                    decline_reason=h.decline_reason,
                    created_at=_to_utc(h.created_at),
                )
                for h in session.scalars(
                    select(DemoGroupSessionAssignmentHistoryRow)
                    .where(DemoGroupSessionAssignmentHistoryRow.group_session_id == gs.id)
                    .order_by(DemoGroupSessionAssignmentHistoryRow.created_at.desc())
                ).all()
            ]

            return GroupSessionResponse(
                id=gs.id,
                institution_id=gs.institution_id,
                session_code=gs.session_code,
                title=gs.title,
                exam_id=gs.exam_id,
                exam_title=gs.exam_title,
                course_id=gs.course_id,
                course_code=gs.course_code,
                primary_invigilator_id=gs.primary_invigilator_id,
                primary_invigilator_name=gs.primary_invigilator_name,
                scheduled_start=_to_utc(gs.scheduled_start),
                scheduled_end=_to_utc(gs.scheduled_end),
                duration_minutes=gs.duration_minutes,
                actual_start=_to_utc(gs.actual_start),
                actual_end=_to_utc(gs.actual_end),
                actual_duration_seconds=(
                    (gs.actual_end - gs.actual_start).total_seconds()
                    if gs.actual_start and gs.actual_end
                    else None
                ),
                status=gs.status,
                assignment_status=gs.assignment_status,
                decline_reason=gs.decline_reason,
                assigned_at=_to_utc(gs.assigned_at),
                responded_at=_to_utc(gs.responded_at),
                acceptance_deadline=_to_utc(getattr(gs, "acceptance_deadline", None)),
                room_location=gs.room_location,
                timezone=getattr(gs, "timezone", None) or "UTC",
                participant_count=len(participants),
                participants=participants,
                history=history,
                created_at=_to_utc(gs.created_at),
            )

    async def respond_to_assignment(
        self,
        institution_id: UUID,
        session_identifier: str | UUID,
        user_id: UUID | str,
        user_email: str | None,
        action: str,  # ACCEPT or DECLINE
        decline_reason: str | None = None,
    ) -> GroupSessionResponse:
        sess_str = str(session_identifier).strip()
        parsed_id = _parse_uuid(sess_str)
        act = action.strip().upper()
        if act not in ("ACCEPT", "DECLINE"):
            raise ApiError("INVALID_ACTION", "Action must be ACCEPT or DECLINE.", 400)

        now = datetime.now(UTC)

        with self.db_manager.session_scope() as session:
            self.reconcile_expired_assignments(session, institution_id)
            gs_conds = [DemoGroupSessionRow.session_code == sess_str]
            if parsed_id:
                gs_conds.append(DemoGroupSessionRow.id == parsed_id)
            gs = session.scalar(
                select(DemoGroupSessionRow).where(
                    DemoGroupSessionRow.institution_id == institution_id,
                    or_(*gs_conds),
                )
            )
            if not gs:
                raise ApiError("SESSION_NOT_FOUND", f"Group session '{sess_str}' was not found.", 404)

            # Resolve invigilator
            parsed_user_id = _parse_uuid(user_id)
            cred_conds = [func.lower(InvigilatorCredentialRow.email) == (user_email or "").lower().strip()]
            if parsed_user_id:
                cred_conds.append(InvigilatorCredentialRow.id == parsed_user_id)
                cred_conds.append(InvigilatorCredentialRow.invigilator_id == parsed_user_id)

            invig_cred = session.scalar(
                select(InvigilatorCredentialRow).where(
                    InvigilatorCredentialRow.institution_id == institution_id,
                    or_(*cred_conds),
                )
            )
            target_ids = []
            if invig_cred:
                target_ids.append(invig_cred.id)
                if invig_cred.invigilator_id:
                    target_ids.append(invig_cred.invigilator_id)
            elif parsed_user_id:
                target_ids.append(parsed_user_id)

            if gs.primary_invigilator_id not in target_ids:
                raise ApiError(
                    "ACCESS_DENIED",
                    f"Forbidden: You are not the assigned invigilator for examination session '{sess_str}'.",
                    403,
                )

            if gs.status in ("COMPLETED", "CANCELLED"):
                raise ApiError(
                    "INVALID_SESSION_STATE",
                    f"Cannot respond to session in status '{gs.status}'.",
                    400,
                )

            # Check 24-hour / scheduled-start acceptance deadline expiry
            assigned_dt = _to_utc(gs.assigned_at) or _to_utc(gs.created_at)
            sched_start_dt = _to_utc(gs.scheduled_start)
            deadline = _to_utc(gs.acceptance_deadline) if getattr(gs, "acceptance_deadline", None) else None
            if not deadline and assigned_dt:
                raw_dl = assigned_dt + timedelta(hours=24)
                deadline = min(raw_dl, sched_start_dt) if sched_start_dt else raw_dl

            if (deadline and now >= deadline) or gs.assignment_status == "EXPIRED":
                gs.assignment_status = "EXPIRED"
                gs.responded_at = now
                session.flush()
                raise ApiError(
                    "ASSIGNMENT_EXPIRED",
                    f"The acceptance window for this duty assignment expired at {deadline.strftime('%Y-%m-%d %H:%M:%S UTC') if deadline else 'deadline'}. Administrative reassignment is required.",
                    400,
                )

            if gs.assignment_status != "PENDING":
                raise ApiError(
                    "INVALID_ASSIGNMENT_STATE",
                    f"Assignment is already '{gs.assignment_status}'. Cannot respond again.",
                    400,
                )

            if act == "ACCEPT":
                gs.assignment_status = "ACCEPTED"
                gs.responded_at = now
                reason_clean = None
            else:
                gs.assignment_status = "DECLINED"
                reason_clean = decline_reason.strip() if decline_reason else None
                gs.decline_reason = reason_clean
                gs.responded_at = now

            final_status = "ACCEPTED" if act == "ACCEPT" else "DECLINED"
            history_row = DemoGroupSessionAssignmentHistoryRow(
                id=uuid4(),
                institution_id=institution_id,
                group_session_id=gs.id,
                invigilator_id=gs.primary_invigilator_id,
                invigilator_name=gs.primary_invigilator_name,
                assigned_by=None,
                assigned_at=gs.assigned_at or now,
                status=final_status,
                responded_at=now,
                decline_reason=reason_clean,
                created_at=now,
            )
            session.add(history_row)
            session.flush()

            _record_session_lifecycle_event(
                session=session,
                institution_id=institution_id,
                group_session_id=gs.id,
                event_type="DUTY_ACCEPTED" if act == "ACCEPT" else "DUTY_DECLINED",
                actor_id=parsed_user_id,
                actor_role="invigilator",
                actor_email=user_email,
                new_values={"assignment_status": final_status},
                reason=reason_clean,
                created_at=now,
            )

            session_title = gs.title
            invig_name = gs.primary_invigilator_name

            logger.info(
                "AUDIT SUCCESS [ASSIGNMENT_RESPONDED]: Invigilator %s %s assignment for session %s ('%s')",
                invig_name,
                final_status,
                gs.session_code,
                session_title,
            )

        # Notify admin of accept or decline
        try:
            admin_notify_email = "admin@demo.neuroproctor.edu"
            if act == "ACCEPT":
                await self.email_service.send_assignment_accepted_notification(
                    admin_email=admin_notify_email,
                    invigilator_name=invig_name,
                    session_title=session_title,
                )
            else:
                await self.email_service.send_assignment_declined_notification(
                    admin_email=admin_notify_email,
                    invigilator_name=invig_name,
                    session_title=session_title,
                    decline_reason=reason_clean,
                )
        except Exception as exc:
            logger.warning("Could not dispatch admin assignment response email: %s", exc)

        return self.get_group_session(institution_id, sess_str, role="university_admin")

    async def reassign_group_session(
        self,
        institution_id: UUID,
        session_identifier: str | UUID,
        admin_id: UUID | None,
        admin_email: str | None,
        new_invigilator_id: UUID,
        reason: str | None = None,
    ) -> GroupSessionResponse:
        sess_str = str(session_identifier).strip()
        parsed_id = _parse_uuid(sess_str)
        now = datetime.now(UTC)

        with self.db_manager.session_scope() as session:
            self.reconcile_expired_assignments(session, institution_id)
            gs_conds = [DemoGroupSessionRow.session_code == sess_str]
            if parsed_id:
                gs_conds.append(DemoGroupSessionRow.id == parsed_id)
            gs = session.scalar(
                select(DemoGroupSessionRow).where(
                    DemoGroupSessionRow.institution_id == institution_id,
                    or_(*gs_conds),
                )
            )
            if not gs:
                raise ApiError("SESSION_NOT_FOUND", f"Group session '{sess_str}' was not found.", 404)

            if gs.status in ("COMPLETED", "CANCELLED", "CANCELED", "LIVE"):
                raise ApiError(
                    "IMMUTABLE_SESSION_ASSIGNMENT",
                    f"Cannot reassign invigilator for {gs.status} examination session. Reassignment is only allowed for scheduled sessions needing duty assignment.",
                    409,
                )
            if gs.status != "SCHEDULED":
                raise ApiError(
                    "IMMUTABLE_SESSION_ASSIGNMENT",
                    f"Cannot reassign invigilator for session with status '{gs.status}'. Only SCHEDULED sessions can be reassigned.",
                    409,
                )

            # Validate new invigilator
            new_invig = session.scalar(
                select(DemoInvigilatorRow).where(
                    DemoInvigilatorRow.id == new_invigilator_id,
                    DemoInvigilatorRow.institution_id == institution_id,
                )
            )
            if not new_invig:
                raise ApiError("INVIGILATOR_NOT_FOUND", "New invigilator does not exist in institution.", 404)

            # Check new invigilator active status
            cred = session.scalar(
                select(InvigilatorCredentialRow).where(
                    InvigilatorCredentialRow.institution_id == institution_id,
                    or_(
                        InvigilatorCredentialRow.invigilator_id == new_invig.id,
                        InvigilatorCredentialRow.email == new_invig.email,
                    ),
                )
            )
            if cred and cred.status != "ACTIVE":
                raise ApiError(
                    "INVIGILATOR_NOT_ACTIVE",
                    f"Cannot reassign to invigilator '{new_invig.full_name}'. Account status is '{cred.status}'.",
                    400,
                )

            # Check conflicts for new invigilator
            conflicts = self.check_conflicts(
                institution_id,
                ConflictCheckRequest(
                    scheduled_start=_to_utc(gs.scheduled_start),
                    scheduled_end=_to_utc(gs.scheduled_end),
                    invigilator_id=new_invig.id,
                    exclude_session_id=gs.id,
                ),
            )
            if conflicts.invigilator_conflict:
                raise ApiError(
                    "INVIGILATOR_SCHEDULE_CONFLICT",
                    f"Invigilator '{new_invig.full_name}' has an overlapping session '{conflicts.invigilator_conflict.conflicting_session_code}'.",
                    409,
                )

            # Mark any prior pending or accepted assignment history as REVOKED
            prior_active = session.scalars(
                select(DemoGroupSessionAssignmentHistoryRow).where(
                    DemoGroupSessionAssignmentHistoryRow.group_session_id == gs.id,
                    DemoGroupSessionAssignmentHistoryRow.status.in_(["PENDING", "ACCEPTED"]),
                )
            ).all()
            for p in prior_active:
                p.status = "REVOKED"
                p.responded_at = now
                if reason:
                    p.decline_reason = f"Revoked for reassignment: {reason}"

            # Update session with new primary invigilator
            old_invig_id = gs.primary_invigilator_id
            old_invig_name = gs.primary_invigilator_name
            gs.primary_invigilator_id = new_invig.id
            gs.primary_invigilator_name = new_invig.full_name
            gs.assignment_status = "PENDING"
            gs.decline_reason = None
            gs.assigned_at = now
            gs.responded_at = None
            sched_start = _to_utc(gs.scheduled_start)
            raw_deadline = now + timedelta(hours=24)
            gs.acceptance_deadline = min(raw_deadline, sched_start) if sched_start else raw_deadline

            # Add new assignment history entry
            history_row = DemoGroupSessionAssignmentHistoryRow(
                id=uuid4(),
                institution_id=institution_id,
                group_session_id=gs.id,
                invigilator_id=new_invig.id,
                invigilator_name=new_invig.full_name,
                assigned_by=admin_id,
                assigned_at=now,
                status="PENDING",
                created_at=now,
            )
            session.add(history_row)
            session.flush()

            _record_session_lifecycle_event(
                session=session,
                institution_id=institution_id,
                group_session_id=gs.id,
                event_type="INVIGILATOR_REASSIGNED",
                actor_id=admin_id,
                actor_role="admin",
                actor_email=admin_email,
                previous_values={"invigilator_id": str(old_invig_id) if old_invig_id else None, "invigilator_name": old_invig_name},
                new_values={"invigilator_id": str(new_invig.id), "invigilator_name": new_invig.full_name},
                reason=reason or "Admin reallocated invigilator duty",
                created_at=now,
            )

            part_count = session.scalar(
                select(func.count(DemoSessionParticipantRow.id)).where(
                    DemoSessionParticipantRow.group_session_id == gs.id
                )
            ) or 0

            session_title = gs.title
            exam_title = gs.exam_title
            start_fmt = _to_utc(gs.scheduled_start).strftime("%Y-%m-%d %H:%M UTC")
            end_fmt = _to_utc(gs.scheduled_end).strftime("%Y-%m-%d %H:%M UTC")

            logger.info(
                "AUDIT SUCCESS [GROUP_SESSION_REASSIGNED]: Session %s reassigned from %s to %s by admin %s",
                gs.session_code,
                old_invig_name,
                new_invig.full_name,
                admin_email or admin_id,
            )

        # Notify new invigilator
        try:
            await self.email_service.send_reassignment_notification(
                to_email=new_invig.email,
                recipient_name=new_invig.full_name,
                session_title=session_title,
                exam_title=exam_title,
                scheduled_start=start_fmt,
                scheduled_end=end_fmt,
                student_count=part_count,
            )
        except Exception as exc:
            logger.warning("Could not dispatch reassignment email: %s", exc)

        return self.get_group_session(institution_id, sess_str, role="university_admin")

    def cancel_group_session(
        self,
        institution_id: UUID,
        session_identifier: str | UUID,
        admin_id: UUID | None,
        reason: str | None = None,
    ) -> GroupSessionResponse:
        sess_str = str(session_identifier).strip()
        parsed_id = _parse_uuid(sess_str)
        with self.db_manager.session_scope() as session:
            self.reconcile_expired_assignments(session, institution_id)
            gs_conds = [DemoGroupSessionRow.session_code == sess_str]
            if parsed_id:
                gs_conds.append(DemoGroupSessionRow.id == parsed_id)
            gs = session.scalar(
                select(DemoGroupSessionRow).where(
                    DemoGroupSessionRow.institution_id == institution_id,
                    or_(*gs_conds),
                )
            )
            if not gs:
                raise ApiError("SESSION_NOT_FOUND", f"Group session '{sess_str}' was not found.", 404)

            now = datetime.now(UTC)
            was_live = gs.status in ("LIVE", "IN_PROGRESS")
            gs.status = "CANCELLED"
            gs.assignment_status = "REVOKED"
            gs.cancellation_reason = reason
            gs.canceled_at = now
            gs.canceled_by = admin_id

            # Finalize session attendance for canceled session (NP-FEATURE-21)
            att_rows = session.scalars(
                select(ExamSessionAttendanceRow).where(ExamSessionAttendanceRow.session_id == gs.id)
            ).all()
            for a in att_rows:
                if not was_live or a.attendance_status != "PRESENT":
                    a.attendance_status = "NOT_APPLICABLE"
                    a.verification_method = "SESSION_CANCELLED"
                    a.last_updated_at = now

            parts = session.scalars(
                select(DemoSessionParticipantRow).where(DemoSessionParticipantRow.group_session_id == gs.id)
            ).all()
            for p in parts:
                if not was_live or p.attendance_status != "PRESENT":
                    p.attendance_status = "NOT_APPLICABLE"

            _record_session_lifecycle_event(
                session=session,
                institution_id=institution_id,
                group_session_id=gs.id,
                event_type="SESSION_CANCELED",
                actor_id=admin_id,
                actor_role="admin",
                reason=reason,
                created_at=now,
            )

            prior_active = session.scalars(
                select(DemoGroupSessionAssignmentHistoryRow).where(
                    DemoGroupSessionAssignmentHistoryRow.group_session_id == gs.id,
                    DemoGroupSessionAssignmentHistoryRow.status.in_(["PENDING", "ACCEPTED"]),
                )
            ).all()
            for hist_p in prior_active:
                hist_p.status = "REVOKED"
                hist_p.responded_at = now
                if reason:
                    hist_p.decline_reason = f"Session cancelled: {reason}"

            logger.info(
                "AUDIT SUCCESS [GROUP_SESSION_CANCELLED]: Session %s cancelled by admin %s (reason: %s)",
                gs.session_code,
                admin_id,
                reason,
            )
            synced_gs_id = gs.id

        self._sync_session_rag_safe(institution_id, synced_gs_id)
        return self.get_group_session(institution_id, sess_str, role="university_admin")

    def start_group_session(
        self,
        institution_id: UUID,
        session_identifier: str | UUID,
        user_id: UUID | str | None,
        user_email: str | None,
        role: str,
        req: StartGroupSessionRequest | None = None,
    ) -> GroupSessionResponse:
        sess_str = str(session_identifier).strip()
        parsed_id = _parse_uuid(sess_str)
        role_lower = role.lower()
        if role_lower not in {"university_admin", "exam_admin", "admin", "superadmin", "invigilator"}:
            raise ApiError("ACCESS_DENIED", "Unauthorized role for starting examination session.", 403)

        req = req or StartGroupSessionRequest()
        now = datetime.now(UTC)

        with self.db_manager.session_scope() as session:
            self.reconcile_expired_assignments(session, institution_id)
            gs_conds = [DemoGroupSessionRow.session_code == sess_str]
            if parsed_id:
                gs_conds.append(DemoGroupSessionRow.id == parsed_id)
            gs = session.scalar(
                select(DemoGroupSessionRow).where(
                    DemoGroupSessionRow.institution_id == institution_id,
                    or_(*gs_conds),
                )
            )
            if not gs:
                raise ApiError("SESSION_NOT_FOUND", f"Group session '{sess_str}' was not found.", 404)

            # Check existing status
            if gs.status in ("LIVE", "IN_PROGRESS"):
                raise ApiError("SESSION_ALREADY_STARTED", f"Session '{sess_str}' is already LIVE.", 409)
            if gs.status in ("COMPLETED", "CANCELLED"):
                raise ApiError("INVALID_SESSION_STATE", f"Cannot start session in '{gs.status}' status.", 400)

            # Check assignment status
            if gs.assignment_status != "ACCEPTED":
                raise ApiError(
                    "DUTY_NOT_ACCEPTED",
                    f"Examination session duty has not been accepted (current assignment status: '{gs.assignment_status}'). An assigned invigilator must accept duty before starting.",
                    400,
                )

            # Role Authorization check
            is_admin = role_lower in {"university_admin", "exam_admin", "admin", "superadmin"}
            if not is_admin:
                parsed_user_id = _parse_uuid(user_id)
                cred_conds = [func.lower(InvigilatorCredentialRow.email) == (user_email or "").lower().strip()]
                if parsed_user_id:
                    cred_conds.append(InvigilatorCredentialRow.id == parsed_user_id)
                    cred_conds.append(InvigilatorCredentialRow.invigilator_id == parsed_user_id)

                invig_cred = session.scalar(
                    select(InvigilatorCredentialRow).where(
                        InvigilatorCredentialRow.institution_id == institution_id,
                        or_(*cred_conds),
                    )
                )
                target_ids = []
                if invig_cred:
                    target_ids.append(invig_cred.id)
                    if invig_cred.invigilator_id:
                        target_ids.append(invig_cred.invigilator_id)
                demo_invig = session.scalar(
                    select(DemoInvigilatorRow).where(
                        DemoInvigilatorRow.institution_id == institution_id,
                        or_(
                            func.lower(DemoInvigilatorRow.email) == (user_email or "").lower().strip(),
                            func.cast(DemoInvigilatorRow.id, String) == str(user_id),
                        ),
                    )
                )
                if demo_invig and demo_invig.id not in target_ids:
                    target_ids.append(demo_invig.id)
                elif parsed_user_id and not target_ids:
                    target_ids.append(parsed_user_id)

                if gs.primary_invigilator_id not in target_ids:
                    raise ApiError(
                        "ACCESS_DENIED",
                        f"Forbidden: You are not the assigned invigilator for examination session '{sess_str}'.",
                        403,
                    )

            # Scheduled start time validation (15-minute early start grace window)
            sched_start = _to_utc(gs.scheduled_start)
            if sched_start and now < sched_start:
                time_diff = (sched_start - now).total_seconds()
                early_start_window = getattr(self, "early_start_window_seconds", 900)  # default 15 minutes
                if time_diff > early_start_window:
                    if not is_admin:
                        raise ApiError(
                            "EARLY_START_PROHIBITED",
                            f"Examination cannot be started more than {int(early_start_window // 60)} minutes prior to its scheduled start time ({sched_start.strftime('%Y-%m-%d %H:%M:%S UTC')}). Current server time: {now.strftime('%Y-%m-%d %H:%M:%S UTC')}.",
                            400,
                        )
                    else:
                        if not req.early_start_override or not req.override_reason:
                            raise ApiError(
                                "EARLY_START_OVERRIDE_REQUIRED",
                                f"Session scheduled start time is {sched_start.strftime('%Y-%m-%d %H:%M:%S UTC')}. Admin early start beyond the allowed grace window requires 'early_start_override: true' and an audit-logged 'override_reason'.",
                                400,
                            )
                        logger.warning(
                            "AUDIT OVERRIDE [ADMIN_EARLY_START]: Admin %s started session %s early (reason: %s)",
                            user_id,
                            gs.session_code,
                            req.override_reason,
                        )

            # Transition to LIVE
            gs.status = "LIVE"
            gs.actual_start = now

            # Transition attendance to PENDING_VERIFICATION (NP-FEATURE-21)
            att_rows = session.scalars(
                select(ExamSessionAttendanceRow).where(
                    ExamSessionAttendanceRow.session_id == gs.id,
                    ExamSessionAttendanceRow.attendance_status == "NOT_STARTED",
                )
            ).all()
            for a in att_rows:
                a.attendance_status = "PENDING_VERIFICATION"
                a.last_updated_at = now

            parts = session.scalars(
                select(DemoSessionParticipantRow).where(DemoSessionParticipantRow.group_session_id == gs.id)
            ).all()
            for p in parts:
                if p.attendance_status in ("SCHEDULED", "NOT_STARTED"):
                    p.attendance_status = "PENDING_VERIFICATION"

            session.flush()

            _record_session_lifecycle_event(
                session=session,
                institution_id=institution_id,
                group_session_id=gs.id,
                event_type="SESSION_STARTED",
                actor_id=parsed_user_id if not is_admin else _parse_uuid(user_id),
                actor_role=role_lower,
                actor_email=user_email,
                new_values={"status": "LIVE", "actual_start": now.isoformat()},
                created_at=now,
            )

            # Update parent exam status to IN_PROGRESS if SCHEDULED
            exam = session.scalar(
                select(DemoExamRow).where(DemoExamRow.id == gs.exam_id)
            )
            if exam and exam.status == "SCHEDULED":
                exam.status = "IN_PROGRESS"

            logger.info(
                "AUDIT SUCCESS [GROUP_SESSION_STARTED]: Session %s transitioned to LIVE at %s by %s",
                gs.session_code,
                now.isoformat(),
                user_email or user_id,
            )
            synced_gs_id = gs.id

        self._sync_session_rag_safe(institution_id, synced_gs_id)
        return self.get_group_session(institution_id, sess_str, role=role, user_id=user_id, user_email=user_email)

    def finish_group_session(
        self,
        institution_id: UUID,
        session_identifier: str | UUID,
        user_id: UUID | str | None,
        user_email: str | None,
        role: str,
        req: FinishGroupSessionRequest | None = None,
    ) -> GroupSessionResponse:
        sess_str = str(session_identifier).strip()
        parsed_id = _parse_uuid(sess_str)
        role_lower = role.lower()
        if role_lower not in {"university_admin", "exam_admin", "admin", "superadmin", "invigilator"}:
            raise ApiError("ACCESS_DENIED", "Unauthorized role for completing examination session.", 403)

        now = datetime.now(UTC)

        with self.db_manager.session_scope() as session:
            self.reconcile_expired_assignments(session, institution_id)
            gs_conds = [DemoGroupSessionRow.session_code == sess_str]
            if parsed_id:
                gs_conds.append(DemoGroupSessionRow.id == parsed_id)
            gs = session.scalar(
                select(DemoGroupSessionRow).where(
                    DemoGroupSessionRow.institution_id == institution_id,
                    or_(*gs_conds),
                )
            )
            if not gs:
                raise ApiError("SESSION_NOT_FOUND", f"Group session '{sess_str}' was not found.", 404)

            # Check invigilator authorization
            is_admin = role_lower in {"university_admin", "exam_admin", "admin", "superadmin"}
            if not is_admin:
                parsed_user_id = _parse_uuid(user_id)
                cred_conds = [func.lower(InvigilatorCredentialRow.email) == (user_email or "").lower().strip()]
                if parsed_user_id:
                    cred_conds.append(InvigilatorCredentialRow.id == parsed_user_id)
                    cred_conds.append(InvigilatorCredentialRow.invigilator_id == parsed_user_id)

                invig_cred = session.scalar(
                    select(InvigilatorCredentialRow).where(
                        InvigilatorCredentialRow.institution_id == institution_id,
                        or_(*cred_conds),
                    )
                )
                target_ids = []
                if invig_cred:
                    target_ids.append(invig_cred.id)
                    if invig_cred.invigilator_id:
                        target_ids.append(invig_cred.invigilator_id)
                demo_invig = session.scalar(
                    select(DemoInvigilatorRow).where(
                        DemoInvigilatorRow.institution_id == institution_id,
                        or_(
                            func.lower(DemoInvigilatorRow.email) == (user_email or "").lower().strip(),
                            func.cast(DemoInvigilatorRow.id, String) == str(user_id),
                        ),
                    )
                )
                if demo_invig and demo_invig.id not in target_ids:
                    target_ids.append(demo_invig.id)
                elif parsed_user_id and not target_ids:
                    target_ids.append(parsed_user_id)

                if gs.primary_invigilator_id not in target_ids:
                    raise ApiError(
                        "ACCESS_DENIED",
                        f"Forbidden: You are not the assigned invigilator for examination session '{sess_str}'.",
                        403,
                    )

            # Idempotent completion check: ensure synced & return without duplicating lifecycle events
            if gs.status == "COMPLETED":
                synced_gs_id = gs.id
                self._sync_session_rag_safe(institution_id, synced_gs_id)
                return self.get_group_session(institution_id, sess_str, role=role, user_id=user_id, user_email=user_email)

            # Check status
            if gs.status not in ("LIVE", "IN_PROGRESS"):
                raise ApiError(
                    "INVALID_SESSION_STATE",
                    f"Cannot finish session with status '{gs.status}'. Session must be LIVE to complete.",
                    400,
                )

            # Transition to COMPLETED
            gs.status = "COMPLETED"
            gs.actual_end = now

            # Finalize session attendance (NP-FEATURE-21)
            # Determine monitoring coverage across attendance observations, telemetry metrics, alerts, and events
            from neuroproctor.modules.alerts.models import InvigilatorAlertRow
            from neuroproctor.modules.demo_university.models import (
                DemoStudentSessionEventRow,
                SessionTelemetryMetricsRow,
            )
            has_observations = (
                session.scalar(
                    select(func.count(ExamSessionAttendanceRow.attendance_id)).where(
                        ExamSessionAttendanceRow.session_id == gs.id,
                        ExamSessionAttendanceRow.verification_observation_count > 0,
                    )
                ) or 0
            ) > 0
            has_session_events = (
                session.scalar(
                    select(func.count(DemoStudentSessionEventRow.id)).where(
                        DemoStudentSessionEventRow.group_session_id == gs.id
                    )
                ) or 0
            ) > 0
            has_session_alerts = (
                session.scalar(
                    select(func.count(InvigilatorAlertRow.id)).where(
                        InvigilatorAlertRow.group_session_id == gs.id
                    )
                ) or 0
            ) > 0
            telem_row = session.scalar(
                select(SessionTelemetryMetricsRow).where(
                    SessionTelemetryMetricsRow.group_session_id == gs.id
                )
            )
            has_telemetry_frames = bool(telem_row and (telem_row.total_frames_processed or 0) > 0)
            has_telemetry_events = has_session_events or has_session_alerts or has_telemetry_frames
            has_present_students = (
                session.scalar(
                    select(func.count(ExamSessionAttendanceRow.attendance_id)).where(
                        ExamSessionAttendanceRow.session_id == gs.id,
                        ExamSessionAttendanceRow.attendance_status == "PRESENT",
                    )
                ) or 0
            ) > 0

            had_coverage = (
                req.had_monitoring_coverage
                if (req and req.had_monitoring_coverage is not None)
                else (has_observations or has_telemetry_events or has_present_students)
            )

            att_rows = session.scalars(
                select(ExamSessionAttendanceRow).where(ExamSessionAttendanceRow.session_id == gs.id)
            ).all()

            for a in att_rows:
                if a.attendance_status in ("PENDING_VERIFICATION", "NOT_STARTED"):
                    if had_coverage:
                        a.attendance_status = "ABSENT"
                        a.verification_method = "COVERED_UNVERIFIED_ABSENCE"
                    else:
                        a.attendance_status = "REVIEW_REQUIRED"
                        a.verification_method = "INADEQUATE_CAMERA_COVERAGE"
                        a.manual_review_reason = "Inadequate camera coverage during session; presence/absence cannot be confirmed."
                    a.last_updated_at = now

            # Sync DemoSessionParticipantRow attendance, real alert totals, and consistent monitoring status
            att_status_map = {a.student_id: a.attendance_status for a in att_rows}
            session_alerts = session.scalars(
                select(InvigilatorAlertRow).where(InvigilatorAlertRow.group_session_id == gs.id)
            ).all()
            session_events = session.scalars(
                select(DemoStudentSessionEventRow).where(DemoStudentSessionEventRow.group_session_id == gs.id)
            ).all()
            parts = session.scalars(
                select(DemoSessionParticipantRow).where(DemoSessionParticipantRow.group_session_id == gs.id)
            ).all()
            for p in parts:
                if p.student_id in att_status_map:
                    p.attendance_status = att_status_map[p.student_id]
                p_alerts = [al for al in session_alerts if al.student_id == p.student_id]
                p_events = [ev for ev in session_events if ev.participant_id == p.id or ev.student_id == p.student_id]
                actionable_alerts = [al for al in p_alerts if (al.status or "").upper() != "DISMISSED"]
                confirmed_alerts = [al for al in p_alerts if (al.status or "").upper() in ("RESOLVED", "CONFIRMED")]
                pending_alerts = [al for al in p_alerts if (al.status or "").upper() in ("NEW", "UNACKNOWLEDGED", "ACKNOWLEDGED", "UNDER_REVIEW", "PENDING")]
                crit_alerts = [al for al in actionable_alerts if (al.severity or "").upper() in ("CRITICAL", "HIGH")]
                crit_events = [ev for ev in p_events if (ev.severity or "").upper() in ("CRITICAL", "HIGH")]

                p.total_events = len(p_alerts) + len(p_events)
                p.critical_events = len(crit_alerts) + len(crit_events)
                att_st = (p.attendance_status or "").upper()
                if confirmed_alerts:
                    p.individual_monitoring_status = "CONFIRMED_ANOMALIES"
                elif pending_alerts or p_events or att_st == "REVIEW_REQUIRED":
                    p.individual_monitoring_status = "UNDER_REVIEW"
                elif att_st == "ABSENT":
                    p.individual_monitoring_status = "ABSENT"
                elif att_st in ("PRESENT", "ATTENDED"):
                    p.individual_monitoring_status = "CLEARED"
                else:
                    p.individual_monitoring_status = "PENDING"

                # Transparent provisional compliance penalty (never below 0.0)
                penalty = (0.15 * len(confirmed_alerts)) + (0.05 * len(pending_alerts)) + (0.05 * len(crit_events))
                if att_st in ("ABSENT", "NOT_STARTED", "PENDING_VERIFICATION", "NOT_APPLICABLE"):
                    p.compliance_score = 0.0 if att_st == "ABSENT" else 1.0
                else:
                    p.compliance_score = round(max(0.0, min(1.0, 1.0 - penalty)), 2)

            session.flush()

            _record_session_lifecycle_event(
                session=session,
                institution_id=institution_id,
                group_session_id=gs.id,
                event_type="SESSION_COMPLETED",
                actor_id=parsed_user_id if not is_admin else _parse_uuid(user_id),
                actor_role=role_lower,
                actor_email=user_email,
                new_values={"status": "COMPLETED", "actual_end": now.isoformat()},
                created_at=now,
            )

            # Update parent exam status to COMPLETED if all sessions finished
            other_active = session.scalar(
                select(func.count(DemoGroupSessionRow.id)).where(
                    DemoGroupSessionRow.exam_id == gs.exam_id,
                    DemoGroupSessionRow.status.in_(["SCHEDULED", "LIVE", "IN_PROGRESS"]),
                )
            ) or 0
            if other_active == 0:
                exam = session.scalar(
                    select(DemoExamRow).where(DemoExamRow.id == gs.exam_id)
                )
                if exam:
                    exam.status = "COMPLETED"

            logger.info(
                "AUDIT SUCCESS [GROUP_SESSION_COMPLETED]: Session %s completed at %s by %s",
                gs.session_code,
                now.isoformat(),
                user_email or user_id,
            )
            synced_gs_id = gs.id

        self._sync_session_rag_safe(institution_id, synced_gs_id)
        return self.get_group_session(institution_id, sess_str, role=role, user_id=user_id, user_email=user_email)

    @staticmethod
    def _sync_session_rag_safe(institution_id: UUID, session_id: UUID) -> None:
        """Synchronize updated session state with Session RAG after DB transaction commit."""
        try:
            from neuroproctor.modules.session_intelligence.sync_service import SessionRAGSyncService
            SessionRAGSyncService.get_instance().sync_group_session(institution_id, session_id)
        except Exception as exc:
            logger.error(
                "Session RAG post-transition sync error for session %s: %s",
                session_id,
                exc,
                exc_info=True,
            )

    @classmethod
    def record_face_verification_attendance(
        cls,
        group_session_id: UUID | str,
        matched_identifier: str,
        confidence: float,
        camera_source: str | None = None,
        track_id: int | str | None = None,
        evidence_reference: str | None = None,
        is_conflict: bool = False,
        conflict_reason: str | None = None,
    ) -> ExamSessionAttendance | None:
        """Records automatic ArcFace face-verified session attendance (NP-FEATURE-21)."""
        sess_uuid = _parse_uuid(group_session_id)
        if not sess_uuid:
            return None

        clean_id = str(matched_identifier).strip()
        matched_uuid = _parse_uuid(clean_id)
        now = datetime.now(UTC)

        with DatabaseManager.get_instance().session_scope() as session:
            gs = session.scalar(
                select(DemoGroupSessionRow).where(DemoGroupSessionRow.id == sess_uuid)
            )
            if not gs or gs.status not in ("LIVE", "IN_PROGRESS"):
                logger.debug(
                    "Biometric attendance skipped for session %s: status is %s",
                    sess_uuid,
                    gs.status if gs else "NOT_FOUND",
                )
                return None

            # Find matching student among registered participants for THIS session
            match_conds = [func.lower(ExamSessionAttendanceRow.canonical_roll_number) == clean_id.lower()]
            if matched_uuid:
                match_conds.append(ExamSessionAttendanceRow.student_id == matched_uuid)
                match_conds.append(ExamSessionAttendanceRow.university_student_uuid == str(matched_uuid))

            att = session.scalar(
                select(ExamSessionAttendanceRow).where(
                    ExamSessionAttendanceRow.session_id == sess_uuid,
                    or_(*match_conds),
                )
            )

            # If not matched directly on ExamSessionAttendanceRow, check DemoStudentRow
            if not att:
                stu_conds = [func.lower(DemoStudentRow.student_number) == clean_id.lower()]
                if matched_uuid:
                    stu_conds.append(DemoStudentRow.id == matched_uuid)
                stu = session.scalar(
                    select(DemoStudentRow).where(
                        DemoStudentRow.institution_id == gs.institution_id,
                        or_(*stu_conds),
                    )
                )
                if stu:
                    att = session.scalar(
                        select(ExamSessionAttendanceRow).where(
                            ExamSessionAttendanceRow.session_id == sess_uuid,
                            ExamSessionAttendanceRow.student_id == stu.id,
                        )
                    )

            if not att and matched_uuid:
                try:
                    from neuroproctor.modules.university_data.database import UniversityDatabaseManager
                    from neuroproctor.modules.university_data.models import UniversityStudent
                    with UniversityDatabaseManager.get_instance().session() as u_session:
                        u_st = u_session.execute(
                            select(UniversityStudent).where(
                                (UniversityStudent.id == str(matched_uuid)) | (UniversityStudent.roll_number == clean_id)
                            )
                        ).scalar_one_or_none()
                        if u_st:
                            att = session.scalar(
                                select(ExamSessionAttendanceRow).where(
                                    ExamSessionAttendanceRow.session_id == sess_uuid,
                                    func.lower(ExamSessionAttendanceRow.canonical_roll_number) == u_st.roll_number.lower(),
                                )
                            )
                except Exception:
                    pass

            if not att:
                # Student is NOT enrolled in this specific session's roster
                logger.warning(
                    "Candidate '%s' verified by AI but NOT registered in session %s",
                    clean_id,
                    gs.session_code,
                )
                return None

            if is_conflict:
                att.attendance_status = "REVIEW_REQUIRED"
                att.verification_method = "IDENTITY_CONFLICT_DETECTED"
                att.manual_review_reason = conflict_reason or "Conflicting simultaneous face tracks claiming same identity."
                att.last_updated_at = now
            else:
                att.attendance_status = "PRESENT"
                if att.first_verified_at is None:
                    att.first_verified_at = now
                att.last_verified_at = now
                att.verification_observation_count += 1
                curr_conf = att.verification_confidence or 0.0
                att.verification_confidence = round(max(curr_conf, float(confidence)), 3)
                att.verification_method = "ARCFACE_AUTOMATIC"
                if camera_source:
                    att.camera_source = camera_source
                if track_id is not None:
                    att.track_reference = str(track_id)
                if evidence_reference:
                    att.evidence_reference = evidence_reference
                att.last_updated_at = now

            # Sync DemoSessionParticipantRow
            part = session.scalar(
                select(DemoSessionParticipantRow).where(
                    DemoSessionParticipantRow.group_session_id == sess_uuid,
                    DemoSessionParticipantRow.student_id == att.student_id,
                )
            )
            if part:
                part.attendance_status = att.attendance_status
                if is_conflict:
                    part.individual_monitoring_status = "UNDER_REVIEW"
                else:
                    part.individual_monitoring_status = "VERIFIED"
                    if part.join_time is None:
                        part.join_time = att.first_verified_at

            session.flush()
            return att.to_pydantic()

    def get_session_attendance_summary(
        self,
        institution_id: UUID,
        session_identifier: str | UUID,
    ) -> SessionAttendanceSummary:
        """Retrieves session-specific attendance summary and student roster records (NP-FEATURE-21)."""
        sess_str = str(session_identifier).strip()
        parsed_id = _parse_uuid(sess_str)
        with self.db_manager.session_scope() as session:
            self.reconcile_expired_assignments(session, institution_id)
            gs_conds = [DemoGroupSessionRow.session_code == sess_str]
            if parsed_id:
                gs_conds.append(DemoGroupSessionRow.id == parsed_id)
            gs = session.scalar(
                select(DemoGroupSessionRow).where(
                    DemoGroupSessionRow.institution_id == institution_id,
                    or_(*gs_conds),
                )
            )
            if not gs:
                raise ApiError("SESSION_NOT_FOUND", f"Group session '{sess_str}' was not found.", 404)

            # Check if attendance rows exist; if not (e.g. created prior to feature), backfill from participants
            existing_att = session.scalars(
                select(ExamSessionAttendanceRow).where(ExamSessionAttendanceRow.session_id == gs.id)
            ).all()

            if not existing_att:
                parts = session.scalars(
                    select(DemoSessionParticipantRow).where(DemoSessionParticipantRow.group_session_id == gs.id)
                ).all()
                now = datetime.now(UTC)
                for p in parts:
                    status = "NOT_STARTED"
                    if gs.status in ("LIVE", "IN_PROGRESS"):
                        status = "PRESENT" if p.attendance_status in ("PRESENT", "ATTENDED") else "PENDING_VERIFICATION"
                    elif gs.status == "COMPLETED":
                        status = "PRESENT" if p.attendance_status in ("PRESENT", "ATTENDED") else "ABSENT"
                    elif gs.status == "CANCELLED":
                        status = "NOT_APPLICABLE"

                    new_row = ExamSessionAttendanceRow(
                        attendance_id=uuid4(),
                        institution_id=institution_id,
                        session_id=gs.id,
                        student_id=p.student_id,
                        university_student_uuid=str(p.student_id),
                        canonical_roll_number=p.student_number,
                        attendance_status=status,
                        verification_method="INITIAL_BACKFILL" if status == "PRESENT" else None,
                        first_verified_at=_to_utc(p.join_time) if status == "PRESENT" else None,
                        last_verified_at=_to_utc(p.join_time) if status == "PRESENT" else None,
                        verification_observation_count=1 if status == "PRESENT" else 0,
                        last_updated_at=now,
                    )
                    session.add(new_row)
                session.flush()
                existing_att = session.scalars(
                    select(ExamSessionAttendanceRow).where(ExamSessionAttendanceRow.session_id == gs.id)
                ).all()

            # Join student names from DemoSessionParticipantRow or DemoStudentRow
            parts = session.scalars(
                select(DemoSessionParticipantRow).where(DemoSessionParticipantRow.group_session_id == gs.id)
            ).all()
            name_map = {p.student_id: p.student_name for p in parts}

            items: list[StudentAttendanceItem] = []
            for att in existing_att:
                stu_name = name_map.get(att.student_id)
                if not stu_name:
                    stu = session.scalar(select(DemoStudentRow).where(DemoStudentRow.id == att.student_id))
                    stu_name = stu.full_name if stu else att.canonical_roll_number

                items.append(
                    StudentAttendanceItem(
                        attendance_id=att.attendance_id,
                        student_id=att.student_id,
                        student_name=stu_name,
                        canonical_roll_number=att.canonical_roll_number,
                        university_student_uuid=att.university_student_uuid,
                        attendance_status=att.attendance_status,
                        verification_method=att.verification_method,
                        first_verified_at=_to_utc(att.first_verified_at),
                        last_verified_at=_to_utc(att.last_verified_at),
                        verification_confidence=att.verification_confidence,
                        verification_observation_count=att.verification_observation_count,
                        camera_source=att.camera_source,
                        track_reference=att.track_reference,
                        evidence_reference=att.evidence_reference,
                        manually_reviewed_by=att.manually_reviewed_by,
                        manual_review_reason=att.manual_review_reason,
                        last_updated_at=_to_utc(att.last_updated_at) or datetime.now(UTC),
                    )
                )

            # Sort by roll number
            items.sort(key=lambda x: x.canonical_roll_number)

            total_registered = len(items)
            present_cnt = sum(1 for x in items if x.attendance_status == "PRESENT")
            absent_cnt = sum(1 for x in items if x.attendance_status == "ABSENT")
            pending_cnt = sum(1 for x in items if x.attendance_status == "PENDING_VERIFICATION")
            review_cnt = sum(1 for x in items if x.attendance_status == "REVIEW_REQUIRED")
            not_started_cnt = sum(1 for x in items if x.attendance_status == "NOT_STARTED")
            na_cnt = sum(1 for x in items if x.attendance_status == "NOT_APPLICABLE")

            att_pct = 0.0
            if total_registered > 0 and gs.status in ("LIVE", "COMPLETED"):
                att_pct = round((present_cnt / total_registered) * 100.0, 1)

            return SessionAttendanceSummary(
                session_id=gs.id,
                session_code=gs.session_code,
                exam_title=gs.exam_title or gs.title,
                course_code=gs.course_code or "CS101",
                scheduled_start=_to_utc(gs.scheduled_start),
                scheduled_end=_to_utc(gs.scheduled_end),
                session_status=gs.status,
                invigilator_name=gs.primary_invigilator_name,
                batch="SP23",
                program="BCS",
                section="C",
                total_registered=total_registered,
                present_count=present_cnt,
                absent_count=absent_cnt,
                pending_count=pending_cnt,
                review_required_count=review_cnt,
                not_started_count=not_started_cnt,
                not_applicable_count=na_cnt,
                attendance_percentage=att_pct,
                records=items,
            )

    def manual_review_attendance(
        self,
        institution_id: UUID,
        session_identifier: str | UUID,
        student_id: UUID,
        new_status: str,
        reason: str,
        reviewer_id: UUID | None,
        reviewer_email: str | None,
        reviewer_role: str,
    ) -> SessionAttendanceSummary:
        """Authorized manual review and override of student session attendance (NP-FEATURE-21)."""
        sess_str = str(session_identifier).strip()
        parsed_id = _parse_uuid(sess_str)
        role_lower = (reviewer_role or "").lower()
        if role_lower not in {"university_admin", "exam_admin", "admin", "superadmin", "invigilator"}:
            raise ApiError("ACCESS_DENIED", "Unauthorized role for manual attendance override.", 403)

        if new_status not in ("PRESENT", "ABSENT", "REVIEW_REQUIRED"):
            raise ApiError(
                "INVALID_ATTENDANCE_STATUS",
                f"Status '{new_status}' is invalid. Allowed: PRESENT, ABSENT, REVIEW_REQUIRED.",
                400,
            )

        if not reason or len(reason.strip()) < 3:
            raise ApiError(
                "REASON_REQUIRED",
                "Explicit audit reason (minimum 3 characters) is required for manual attendance override.",
                400,
            )

        now = datetime.now(UTC)

        with self.db_manager.session_scope() as session:
            self.reconcile_expired_assignments(session, institution_id)
            gs_conds = [DemoGroupSessionRow.session_code == sess_str]
            if parsed_id:
                gs_conds.append(DemoGroupSessionRow.id == parsed_id)
            gs = session.scalar(
                select(DemoGroupSessionRow).where(
                    DemoGroupSessionRow.institution_id == institution_id,
                    or_(*gs_conds),
                )
            )
            if not gs:
                raise ApiError("SESSION_NOT_FOUND", f"Group session '{sess_str}' was not found.", 404)

            # Check invigilator authorization
            is_admin = role_lower in {"university_admin", "exam_admin", "admin", "superadmin"}
            if not is_admin:
                parsed_user_id = _parse_uuid(reviewer_id)
                cred_conds = [func.lower(InvigilatorCredentialRow.email) == (reviewer_email or "").lower().strip()]
                if parsed_user_id:
                    cred_conds.append(InvigilatorCredentialRow.id == parsed_user_id)
                    cred_conds.append(InvigilatorCredentialRow.invigilator_id == parsed_user_id)
                invig_cred = session.scalar(
                    select(InvigilatorCredentialRow).where(
                        InvigilatorCredentialRow.institution_id == institution_id,
                        or_(*cred_conds),
                    )
                )
                target_ids = []
                if invig_cred:
                    target_ids.append(invig_cred.id)
                    if invig_cred.invigilator_id:
                        target_ids.append(invig_cred.invigilator_id)
                demo_invig = session.scalar(
                    select(DemoInvigilatorRow).where(
                        DemoInvigilatorRow.institution_id == institution_id,
                        or_(
                            func.lower(DemoInvigilatorRow.email) == (reviewer_email or "").lower().strip(),
                            func.cast(DemoInvigilatorRow.id, String) == str(reviewer_id),
                        ),
                    )
                )
                if demo_invig and demo_invig.id not in target_ids:
                    target_ids.append(demo_invig.id)
                elif parsed_user_id and not target_ids:
                    target_ids.append(parsed_user_id)

                if gs.primary_invigilator_id not in target_ids:
                    raise ApiError(
                        "ACCESS_DENIED",
                        f"Forbidden: You are not the assigned invigilator for examination session '{sess_str}'.",
                        403,
                    )

            # Find attendance record
            att = session.scalar(
                select(ExamSessionAttendanceRow).where(
                    ExamSessionAttendanceRow.session_id == gs.id,
                    ExamSessionAttendanceRow.student_id == student_id,
                )
            )
            if not att:
                raise ApiError(
                    "STUDENT_NOT_ENROLLED",
                    f"Student '{student_id}' is not enrolled in session '{gs.session_code}'.",
                    404,
                )

            old_status = att.attendance_status
            att.attendance_status = new_status
            att.verification_method = "MANUAL_PROCTOR_OVERRIDE"
            att.manually_reviewed_by = reviewer_email or str(reviewer_id)
            att.manual_review_reason = reason.strip()
            if new_status == "PRESENT" and att.first_verified_at is None:
                att.first_verified_at = now
            att.last_updated_at = now

            # Sync participant row
            part = session.scalar(
                select(DemoSessionParticipantRow).where(
                    DemoSessionParticipantRow.group_session_id == gs.id,
                    DemoSessionParticipantRow.student_id == student_id,
                )
            )
            if part:
                part.attendance_status = new_status
                if new_status == "PRESENT" and part.join_time is None:
                    part.join_time = att.first_verified_at

            _record_session_lifecycle_event(
                session=session,
                institution_id=institution_id,
                group_session_id=gs.id,
                event_type="ATTENDANCE_MANUALLY_OVERRIDDEN",
                actor_id=_parse_uuid(reviewer_id),
                actor_role=role_lower,
                actor_email=reviewer_email,
                previous_values={"student_id": str(student_id), "attendance_status": old_status},
                new_values={"student_id": str(student_id), "attendance_status": new_status},
                reason=reason.strip(),
                created_at=now,
            )

            logger.info(
                "AUDIT SUCCESS [ATTENDANCE_OVERRIDE]: Student %s attendance in session %s changed %s -> %s by %s (reason: %s)",
                att.canonical_roll_number,
                gs.session_code,
                old_status,
                new_status,
                reviewer_email or reviewer_id,
                reason,
            )
            synced_gs_id = gs.id

        self._sync_session_rag_safe(institution_id, synced_gs_id)
        return self.get_session_attendance_summary(institution_id, sess_str)

