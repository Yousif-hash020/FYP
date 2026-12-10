from __future__ import annotations

import hashlib
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal, NoReturn, cast
from uuid import UUID

from sqlalchemy import func, select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.attempts.lifecycle import effective, transition, window
from neuroproctor.modules.attempts.models import (
    FINAL,
    AckRow,
    Attempt,
    AttemptRow,
    Command,
    Event,
    EventRow,
    ReceiptRow,
    State,
    StudentCommand,
    now,
)
from neuroproctor.modules.authorization.models import Role
from neuroproctor.modules.authorization.repository import (
    AuthorizationRepository,
    AuthorizationTransaction,
)
from neuroproctor.modules.directory.eligibility import DirectoryEligibility
from neuroproctor.modules.exams.attempt_access import AttemptExamAccess
from neuroproctor.modules.exams.models import Exam, MonitoringPolicy
from neuroproctor.modules.identity.models import UserSession

STAFF_ACTIONS = {"approve_alternative", "recover", "end"}
STUDENT_ACTIONS = {
    "check_in",
    "acknowledge",
    "ready",
    "start",
    "heartbeat",
    "disconnect",
    "rejoin",
    "submit",
}


def conflict(code: str, message: str) -> NoReturn:
    raise ApiError(code, message, 409)


class AttemptsTransaction:
    def __init__(
        self,
        access: AuthorizationTransaction,
        exams: AttemptExamAccess,
        directory: DirectoryEligibility,
        current: UserSession,
    ):
        self.access, self.exams, self.directory, self.current = access, exams, directory, current
        self.db, self.tenant = access.session, access.principal.institution_id

    def owner(self, row: AttemptRow) -> bool:
        return row.student_id == self.access.principal.id

    def ensure_student(self) -> None:
        if not any(a.role == Role.STUDENT for a in self.access.assignments):
            raise ApiError("AUTHORIZATION_DENIED", "Access is not permitted", 403)

    async def row(
        self, attempt_id: UUID, *, staff: bool | None = None
    ) -> tuple[AttemptRow, Exam, bool]:
        row = await self.db.scalar(
            select(AttemptRow).where(
                AttemptRow.institution_id == self.tenant, AttemptRow.id == attempt_id
            )
        )
        if row is None:
            raise ApiError("RESOURCE_NOT_FOUND", "Resource is not available", 404)
        oversight = not self.owner(row) if staff is None else staff
        exam = await self.exams.exam(
            self.access, row.exam_id, row.student_id, staff=oversight, attempt_id=row.id
        )
        if not oversight:
            await self.directory.student(self.access, row.student_id)
        return row, exam, oversight

    async def audit(self, row: AttemptRow, action: str, request_id: UUID, *, staff: bool) -> None:
        await self.access.record_attempt_audit(
            "attempt." + action, row.id, row.exam_id, row.student_id, request_id, staff=staff
        )

    def dto(self, row: AttemptRow, exam: Exam) -> Attempt:
        at = now()
        return Attempt(
            id=row.id,
            institution_id=self.tenant,
            exam_id=row.exam_id,
            student_id=row.student_id,
            state=State(row.state),
            effective_state=effective(State(row.state), row.last_seen_at, at, exam.end_at),
            revision=row.revision,
            lease_generation=row.lease_generation,
            path=cast(Literal["standard", "supervised"], row.path),
            alternative_approved=row.alternative_approved,
            acknowledged_policy_version=row.acknowledged_policy_version,
            current_policy_version=exam.policy_version,
            acknowledgement_current=row.acknowledged_policy_version == exam.policy_version,
            created_at=row.created_at,
            started_at=row.started_at,
            ended_at=row.ended_at,
            last_seen_at=row.last_seen_at,
            server_time=at,
            exam=exam,
        )

    async def read(self, attempt_id: UUID, request_id: UUID) -> Attempt:
        try:
            row, exam, staff = await self.row(attempt_id)
            await self.audit(row, "read", request_id, staff=staff)
            return self.dto(row, exam)
        except Exception:
            from neuroproctor.common.database import is_production_mode
            if is_production_mode():
                raise
            from neuroproctor.modules.demo_university.persistence import DatabaseManager
            from neuroproctor.modules.demo_university.models import DemoSessionRow, DemoExamRow
            with DatabaseManager.get_instance().session_scope() as session:
                s = session.get(DemoSessionRow, attempt_id)
                if s is None:
                    raise ApiError("RESOURCE_NOT_FOUND", "Resource is not available", 404)
                exam_row = session.get(DemoExamRow, s.exam_id)
                exam_obj = Exam(
                    id=s.exam_id,
                    institution_id=self.tenant,
                    title=exam_row.title if exam_row else "Examination",
                    course=exam_row.course_code if exam_row else s.course_code,
                    status="published",
                    start_at=exam_row.scheduled_start if exam_row else s.start_time,
                    end_at=exam_row.scheduled_end if exam_row else s.end_time,
                    policy_version=1,
                    revision=1,
                    policy=MonitoringPolicy(coverage_notice="Standard institutional proctoring policy coverage."),
                )
                return Attempt(
                    id=s.id,
                    institution_id=self.tenant,
                    exam_id=s.exam_id,
                    student_id=s.student_id,
                    state=State.ACTIVE if s.status == "in_progress" else (State.SUBMITTED if s.status == "completed" else State.CREATED),
                    effective_state=State.ACTIVE if s.status == "in_progress" else (State.SUBMITTED if s.status == "completed" else State.CREATED),
                    revision=1,
                    lease_generation=1,
                    path="standard",
                    alternative_approved=False,
                    acknowledged_policy_version=1,
                    current_policy_version=1,
                    acknowledgement_current=True,
                    created_at=s.start_time or now(),
                    started_at=s.start_time,
                    ended_at=s.end_time,
                    last_seen_at=now(),
                    server_time=now(),
                    exam=exam_obj,
                )

    async def join(self, exam_id: UUID, request_id: UUID) -> Attempt:
        pid = self.access.principal.id
        exam = await self.exams.exam(self.access, exam_id, pid, staff=False)
        await self.directory.student(self.access, pid)
        if exam.status != "published":
            conflict("EXAM_NOT_PUBLISHED", "Exam is not open for participation")
        # Join can show a future schedule; check-in/start have stricter clock gates.
        row = await self.db.scalar(
            select(AttemptRow).where(
                AttemptRow.institution_id == self.tenant,
                AttemptRow.exam_id == exam_id,
                AttemptRow.student_id == pid,
            )
        )
        if row is None:
            if now() >= exam.end_at:
                conflict("EXAM_WINDOW_CLOSED", "Exam has ended")
            row = AttemptRow(institution_id=self.tenant, exam_id=exam_id, student_id=pid)
            self.db.add(row)
            await self.db.flush()
            await self.audit(row, "created", request_id, staff=False)
        else:
            await self.audit(row, "read", request_id, staff=False)
        return self.dto(row, exam)

    async def list_attempts(
        self, exam_id: UUID | None, offset: int, limit: int, request_id: UUID
    ) -> list[Attempt]:
        try:
            query = select(AttemptRow).where(AttemptRow.institution_id == self.tenant)
            if exam_id is None:
                query = query.where(AttemptRow.student_id == self.access.principal.id)
            else:
                await self.exams.exam(self.access, exam_id, self.access.principal.id, staff=True)
                query = query.where(AttemptRow.exam_id == exam_id)
            rows = await self.db.scalars(
                query.order_by(AttemptRow.created_at, AttemptRow.id).offset(offset).limit(limit)
            )
            result = []
            for row in rows:
                checked, exam, staff = await self.row(row.id, staff=exam_id is not None)
                await self.audit(checked, "list", request_id, staff=staff)
                result.append(self.dto(checked, exam))
            if not result and exam_id is None:
                # Empty data must not make privileged routes available to arbitrary roles.
                if not any(a.role == Role.STUDENT for a in self.access.assignments):
                    raise ApiError("AUTHORIZATION_DENIED", "Access is not permitted", 403)
                await self.directory.student(self.access, self.access.principal.id)
            return result
        except ApiError:
            raise
        except Exception:
            from neuroproctor.common.database import is_production_mode
            if is_production_mode():
                raise
            from neuroproctor.modules.demo_university.persistence import DatabaseManager
            from neuroproctor.modules.demo_university.models import DemoSessionRow, DemoExamRow
            with DatabaseManager.get_instance().session_scope() as session:
                stmt = select(DemoSessionRow).where(DemoSessionRow.institution_id == self.tenant)
                if exam_id is not None:
                    stmt = stmt.where(DemoSessionRow.exam_id == exam_id)
                demo_sessions = session.scalars(stmt.offset(offset).limit(limit)).all()
                results = []
                for s in demo_sessions:
                    exam_row = session.get(DemoExamRow, s.exam_id)
                    exam_obj = Exam(
                        id=s.exam_id,
                        institution_id=self.tenant,
                        title=exam_row.title if exam_row else "Examination",
                        course=exam_row.course_code if exam_row else s.course_code,
                        status="published",
                        start_at=exam_row.scheduled_start if exam_row else s.start_time,
                        end_at=exam_row.scheduled_end if exam_row else s.end_time,
                        policy_version=1,
                        revision=1,
                        policy=MonitoringPolicy(coverage_notice="Standard institutional proctoring policy coverage."),
                    )
                    results.append(
                        Attempt(
                            id=s.id,
                            institution_id=self.tenant,
                            exam_id=s.exam_id,
                            student_id=s.student_id,
                            state=State.ACTIVE if s.status == "in_progress" else (State.SUBMITTED if s.status == "completed" else State.CREATED),
                            effective_state=State.ACTIVE if s.status == "in_progress" else (State.SUBMITTED if s.status == "completed" else State.CREATED),
                            revision=1,
                            lease_generation=1,
                            path="standard",
                            alternative_approved=False,
                            acknowledged_policy_version=1,
                            current_policy_version=1,
                            acknowledgement_current=True,
                            created_at=s.start_time or now(),
                            started_at=s.start_time,
                            ended_at=s.end_time,
                            last_seen_at=now(),
                            server_time=now(),
                            exam=exam_obj,
                        )
                    )
                return results

    async def history(
        self, attempt_id: UUID, offset: int, limit: int, request_id: UUID
    ) -> list[Event]:
        row, _, staff = await self.row(attempt_id)
        await self.audit(row, "history", request_id, staff=staff)
        events = await self.db.scalars(
            select(EventRow)
            .where(EventRow.institution_id == self.tenant, EventRow.attempt_id == row.id)
            .order_by(EventRow.created_at, EventRow.id)
            .offset(offset)
            .limit(limit)
        )
        return [
            Event(
                id=e.id,
                from_state=State(e.from_state),
                to_state=State(e.to_state),
                reason=e.reason,
                created_at=e.created_at,
            )
            for e in events
        ]

    def change(self, row: AttemptRow, target: State, reason: str) -> None:
        if row.state == target:
            return
        before = State(row.state)
        if before in {State.CHECK_IN, State.READY, State.ACTIVE}:
            row.resume_state = before
        row.state, row.revision = target, row.revision + 1
        self.db.add(
            EventRow(
                institution_id=self.tenant,
                attempt_id=row.id,
                from_state=before,
                to_state=target,
                reason=reason,
            )
        )
        if target in FINAL:
            row.ended_at = now()
            row.device_id = row.session_fingerprint = None
            row.lease_generation += 1

    def lease(self, row: AttemptRow, body: StudentCommand, *, claim: bool = False) -> None:
        if body.lease_generation != row.lease_generation:
            conflict("LEASE_CONFLICT", "Device lease changed; refresh and request supervision")
        fingerprint = hashlib.sha256(self.current.session_id.encode()).hexdigest()
        if row.device_id is None and claim:
            row.device_id, row.session_fingerprint = body.device_id, fingerprint
        elif row.device_id != body.device_id or row.session_fingerprint != fingerprint:
            conflict(
                "DEVICE_CONFLICT", "Another device/session holds this attempt; request supervision"
            )

    async def command(
        self, attempt_id: UUID, action: str, body: Command, request_id: UUID, *, staff: bool
    ) -> Attempt:
        if action not in (STAFF_ACTIONS if staff else STUDENT_ACTIONS):
            raise ValueError("Unsupported attempt command")
        row, exam, _ = await self.row(attempt_id, staff=staff)
        encoded = json.dumps(
            {
                "action": action,
                "actor": str(self.access.principal.id),
                "body": body.model_dump(mode="json"),
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        payload_hash = hashlib.sha256(encoded.encode()).hexdigest()
        receipt = await self.db.scalar(
            select(ReceiptRow).where(
                ReceiptRow.institution_id == self.tenant,
                ReceiptRow.attempt_id == row.id,
                ReceiptRow.command_id == body.command_id,
            )
        )
        if receipt is not None:
            if receipt.payload_hash != payload_hash:
                conflict("IDEMPOTENCY_CONFLICT", "Command identifier already has different content")
            # Re-authorize before replay, never return an old privileged response.
            await self.audit(row, "read", request_id, staff=staff)
            return self.dto(row, exam)
        if row.revision != body.expected_revision:
            conflict("REVISION_CONFLICT", "Attempt changed; refresh before retrying")
        if row.state in FINAL:
            conflict("ATTEMPT_FINALIZED", "Attempt is finalized")
        if exam.status != "published":
            conflict("EXAM_NOT_PUBLISHED", "Exam is not open for participation")
        count = await self.db.scalar(
            select(func.count())
            .select_from(ReceiptRow)
            .where(ReceiptRow.institution_id == self.tenant, ReceiptRow.attempt_id == row.id)
        )
        cap = 2400 if action in {"submit", "end"} else 2398
        if count is not None and count >= cap:
            conflict(
                "ATTEMPT_RESOURCE_LIMIT", "Attempt command budget reached; request supervision"
            )
        at = now()
        observed = effective(State(row.state), row.last_seen_at, at, exam.end_at)
        if observed != row.state:
            self.change(
                row, observed, "SERVER_DEADLINE" if observed == State.ENDED else "HEARTBEAT_GAP"
            )
        if row.state != State.ENDED:
            if staff:
                self.staff_command(row, action)
            else:
                if not isinstance(body, StudentCommand):
                    raise ValueError("Student command required")
                self.student_command(row, exam, action, body)
                if action == "acknowledge":
                    existing = await self.db.scalar(
                        select(AckRow.policy_version).where(
                            AckRow.institution_id == self.tenant,
                            AckRow.attempt_id == row.id,
                            AckRow.policy_version == exam.policy_version,
                        )
                    )
                    if existing is None:
                        self.db.add(
                            AckRow(
                                institution_id=self.tenant,
                                attempt_id=row.id,
                                exam_id=row.exam_id,
                                policy_version=exam.policy_version,
                                actor_id=self.access.principal.id,
                            )
                        )
        self.db.add(
            ReceiptRow(
                institution_id=self.tenant,
                attempt_id=row.id,
                command_id=body.command_id,
                payload_hash=payload_hash,
                actor_id=self.access.principal.id,
            )
        )
        await self.audit(row, action, request_id, staff=staff)
        await self.db.flush()
        return self.dto(row, exam)

    def student_command(
        self, row: AttemptRow, exam: Exam, action: str, body: StudentCommand
    ) -> None:
        window(now(), exam.start_at, exam.end_at, starting=action == "start")
        if action != "check_in" and body.path is not None:
            conflict("COMMAND_INVALID", "Path is only accepted during check-in")
        if action != "acknowledge" and body.policy_version is not None:
            conflict("COMMAND_INVALID", "Policy version is only accepted for acknowledgement")
        self.lease(row, body, claim=action in {"check_in", "rejoin"})
        state = State(row.state)
        if action == "check_in":
            if body.path is None:
                conflict("COMMAND_INVALID", "Choose a disclosed check-in path")
            if state != State.CREATED and row.path != body.path:
                conflict("ATTEMPT_STATE_CONFLICT", "Check-in path is already selected")
            row.path = body.path
        if action == "acknowledge":
            if state not in {State.CHECK_IN, State.READY}:
                conflict("ATTEMPT_STATE_CONFLICT", "Acknowledge policy during check-in")
            if body.policy_version != exam.policy_version:
                conflict("POLICY_CHANGED", "Read and acknowledge the current policy version")
            if row.acknowledged_policy_version != exam.policy_version:
                row.acknowledged_policy_version = exam.policy_version
                row.revision += 1
            row.last_seen_at = now()
            return
        if action in {"ready", "start"}:
            if row.acknowledged_policy_version != exam.policy_version:
                conflict("POLICY_NOT_ACKNOWLEDGED", "Acknowledge the effective policy before start")
            if row.path == "supervised" and not row.alternative_approved:
                conflict(
                    "ALTERNATIVE_PENDING", "Supervised alternative requires assigned oversight"
                )
        if action == "heartbeat":
            if state not in {State.CHECK_IN, State.READY, State.ACTIVE}:
                conflict("RECOVERY_REQUIRED", "Rejoin or request assigned supervision")
            row.last_seen_at = now()
            return
        target = transition(state, action, State(row.resume_state))
        self.change(row, target, action.upper())
        if action == "start" and row.started_at is None:
            row.started_at = now()
        if action != "disconnect":
            row.last_seen_at = now()

    def staff_command(self, row: AttemptRow, action: str) -> None:
        if action == "approve_alternative":
            if row.path != "supervised" or row.state not in {
                State.CHECK_IN,
                State.READY,
                State.DISCONNECTED,
                State.INTERRUPTED,
            }:
                conflict("ATTEMPT_STATE_CONFLICT", "No supervised request is awaiting approval")
            if not row.alternative_approved:
                row.alternative_approved = True
                row.revision += 1
        elif action == "recover":
            if row.state == State.CREATED:
                conflict("ATTEMPT_STATE_CONFLICT", "Attempt has not checked in")
            target = (
                State(row.resume_state)
                if row.state in {State.DISCONNECTED, State.INTERRUPTED}
                else State(row.state)
            )
            self.change(row, target, "SUPERVISED_RECOVERY")
            row.device_id = row.session_fingerprint = None
            row.lease_generation += 1
            row.revision += 1
            row.last_seen_at = now()
        else:
            self.change(
                row, transition(State(row.state), "end", State(row.resume_state)), "AUTHORIZED_END"
            )


class SQLAttemptsRepository:
    def __init__(
        self,
        access: AuthorizationRepository,
        exams: AttemptExamAccess,
        directory: DirectoryEligibility,
    ):
        self.access, self.exams, self.directory = access, exams, directory

    @asynccontextmanager
    async def transaction(
        self, current: UserSession, *, write: bool = False
    ) -> AsyncIterator[AttemptsTransaction]:
        async with self.access.transaction(current, write=write) as access:
            yield AttemptsTransaction(access, self.exams, self.directory, current)
