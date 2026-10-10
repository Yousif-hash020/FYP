from __future__ import annotations

import asyncio
import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker

from integration_tests.test_authorization_database import Stack, stack
from integration_tests.test_directory_database import seed_profiles
from integration_tests.test_exams_database import create, member, revision
from integration_tests.test_exams_database import request as exam_request
from neuroproctor.modules.attempts.models import AckRow, AttemptRow, EventRow, ReceiptRow
from neuroproctor.modules.authorization.models import AssignmentRow, AuditRow, PrincipalRow
from neuroproctor.modules.exams.models import EnrollmentRow, ExamRow


async def request(
    s: Stack,
    label: str | None,
    method: str,
    path: str,
    body: dict[str, object] | None = None,
    *,
    csrf: bool = True,
    origin: str = "http://localhost:5173",
) -> httpx.Response:
    headers = {}
    if label:
        current = s.sessions[label]
        headers = {"Cookie": f"np_session={current.session_id}", "Origin": origin}
        if csrf:
            headers["X-CSRF-Token"] = current.csrf_token
    return await s.client.request(method, "/api/v1/attempts" + path, json=body, headers=headers)


async def published(s: Stack, *, open_now: bool = True) -> dict[str, object]:
    await seed_profiles(s)
    exam = await create(s)
    exam = await member(s, exam, "student")
    exam = await member(s, exam, "invigilator", invigilator=True)
    response = await exam_request(s, "exam_admin", "POST", f"/{exam['id']}/publish", revision(exam))
    assert response.status_code == 200, response.text
    exam = dict(response.json())
    if open_now:
        async with async_sessionmaker(s.admin)() as db, db.begin():
            row = await db.get(ExamRow, UUID(str(exam["id"])))
            assert row is not None
            # Synthetic operator fixture moves the approved future schedule into the
            # current window; it is not a public schedule bypass or fake server clock.
            row.start_at = datetime.now(UTC) - timedelta(minutes=1)
            row.end_at = row.start_at + timedelta(hours=1)
    return exam


async def join(s: Stack, exam: dict[str, object]) -> dict[str, object]:
    result = await request(s, "student", "POST", f"/exams/{exam['id']}/join", {})
    assert result.status_code == 200, result.text
    return dict(result.json())


def command(attempt: dict[str, object], device: UUID, **extra: object) -> dict[str, object]:
    return {
        "command_id": str(uuid4()),
        "expected_revision": attempt["revision"],
        "device_id": str(device),
        "lease_generation": attempt["lease_generation"],
        **extra,
    }


async def act(
    s: Stack, attempt: dict[str, object], device: UUID, action: str, **extra: object
) -> dict[str, object]:
    result = await request(
        s,
        "student",
        "POST",
        f"/{attempt['id']}/student-actions/{action}",
        command(attempt, device, **extra),
    )
    assert result.status_code == 200, result.text
    return dict(result.json())


async def active(s: Stack) -> tuple[dict[str, object], dict[str, object], UUID]:
    exam = await published(s)
    attempt, device = await join(s, exam), uuid4()
    attempt = await act(s, attempt, device, "check_in", path="standard")
    attempt = await act(s, attempt, device, "acknowledge", policy_version=1)
    attempt = await act(s, attempt, device, "ready")
    attempt = await act(s, attempt, device, "start")
    return exam, attempt, device


@pytest.mark.parametrize(
    "label", [None, "unprovisioned", "other_student", "invigilator", "reviewer"]
)
def test_attempt_sensitive_routes_deny_unassigned_current_roles(label: str | None) -> None:
    async def scenario() -> None:
        async with stack() as s:
            _, attempt, device = await active(s)
            # Remove the invigilator's explicit exam scope/assignment authority for
            # this negative; institution role alone must never grant oversight.
            if label == "invigilator":
                async with async_sessionmaker(s.admin)() as db, db.begin():
                    await db.execute(
                        text(
                            "UPDATE authz_assignments SET revoked=true WHERE "
                            "principal_id=:pid AND scope_type='exam'"
                        ),
                        {"pid": s.ids[label]},
                    )
            endpoints: list[tuple[str, str, dict[str, object] | None]] = [
                ("GET", f"/{attempt['id']}", None),
                ("GET", f"/{attempt['id']}/history", None),
            ]
            for action in (
                "check_in",
                "acknowledge",
                "ready",
                "start",
                "heartbeat",
                "disconnect",
                "rejoin",
                "submit",
            ):
                endpoints.append(
                    ("POST", f"/{attempt['id']}/student-actions/{action}", command(attempt, device))
                )
            for action in ("approve_alternative", "recover", "end"):
                endpoints.append(
                    (
                        "POST",
                        f"/{attempt['id']}/staff-actions/{action}",
                        {"command_id": str(uuid4()), "expected_revision": attempt["revision"]},
                    )
                )
            for method, path, body in endpoints:
                response = await request(s, label, method, path, body)
                assert response.status_code == (401 if label is None else 403), response.text

    asyncio.run(scenario())


