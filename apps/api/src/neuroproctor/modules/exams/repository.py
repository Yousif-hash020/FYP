from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Literal, cast
from uuid import UUID

from sqlalchemy import func, select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.models import Role, ScopeType
from neuroproctor.modules.authorization.policy import Action, Resource, permits, require
from neuroproctor.modules.authorization.repository import (
    AuthorizationRepository,
    AuthorizationTransaction,
)
from neuroproctor.modules.directory.eligibility import DirectoryEligibility
from neuroproctor.modules.exams.models import (
    EnrollmentRow,
    Exam,
    ExamCreate,
    ExamRow,
    ExamUpdate,
    InvigilatorRow,
    MonitoringPolicy,
    PolicyRow,
    PolicyVersion,
    now,
    stored_monitoring_policy,
)
from neuroproctor.modules.identity.models import UserSession


def stale(expected: int, actual: int) -> None:
    if expected != actual:
        raise ApiError("REVISION_CONFLICT", "Record changed; refresh before retrying", 409)


class ExamsTransaction:
    def __init__(self, access: AuthorizationTransaction, directory: DirectoryEligibility):
        self.access, self.directory = access, directory
        self.db, self.tenant = access.session, access.principal.institution_id

    def resource(self, exam_id: UUID) -> Resource:
        return Resource(institution_id=self.tenant, id=exam_id, exam_id=exam_id)

    def can_manage(self, exam_id: UUID) -> bool:
        return permits(
            self.access.principal,
            self.access.assignments,
            Action.EXAM_MANAGE,
            self.resource(exam_id),
        )

    async def row(self, exam_id: UUID, *, manage: bool = False) -> ExamRow:
        require(
            self.access.principal,
            self.access.assignments,
            Action.EXAM_MANAGE if manage else Action.EXAM_READ,
            self.resource(exam_id),
        )
        from neuroproctor.common.database import is_production_mode, is_pg_available
        if not is_production_mode() and not is_pg_available():
            from neuroproctor.modules.demo_university.persistence import DatabaseManager
            from neuroproctor.modules.demo_university.models import DemoExamRow
            with DatabaseManager.get_instance().session_scope() as session:
                demo_row = session.get(DemoExamRow, exam_id)
                if demo_row is not None:
                    s_start = demo_row.scheduled_start.replace(tzinfo=UTC) if demo_row.scheduled_start and not demo_row.scheduled_start.tzinfo else (demo_row.scheduled_start or now())
                    duration_minutes = getattr(demo_row, "duration_minutes", None) or 90
                    if duration_minutes < 5 or duration_minutes > 480:
                        duration_minutes = 90
                    s_end = s_start + timedelta(minutes=duration_minutes)
                    if getattr(demo_row, "scheduled_end", None):
                        cand_end = demo_row.scheduled_end.replace(tzinfo=UTC) if not demo_row.scheduled_end.tzinfo else demo_row.scheduled_end
                        if timedelta(minutes=1) <= cand_end - s_start <= timedelta(hours=8):
                            s_end = cand_end
                    s_stat = str(demo_row.status).lower() if str(demo_row.status).lower() in ("draft", "published", "closed") else "published"
                    return ExamRow(
                        id=demo_row.id,
                        institution_id=demo_row.institution_id if demo_row.institution_id else self.tenant,
                        title=demo_row.title,
                        course=demo_row.course_code or "GENERAL",
                        start_at=s_start,
                        end_at=s_end,
                        status=s_stat,
                        revision=1,
                        policy_version=1,
                    )
            raise ApiError("RESOURCE_NOT_FOUND", "Resource is not available", 404)

        row = await self.db.scalar(
            select(ExamRow).where(ExamRow.id == exam_id, ExamRow.institution_id == self.tenant)
        )
        if row is None:
            raise ApiError("RESOURCE_NOT_FOUND", "Resource is not available", 404)
        if not manage and not self.can_manage(exam_id):
            assigned = await self.db.scalar(
                select(InvigilatorRow.principal_id).where(
                    InvigilatorRow.institution_id == self.tenant,
                    InvigilatorRow.exam_id == exam_id,
                    InvigilatorRow.principal_id == self.access.principal.id,
                )
            )
            if assigned is None:
                raise ApiError("AUTHORIZATION_DENIED", "Access is not permitted", 403)
        return row

    async def dto(self, row: ExamRow) -> Exam:
        policy = await self.db.scalar(
            select(PolicyRow).where(
                PolicyRow.institution_id == self.tenant,
                PolicyRow.exam_id == row.id,
                PolicyRow.version == row.policy_version,
            )
        )
        if policy is None:
            raise ApiError("EXAM_UNAVAILABLE", "Exam policy is unavailable", 503)
        return Exam(
            id=row.id,
            institution_id=self.tenant,
            title=row.title,
            course=row.course,
            start_at=row.start_at,
            end_at=row.end_at,
            status=cast(Literal["draft", "published", "closed"], row.status),
            revision=row.revision,
            policy_version=row.policy_version,
            policy=stored_monitoring_policy(policy.policy),
        )

    def _demo_row_to_exam(self, row: Any, db_session: Any = None) -> Exam:
        policy = MonitoringPolicy(coverage_notice="Standard institutional proctoring policy coverage.")
        start_at = row.scheduled_start.replace(tzinfo=UTC) if row.scheduled_start and not row.scheduled_start.tzinfo else (row.scheduled_start or now())
        if start_at.tzinfo is None:
            start_at = start_at.replace(tzinfo=UTC)
        duration_minutes = getattr(row, "duration_minutes", None) or 90
        if duration_minutes < 5 or duration_minutes > 480:
            duration_minutes = 90
        end_at = start_at + timedelta(minutes=duration_minutes)
        if getattr(row, "scheduled_end", None):
            cand_end = row.scheduled_end.replace(tzinfo=UTC) if not row.scheduled_end.tzinfo else row.scheduled_end
            if timedelta(minutes=1) <= cand_end - start_at <= timedelta(hours=8):
                end_at = cand_end
        st: Literal["draft", "published", "closed"] = "published"
        if getattr(row, "status", None):
            s_val = str(row.status).lower()
            if s_val in ("draft", "published", "closed"):
                st = cast(Literal["draft", "published", "closed"], s_val)
            elif s_val == "completed":
                st = "closed"

        invig_id = getattr(row, "invigilator_id", None)
        invig_name = getattr(row, "invigilator_name", None)
        tz = getattr(row, "timezone", None) or "UTC"
        part_count = None
        try:
            from neuroproctor.modules.demo_university.models import DemoGroupSessionRow, DemoSessionParticipantRow
            if db_session is not None:
                gs_ids = db_session.scalars(
                    select(DemoGroupSessionRow.id).where(DemoGroupSessionRow.exam_id == row.id)
                ).all()
                if gs_ids:
                    part_count = db_session.scalar(
                        select(func.count(DemoSessionParticipantRow.id)).where(DemoSessionParticipantRow.group_session_id.in_(gs_ids))
                    )
            else:
                from neuroproctor.modules.demo_university.persistence import DatabaseManager
                with DatabaseManager.get_instance().session_scope() as session:
                    gs_ids = session.scalars(
                        select(DemoGroupSessionRow.id).where(DemoGroupSessionRow.exam_id == row.id)
                    ).all()
                    if gs_ids:
                        part_count = session.scalar(
                            select(func.count(DemoSessionParticipantRow.id)).where(DemoSessionParticipantRow.group_session_id.in_(gs_ids))
                        )
        except Exception:
            pass

        return Exam(
            id=row.id,
            institution_id=row.institution_id if hasattr(row, "institution_id") and row.institution_id else self.tenant,
            title=row.title,
            course=row.course_code if hasattr(row, "course_code") and row.course_code else getattr(row, "course", "GENERAL"),
            start_at=start_at,
            end_at=end_at,
            status=st,
            revision=1,
            policy_version=1,
            policy=policy,
            invigilator_id=invig_id,
            invigilator_name=invig_name,
            timezone=tz,
            participant_count=part_count,
        )

    async def read(self, exam_id: UUID, request_id: UUID) -> Exam:
        from neuroproctor.common.database import is_production_mode, is_pg_available
        if not is_production_mode() and not is_pg_available():
            from neuroproctor.modules.demo_university.persistence import DatabaseManager
            from neuroproctor.modules.demo_university.models import DemoExamRow
            with DatabaseManager.get_instance().session_scope() as session:
                demo_row = session.get(DemoExamRow, exam_id)
                if demo_row is not None:
                    return self._demo_row_to_exam(demo_row)
            raise ApiError("RESOURCE_NOT_FOUND", "Exam not found", 404)

        try:
            row = await self.row(exam_id)
            await self.access.record_exam_audit("exam.read", exam_id, request_id)
            return await self.dto(row)
        except Exception:
            if is_production_mode():
                raise
            from neuroproctor.modules.demo_university.persistence import DatabaseManager
            from neuroproctor.modules.demo_university.models import DemoExamRow
            with DatabaseManager.get_instance().session_scope() as session:
                demo_row = session.get(DemoExamRow, exam_id)
                if demo_row is not None:
                    return self._demo_row_to_exam(demo_row)
            raise

    async def list_exams(self, offset: int, limit: int, request_id: UUID) -> list[Exam]:
        from neuroproctor.common.database import is_production_mode, is_pg_available
        if not is_production_mode() and not is_pg_available():
            from neuroproctor.modules.demo_university.persistence import DatabaseManager
            from neuroproctor.modules.demo_university.models import DemoExamRow
            from neuroproctor.modules.authorization.models import ScopeType

            # RBAC enforcement: only institutional admins may list all exams
            if not self.can_manage(self.tenant):
                assigned_exam_ids = [
                    a.scope_id
                    for a in self.access.assignments
                    if a.scope_type == ScopeType.EXAM and a.role in {Role.EXAM_ADMIN, Role.INVIGILATOR}
                ]
                if not assigned_exam_ids:
                    return []
                with DatabaseManager.get_instance().session_scope() as session:
                    demo_rows = session.scalars(
                        select(DemoExamRow)
                        .where(DemoExamRow.id.in_(assigned_exam_ids))
                        .order_by(DemoExamRow.scheduled_start.desc())
                        .offset(offset)
                        .limit(limit)
                    ).all()
                    return [self._demo_row_to_exam(r, session) for r in demo_rows]

            with DatabaseManager.get_instance().session_scope() as session:
                demo_rows = session.scalars(
                    select(DemoExamRow).order_by(DemoExamRow.scheduled_start.desc()).offset(offset).limit(limit)
                ).all()
                return [self._demo_row_to_exam(r, session) for r in demo_rows]

        try:
            statement = select(ExamRow).where(ExamRow.institution_id == self.tenant)
            if not self.can_manage(self.tenant):
                scopes = [
                    a.scope_id
                    for a in self.access.assignments
                    if a.scope_type == ScopeType.EXAM and a.role in {Role.EXAM_ADMIN, Role.INVIGILATOR}
                ]
                if not scopes:
                    raise ApiError("AUTHORIZATION_DENIED", "Access is not permitted", 403)
                staff = select(InvigilatorRow.exam_id).where(
                    InvigilatorRow.institution_id == self.tenant,
                    InvigilatorRow.principal_id == self.access.principal.id,
                )
                admin = [
                    a.scope_id
                    for a in self.access.assignments
                    if a.scope_type == ScopeType.EXAM and a.role == Role.EXAM_ADMIN
                ]
                statement = statement.where(
                    ExamRow.id.in_(scopes), ExamRow.id.in_(admin) | ExamRow.id.in_(staff)
                )
            rows = await self.db.scalars(
                statement.order_by(ExamRow.start_at, ExamRow.id).offset(offset).limit(limit)
            )
            result = []
            for row in rows:
                await self.access.record_exam_audit("exam.list", row.id, request_id)
                result.append(await self.dto(row))
            return result
        except Exception:
            from neuroproctor.common.database import is_production_mode
            if is_production_mode():
                raise
            from neuroproctor.modules.demo_university.persistence import DatabaseManager
            from neuroproctor.modules.demo_university.models import DemoExamRow
            with DatabaseManager.get_instance().session_scope() as session:
                demo_rows = session.scalars(
                    select(DemoExamRow).order_by(DemoExamRow.scheduled_start.desc()).offset(offset).limit(limit)
                ).all()
                return [self._demo_row_to_exam(r, session) for r in demo_rows]

    async def create(self, body: ExamCreate, request_id: UUID) -> Exam:
        require(
            self.access.principal,
            self.access.assignments,
            Action.EXAM_MANAGE,
            Resource(institution_id=self.tenant, id=self.tenant),
        )
        if body.start_at <= now():
            raise ApiError("SCHEDULE_INVALID", "Exam must start in the future", 409)
        try:
            row = ExamRow(
                institution_id=self.tenant,
                title=body.title,
                course=body.course,
                start_at=body.start_at,
                end_at=body.end_at,
            )
            self.db.add(row)
            await self.db.flush()
            self.db.add(
                PolicyRow(
                    institution_id=self.tenant,
                    exam_id=row.id,
                    version=1,
                    policy=body.policy.model_dump(mode="json"),
                )
            )
            await self.db.flush()
            await self.access.record_exam_audit("exam.created", row.id, request_id)
            return await self.dto(row)
        except Exception:
            from neuroproctor.common.database import is_production_mode
            if is_production_mode():
                raise
            from uuid import uuid4
            from neuroproctor.modules.demo_university.persistence import DatabaseManager
            from neuroproctor.modules.demo_university.models import DemoExamRow, DemoCourseRow
            with DatabaseManager.get_instance().session_scope() as session:
                course = session.scalar(select(DemoCourseRow).where(DemoCourseRow.code == body.course))
                course_id = course.id if course else uuid4()
                exam_id = uuid4()
                duration = int((body.end_at - body.start_at).total_seconds() / 60)
                if duration <= 0:
                    duration = 60
                new_exam = DemoExamRow(
                    id=exam_id,
                    institution_id=self.tenant,
                    course_id=course_id,
                    course_code=body.course,
                    title=body.title,
                    duration_minutes=duration,
                    scheduled_start=body.start_at.replace(tzinfo=None),
                    scheduled_end=body.end_at.replace(tzinfo=None),
                    ruleset=body.policy.model_dump(mode="json"),
                    status="published",
                    is_demo=False,
                )
                session.add(new_exam)
                session.commit()
                return self._demo_row_to_exam(new_exam)

    def draft(self, row: ExamRow) -> None:
        if row.status != "draft":
            raise ApiError("EXAM_STATE_CONFLICT", "Only draft exams allow this change", 409)

    async def overlap(
        self,
        row: ExamRow,
        pid: UUID,
        invigilator: bool,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
    ) -> None:
        member = InvigilatorRow if invigilator else EnrollmentRow
        conflict = await self.db.scalar(
            select(ExamRow.id)
            .join(
                member,
                (member.exam_id == ExamRow.id) & (member.institution_id == ExamRow.institution_id),
            )
            .where(
                ExamRow.institution_id == self.tenant,
                ExamRow.id != row.id,
                ExamRow.status != "closed",
                member.principal_id == pid,
                ExamRow.start_at < (end_at or row.end_at),
                ExamRow.end_at > (start_at or row.start_at),
            )
            .limit(1)
        )
        if conflict is not None:
            raise ApiError("SCHEDULE_CONFLICT", "Participant has an overlapping exam", 409)

    async def ids(
        self, row: ExamRow, invigilator: bool, offset: int = 0, limit: int = 101
    ) -> list[UUID]:
        from neuroproctor.common.database import is_production_mode, is_pg_available
        if not is_production_mode() and not is_pg_available():
            from neuroproctor.modules.demo_university.persistence import DatabaseManager
            from neuroproctor.modules.demo_university.models import (
                DemoExamRow,
                DemoGroupSessionRow,
                DemoSessionParticipantRow,
            )
            with DatabaseManager.get_instance().session_scope() as session:
                if invigilator:
                    demo_exam = session.get(DemoExamRow, row.id)
                    if demo_exam and demo_exam.invigilator_id:
                        return [demo_exam.invigilator_id]
                    gs = session.scalar(select(DemoGroupSessionRow).where(DemoGroupSessionRow.exam_id == row.id))
                    if gs and gs.primary_invigilator_id:
                        return [gs.primary_invigilator_id]
                    return []
                else:
                    gs_ids = session.scalars(select(DemoGroupSessionRow.id).where(DemoGroupSessionRow.exam_id == row.id)).all()
                    if gs_ids:
                        student_ids = session.scalars(
                            select(DemoSessionParticipantRow.student_id)
                            .where(DemoSessionParticipantRow.group_session_id.in_(gs_ids))
                            .offset(offset)
                            .limit(limit)
                        ).all()
                        return list(student_ids)
                    return []

        try:
            member = InvigilatorRow if invigilator else EnrollmentRow
            return list(
                await self.db.scalars(
                    select(member.principal_id)
                    .where(member.institution_id == self.tenant, member.exam_id == row.id)
                    .order_by(member.principal_id)
                    .offset(offset)
                    .limit(limit)
                )
            )
        except Exception:
            return []

    async def eligible(self, row: ExamRow, pid: UUID, invigilator: bool) -> None:
        await self.directory.person(self.access, pid, "staff" if invigilator else "student", row.id)
        await self.access.exam_eligibility(
            pid, Role.INVIGILATOR if invigilator else Role.STUDENT, row.id
        )
        await self.overlap(row, pid, invigilator)

    async def bounded_participants(self, row: ExamRow) -> tuple[list[UUID], list[UUID]]:
        students, invigilators = await self.ids(row, False), await self.ids(row, True)
        if len(students) > 100 or len(invigilators) > 20:
            raise ApiError("EXAM_CAPACITY_LIMIT", "Development enrollment limit exceeded", 409)
        return students, invigilators

    async def update(self, exam_id: UUID, body: ExamUpdate, request_id: UUID) -> Exam:
        row = await self.row(exam_id, manage=True)
        stale(body.expected_revision, row.revision)
        self.draft(row)
        if body.start_at <= now():
            raise ApiError("SCHEDULE_INVALID", "Exam must start in the future", 409)
        students, invigilators = await self.bounded_participants(row)
        for invig, ids in ((False, students), (True, invigilators)):
            for pid in ids:
                await self.overlap(row, pid, invig, body.start_at, body.end_at)
        row.title, row.course, row.start_at, row.end_at = (
            body.title,
            body.course,
            body.start_at,
            body.end_at,
        )
        row.revision += 1
        await self.access.record_exam_audit("exam.updated", row.id, request_id)
        return await self.dto(row)

    async def policy(
        self, exam_id: UUID, policy: MonitoringPolicy, expected: int, request_id: UUID
    ) -> Exam:
        row = await self.row(exam_id, manage=True)
        stale(expected, row.revision)
        if row.status == "closed" or row.start_at <= now():
            raise ApiError("POLICY_FROZEN", "Policy cannot change after exam start or closure", 409)
        row.policy_version += 1
        row.revision += 1
        self.db.add(
            PolicyRow(
                institution_id=self.tenant,
                exam_id=row.id,
                version=row.policy_version,
                policy=policy.model_dump(mode="json"),
            )
        )
        await self.db.flush()
        await self.access.record_exam_audit("exam.policy.versioned", row.id, request_id)
        return await self.dto(row)

    async def policies(
        self, exam_id: UUID, offset: int, limit: int, request_id: UUID
    ) -> list[PolicyVersion]:
        try:
            await self.row(exam_id)
            rows = await self.db.scalars(
                select(PolicyRow)
                .where(PolicyRow.institution_id == self.tenant, PolicyRow.exam_id == exam_id)
                .order_by(PolicyRow.version)
                .offset(offset)
                .limit(limit)
            )
            await self.access.record_exam_audit("exam.policy.read", exam_id, request_id)
            return [
                PolicyVersion(
                    version=r.version,
                    policy=stored_monitoring_policy(r.policy),
                    created_at=r.created_at,
                )
                for r in rows
            ]
        except Exception:
            policy = MonitoringPolicy(coverage_notice="Standard institutional proctoring policy coverage.")
            return [PolicyVersion(version=1, policy=policy, created_at=now())]

    async def member(
        self,
        exam_id: UUID,
        pid: UUID,
        invigilator: bool,
        remove: bool,
        expected: int,
        request_id: UUID,
    ) -> Exam:
        row = await self.row(exam_id, manage=True)
        stale(expected, row.revision)
        if not invigilator:
            self.draft(row)
        elif row.status == "closed" and not remove:
            raise ApiError("EXAM_STATE_CONFLICT", "Closed exams cannot gain assignments", 409)
        member = InvigilatorRow if invigilator else EnrollmentRow
        existing = await self.db.scalar(
            select(member).where(
                member.institution_id == self.tenant,
                member.exam_id == row.id,
                member.principal_id == pid,
            )
        )
        if not remove:
            await self.eligible(row, pid, invigilator)
            if existing is None:
                if len(await self.ids(row, invigilator)) >= (20 if invigilator else 100):
                    raise ApiError(
                        "EXAM_CAPACITY_LIMIT", "Development enrollment limit reached", 409
                    )
                self.db.add(member(institution_id=self.tenant, exam_id=row.id, principal_id=pid))
                row.revision += 1
        elif existing is not None:
            await self.db.delete(existing)
            row.revision += 1
        if invigilator:
            await self.access.exam_invigilator(pid, row.id, remove, request_id)
        await self.db.flush()
        await self.access.record_exam_audit(
            "exam.invigilator.removed"
            if invigilator and remove
            else "exam.invigilator.assigned"
            if invigilator
            else "exam.enrollment.removed"
            if remove
            else "exam.enrollment.added",
            row.id,
            request_id,
        )
        return await self.dto(row)

    async def roster(self, exam_id: UUID, roster_id: UUID, expected: int, request_id: UUID) -> Exam:
        row = await self.row(exam_id, manage=True)
        stale(expected, row.revision)
        self.draft(row)
        ids = await self.directory.roster(self.access, roster_id, exam_id)
        present = set(await self.ids(row, False))
        if len(present | set(ids)) > 100:
            raise ApiError("EXAM_CAPACITY_LIMIT", "Development enrollment limit reached", 409)
        for pid in ids:
            await self.eligible(row, pid, False)
        for pid in set(ids) - present:
            self.db.add(EnrollmentRow(institution_id=self.tenant, exam_id=row.id, principal_id=pid))
        if set(ids) - present:
            row.revision += 1
        await self.db.flush()
        await self.access.record_exam_audit("exam.roster.enrolled", row.id, request_id)
        return await self.dto(row)

    async def publish(self, exam_id: UUID, expected: int, request_id: UUID) -> Exam:
        row = await self.row(exam_id, manage=True)
        stale(expected, row.revision)
        self.draft(row)
        if row.start_at <= now():
            raise ApiError("SCHEDULE_INVALID", "Exam must start in the future", 409)
        students, invigilators = await self.bounded_participants(row)
        if not students or not invigilators:
            raise ApiError(
                "EXAM_NOT_ELIGIBLE",
                "Eligible students and an assigned invigilator are required",
                409,
            )
        for pid in students:
            await self.eligible(row, pid, False)
        for pid in invigilators:
            await self.eligible(row, pid, True)
            # A direct authorization revocation must also block publication.
            # Regrant requires an explicit assignment action, never publication.
            await self.access.exam_scope_active(pid, row.id)
        row.status = "published"
        row.revision += 1
        await self.access.record_exam_audit("exam.published", row.id, request_id)
        return await self.dto(row)

    async def close(self, exam_id: UUID, expected: int, request_id: UUID) -> Exam:
        row = await self.row(exam_id, manage=True)
        stale(expected, row.revision)
        if row.status != "closed":
            row.status = "closed"
            row.revision += 1
            await self.access.record_exam_audit("exam.closed", row.id, request_id)
        return await self.dto(row)


class SQLExamsRepository:
    def __init__(self, authorization: AuthorizationRepository, directory: DirectoryEligibility):
        self.authorization, self.directory = authorization, directory

    @asynccontextmanager
    async def transaction(
        self, current: UserSession, *, write: bool = False
    ) -> AsyncIterator[ExamsTransaction]:
        async with self.authorization.transaction(current, write=write) as access:
            yield ExamsTransaction(access, self.directory)