def test_lifecycle_replay_same_attempt_rejoin_and_immutable_ack_audit() -> None:
    async def scenario() -> None:
        async with stack() as s:
            exam = await published(s)
            first, second = await asyncio.gather(join(s, exam), join(s, exam))
            assert first["id"] == second["id"] and first["state"] == "CREATED"
            device = uuid4()
            attempt = await act(s, first, device, "check_in", path="standard")
            denied = await request(
                s,
                "student",
                "POST",
                f"/{attempt['id']}/student-actions/start",
                command(attempt, device),
            )
            assert denied.status_code == 409
            attempt = await act(s, attempt, device, "acknowledge", policy_version=1)
            attempt = await act(s, attempt, device, "ready")
            body = command(attempt, device)
            one, two = await asyncio.gather(
                *[
                    request(s, "student", "POST", f"/{attempt['id']}/student-actions/start", body)
                    for _ in range(2)
                ]
            )
            assert one.status_code == two.status_code == 200
            assert one.json()["started_at"] == two.json()["started_at"]
            attempt = dict(two.json())
            changed = await request(
                s,
                "student",
                "POST",
                f"/{attempt['id']}/student-actions/start",
                {**body, "device_id": str(uuid4())},
            )
            assert changed.status_code == 409 and changed.json()["code"] == "IDEMPOTENCY_CONFLICT"
            attempt = await act(s, attempt, device, "disconnect")
            assert attempt["state"] == "DISCONNECTED"
            attempt = await act(s, attempt, device, "rejoin")
            assert attempt["state"] == "ACTIVE" and attempt["id"] == first["id"]
            attempt = await act(s, attempt, device, "submit")
            assert attempt["state"] == "SUBMITTED" and attempt["coverage"] == "NOT_ANALYZED"
            assert attempt["identity_verification"] == "NOT_IMPLEMENTED"
            async with async_sessionmaker(s.admin)() as db:
                assert (
                    await db.scalar(
                        select(func.count())
                        .select_from(AttemptRow)
                        .where(AttemptRow.institution_id == s.tenant)
                    )
                    == 1
                )
                assert (
                    await db.scalar(
                        select(func.count())
                        .select_from(AckRow)
                        .where(AckRow.institution_id == s.tenant)
                    )
                    == 1
                )
                events = list(
                    await db.scalars(
                        select(EventRow.to_state)
                        .where(EventRow.institution_id == s.tenant)
                        .order_by(EventRow.created_at)
                    )
                )
                assert events == [
                    "CHECK_IN",
                    "READY",
                    "ACTIVE",
                    "DISCONNECTED",
                    "ACTIVE",
                    "SUBMITTED",
                ]
                assert (
                    await db.scalar(
                        select(func.count())
                        .select_from(AuditRow)
                        .where(
                            AuditRow.institution_id == s.tenant, AuditRow.action == "attempt.start"
                        )
                    )
                    == 1
                )

    asyncio.run(scenario())


def test_supervised_alternative_current_assignment_and_device_recovery() -> None:
    async def scenario() -> None:
        async with stack() as s:
            exam = await published(s)
            attempt, device = await join(s, exam), uuid4()
            attempt = await act(s, attempt, device, "check_in", path="supervised")
            attempt = await act(s, attempt, device, "acknowledge", policy_version=1)
            blocked = await request(
                s,
                "student",
                "POST",
                f"/{attempt['id']}/student-actions/ready",
                command(attempt, device),
            )
            assert blocked.status_code == 409 and blocked.json()["code"] == "ALTERNATIVE_PENDING"
            result = await request(
                s,
                "invigilator",
                "POST",
                f"/{attempt['id']}/staff-actions/approve_alternative",
                {"command_id": str(uuid4()), "expected_revision": attempt["revision"]},
            )
            assert result.status_code == 200
            attempt = await act(s, dict(result.json()), device, "ready")
            attempt = await act(s, attempt, device, "start")
            other_device = uuid4()
            blocked = await request(
                s,
                "student",
                "POST",
                f"/{attempt['id']}/student-actions/rejoin",
                command(attempt, other_device),
            )
            assert blocked.status_code == 409 and blocked.json()["code"] == "DEVICE_CONFLICT"
            old_generation = int(str(attempt["lease_generation"]))
            result = await request(
                s,
                "invigilator",
                "POST",
                f"/{attempt['id']}/staff-actions/recover",
                {"command_id": str(uuid4()), "expected_revision": attempt["revision"]},
            )
            assert result.status_code == 200, result.text
            attempt = dict(result.json())
            assert attempt["lease_generation"] == old_generation + 1
            blocked = await request(
                s,
                "student",
                "POST",
                f"/{attempt['id']}/student-actions/rejoin",
                {**command(attempt, device), "lease_generation": old_generation},
            )
            assert blocked.status_code == 409 and blocked.json()["code"] == "LEASE_CONFLICT"
            attempt = await act(s, attempt, other_device, "rejoin")
            assert attempt["state"] == "ACTIVE"
            async with async_sessionmaker(s.admin)() as db, db.begin():
                assignment = await db.get(AssignmentRow, s.roles["invigilator"])
                assert assignment is not None
                assignment.revoked = True
                await db.execute(
                    text("UPDATE authz_assignments SET revoked=true WHERE principal_id=:pid"),
                    {"pid": s.ids["invigilator"]},
                )
            denied = await request(s, "invigilator", "GET", f"/{attempt['id']}")
            assert denied.status_code == 403

    asyncio.run(scenario())


def test_current_policy_change_readiness_server_clock_and_expiry() -> None:
    async def scenario() -> None:
        async with stack() as s:
            exam = await published(s, open_now=False)
            # Place check-in 10 minutes before start using actual UTC, not client time.
            async with async_sessionmaker(s.admin)() as db, db.begin():
                row = await db.get(ExamRow, UUID(str(exam["id"])))
                assert row is not None
                row.start_at = datetime.now(UTC) + timedelta(minutes=10)
                row.end_at = row.start_at + timedelta(hours=1)
            attempt, device = await join(s, exam), uuid4()
            attempt = await act(s, attempt, device, "check_in", path="standard")
            attempt = await act(s, attempt, device, "acknowledge", policy_version=1)
            attempt = await act(s, attempt, device, "ready")
            denied = await request(
                s,
                "student",
                "POST",
                f"/{attempt['id']}/student-actions/start",
                command(attempt, device),
            )
            assert denied.status_code == 409 and denied.json()["code"] == "EXAM_WINDOW_CLOSED"
            updated = await exam_request(
                s,
                "exam_admin",
                "PUT",
                f"/{exam['id']}/policy",
                {
                    "expected_revision": exam["revision"],
                    "policy": {"coverage_notice": "Synthetic changed policy"},
                },
            )
            assert updated.status_code == 200, updated.text
            read = await request(s, "student", "GET", f"/{attempt['id']}")
            attempt = dict(read.json())
            assert not attempt["acknowledgement_current"]
            denied = await request(
                s,
                "student",
                "POST",
                f"/{attempt['id']}/student-actions/ready",
                command(attempt, device),
            )
            assert denied.status_code == 409 and denied.json()["code"] == "POLICY_NOT_ACKNOWLEDGED"
            attempt = await act(s, attempt, device, "acknowledge", policy_version=2)
            async with async_sessionmaker(s.admin)() as db, db.begin():
                row = await db.get(ExamRow, UUID(str(exam["id"])))
                assert row is not None
                row.start_at = datetime.now(UTC) - timedelta(minutes=1)
                row.end_at = row.start_at + timedelta(hours=1)
            attempt = await act(s, attempt, device, "start")
            # Explicit fixture deadline advancement, no fake inference/results.
            async with async_sessionmaker(s.admin)() as db, db.begin():
                row = await db.get(ExamRow, UUID(str(exam["id"])))
                assert row is not None
                row.end_at = datetime.now(UTC) - timedelta(seconds=1)
                row.start_at = row.end_at - timedelta(hours=1)
            read = await request(s, "student", "GET", f"/{attempt['id']}")
            assert read.json()["effective_state"] == "ENDED" and read.json()["state"] == "ACTIVE"
            attempt = await act(s, attempt, device, "heartbeat")
            assert attempt["state"] == "ENDED" and attempt["ended_at"] is not None

    asyncio.run(scenario())


def test_timeout_unknown_interruption_not_submission_and_staff_restore() -> None:
    async def scenario() -> None:
        async with stack() as s:
            _, attempt, device = await active(s)
            async with async_sessionmaker(s.admin)() as db, db.begin():
                row = await db.get(AttemptRow, UUID(str(attempt["id"])))
                assert row is not None
                row.last_seen_at = datetime.now(UTC) - timedelta(seconds=65)
            read = await request(s, "student", "GET", f"/{attempt['id']}")
            assert read.json()["effective_state"] == "DISCONNECTED"
            attempt = await act(s, attempt, device, "rejoin")
            assert attempt["state"] == "ACTIVE"
            async with async_sessionmaker(s.admin)() as db, db.begin():
                row = await db.get(AttemptRow, UUID(str(attempt["id"])))
                assert row is not None
                row.last_seen_at = datetime.now(UTC) - timedelta(seconds=301)
            read = await request(s, "student", "GET", f"/{attempt['id']}")
            assert read.json()["effective_state"] == "INTERRUPTED"
            denied = await request(
                s,
                "student",
                "POST",
                f"/{attempt['id']}/student-actions/rejoin",
                command(attempt, device),
            )
            assert denied.status_code == 409
            response = await request(
                s,
                "invigilator",
                "POST",
                f"/{attempt['id']}/staff-actions/recover",
                {"command_id": str(uuid4()), "expected_revision": attempt["revision"]},
            )
            assert response.status_code == 200, response.text
            attempt = await act(s, dict(response.json()), device, "rejoin")
            assert attempt["state"] == "ACTIVE" and attempt["ended_at"] is None

    asyncio.run(scenario())


def test_strict_csrf_cross_tenant_and_audit_failure_atomicity() -> None:
    async def scenario() -> None:
        async with stack() as s:
            exam, attempt, device = await active(s)
            for bad in (
                {"student_id": str(s.ids["other_student"])},
                {"state": "ACTIVE"},
                {"server_time": "2030-01-01T00:00:00Z"},
            ):
                result = await request(
                    s,
                    "student",
                    "POST",
                    f"/{attempt['id']}/student-actions/heartbeat",
                    {**command(attempt, device), **bad},
                )
                assert result.status_code == 422
            assert (
                await request(
                    s,
                    "student",
                    "POST",
                    f"/exams/{exam['id']}/join",
                    {"student_id": str(s.ids["student"])},
                )
            ).status_code == 422
            for kwargs in ({"csrf": False}, {"origin": "https://untrusted.invalid"}):
                result = await request(
                    s,
                    "student",
                    "POST",
                    f"/{attempt['id']}/student-actions/submit",
                    command(attempt, device),
                    **kwargs,
                )
                assert result.status_code == 403
            assert (
                await request(s, "foreign_admin", "GET", f"/{attempt['id']}")
            ).status_code == 404
            assert (await request(s, "student", "GET", "?limit=101")).status_code == 422
            async with s.admin.begin() as connection:
                await connection.execute(text("REVOKE INSERT ON authz_audit FROM neuroproctor_app"))
            try:
                failed = await request(
                    s,
                    "student",
                    "POST",
                    f"/{attempt['id']}/student-actions/submit",
                    command(attempt, device),
                )
                assert failed.status_code == 503
                async with async_sessionmaker(s.admin)() as db:
                    row = await db.get(AttemptRow, UUID(str(attempt["id"])))
                    assert row is not None and row.state == "ACTIVE" and row.ended_at is None
                    assert (
                        await db.scalar(
                            select(func.count())
                            .select_from(EventRow)
                            .where(EventRow.attempt_id == row.id, EventRow.to_state == "SUBMITTED")
                        )
                        == 0
                    )
            finally:
                async with s.admin.begin() as connection:
                    await connection.execute(
                        text("GRANT INSERT ON authz_audit TO neuroproctor_app")
                    )

    asyncio.run(scenario())


def test_revoked_enrollment_student_role_and_status_deny_even_replay() -> None:
    async def scenario() -> None:
        async with stack() as s:
            _, attempt, device = await active(s)
            body = command(attempt, device)
            okay = await request(
                s, "student", "POST", f"/{attempt['id']}/student-actions/heartbeat", body
            )
            assert okay.status_code == 200
            async with async_sessionmaker(s.admin)() as db, db.begin():
                role = await db.get(AssignmentRow, s.roles["student"])
                assert role is not None
                role.revoked = True
            denied = await request(
                s, "student", "POST", f"/{attempt['id']}/student-actions/heartbeat", body
            )
            assert denied.status_code == 403
            async with async_sessionmaker(s.admin)() as db, db.begin():
                role = await db.get(AssignmentRow, s.roles["student"])
                assert role is not None
                role.revoked = False
                enrolled = await db.get(
                    EnrollmentRow, (s.tenant, UUID(str(attempt["exam_id"])), s.ids["student"])
                )
                assert enrolled is not None
                await db.delete(enrolled)
            assert (await request(s, "student", "GET", f"/{attempt['id']}")).status_code == 403
            async with async_sessionmaker(s.admin)() as db, db.begin():
                principal = await db.get(PrincipalRow, s.ids["student"])
                assert principal is not None
                principal.status = "disabled"
            assert (await request(s, "student", "GET", f"/{attempt['id']}")).status_code == 401

    asyncio.run(scenario())


def test_attempt_rls_append_only_final_state_runtime_grants_and_measured_reads() -> None:
    async def scenario() -> None:
        async with stack() as s:
            _, attempt, device = await active(s)
            durations: list[float] = []

            async def read() -> None:
                begin = time.perf_counter()
                result = await request(s, "student", "GET", f"/{attempt['id']}")
                assert result.status_code == 200
                durations.append((time.perf_counter() - begin) * 1000)

            for _ in range(10):
                await asyncio.gather(*[read() for _ in range(5)])
            values = sorted(durations)
            path = (
                Path(__file__).resolve().parents[3]
                / "artifacts/test-results/attempts-resilience.json"
            )
            path.write_text(
                json.dumps(
                    {
                        "timestamp": datetime.now(UTC).isoformat(),
                        "scope": "synthetic audited Attempts ASGI reads with real PostgreSQL",
                        "requests": 50,
                        "concurrency": 5,
                        "pool_connections": 2,
                        "failures": 0,
                        "p50_ms": round(values[24], 2),
                        "p95_ms": round(values[47], 2),
                        "network_latency_included": False,
                        "production_capacity_evaluated": False,
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            async with s.runtime.connect() as connection:
                assert await connection.scalar(text("SELECT count(*) FROM attempts_attempts")) == 0
                await connection.execute(
                    text("SELECT set_config('np.institution_id', :tenant, true)"),
                    {"tenant": str(s.tenant)},
                )
                assert await connection.scalar(text("SELECT count(*) FROM attempts_attempts")) == 1
                await connection.rollback()
                assert await connection.scalar(text("SELECT count(*) FROM attempts_attempts")) == 0
                await connection.rollback()
            attempt = await act(s, attempt, device, "submit")
            for statement in (
                "UPDATE attempts_events SET reason='forged'",
                "DELETE FROM attempts_acknowledgements",
                "UPDATE attempts_receipts SET payload_hash='forged'",
                "DELETE FROM attempts_attempts",
                "CREATE TABLE forbidden_attempt(id int)",
                "UPDATE attempts_attempts SET student_id=student_id",
                "UPDATE attempts_attempts SET state='ACTIVE'",
            ):
                async with s.runtime.begin() as connection:
                    await connection.execute(
                        text("SELECT set_config('np.institution_id', :tenant, true)"),
                        {"tenant": str(s.tenant)},
                    )
                    with pytest.raises(SQLAlchemyError):
                        await connection.execute(text(statement))
                    await connection.rollback()

    asyncio.run(scenario())


def test_same_device_uuid_new_session_denied_and_all_writes_csrf_origin_guarded() -> None:
    async def scenario() -> None:
        async with stack() as s:
            exam, attempt, device = await active(s)
            paths: list[tuple[str, dict[str, object]]] = [(f"/exams/{exam['id']}/join", {})]
            for action in (
                "check_in",
                "acknowledge",
                "ready",
                "start",
                "heartbeat",
                "disconnect",
                "rejoin",
                "submit",
            ):
                paths.append(
                    (f"/{attempt['id']}/student-actions/{action}", command(attempt, device))
                )
            for path, body in paths:
                for kwargs, code in (
                    ({"csrf": False}, "CSRF_INVALID"),
                    ({"origin": "https://untrusted.invalid"}, "ORIGIN_DENIED"),
                ):
                    denied = await request(s, "student", "POST", path, body, **kwargs)
                    assert denied.status_code == 403 and denied.json()["code"] == code
            for action in ("approve_alternative", "recover", "end"):
                for kwargs, code in (
                    ({"csrf": False}, "CSRF_INVALID"),
                    ({"origin": "https://untrusted.invalid"}, "ORIGIN_DENIED"),
                ):
                    denied = await request(
                        s,
                        "invigilator",
                        "POST",
                        f"/{attempt['id']}/staff-actions/{action}",
                        {"command_id": str(uuid4()), "expected_revision": attempt["revision"]},
                        **kwargs,
                    )
                    assert denied.status_code == 403 and denied.json()["code"] == code
            old = s.sessions["student"]
            replacement = old.model_copy(
                update={"session_id": uuid4().hex, "csrf_token": uuid4().hex}
            )
            await s.store.save_session(replacement, 3600)
            s.sessions["student"] = replacement
            result = await request(
                s,
                "student",
                "POST",
                f"/{attempt['id']}/student-actions/rejoin",
                command(attempt, device),
            )
            assert result.status_code == 409 and result.json()["code"] == "DEVICE_CONFLICT"
            assert replacement.session_id not in result.text and old.session_id not in result.text

    asyncio.run(scenario())


def test_bounded_receipts_reserve_finalization_and_heartbeat_rate_budget() -> None:
    async def scenario() -> None:
        async with stack() as s:
            _, attempt, device = await active(s)
            async with async_sessionmaker(s.admin)() as db, db.begin():
                aid = UUID(str(attempt["id"]))
                count = await db.scalar(
                    select(func.count()).select_from(ReceiptRow).where(ReceiptRow.attempt_id == aid)
                )
                assert count is not None
                db.add_all(
                    [
                        ReceiptRow(
                            institution_id=s.tenant,
                            attempt_id=aid,
                            command_id=uuid4(),
                            payload_hash="0" * 64,
                            actor_id=s.ids["student"],
                        )
                        for _ in range(2398 - count)
                    ]
                )
            denied = await request(
                s,
                "student",
                "POST",
                f"/{attempt['id']}/student-actions/heartbeat",
                command(attempt, device),
            )
            assert denied.status_code == 409 and denied.json()["code"] == "ATTEMPT_RESOURCE_LIMIT"
            attempt = await act(s, attempt, device, "submit")
            assert attempt["state"] == "SUBMITTED"
        async with stack() as s:
            _, attempt, device = await active(s)
            limited: httpx.Response | None = None
            for _ in range(31):
                response = await request(
                    s,
                    "student",
                    "POST",
                    f"/{attempt['id']}/student-actions/heartbeat",
                    command(attempt, device),
                )
                if response.status_code == 429:
                    limited = response
                    break
                assert response.status_code == 200, response.text
            assert limited is not None and limited.json()["code"] == "ACTION_RATE_LIMITED"

    asyncio.run(scenario())
