"""Three focused PostgreSQL/API cases; metadata only, never biometric acceptance."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker

from integration_tests.test_attempts_database import act, join, published
from integration_tests.test_attempts_database import request as attempt_request
from integration_tests.test_authorization_database import Stack, stack
from integration_tests.test_enrollment_database import biometric_choice, publish
from integration_tests.test_enrollment_database import request as enrollment_request
from integration_tests.test_exams_database import request as exam_request
from integration_tests.test_exams_database import revision
from neuroproctor.main import create_app
from neuroproctor.modules.attempts.models import AttemptRow
from neuroproctor.modules.authorization.repository import SQLAuthorizationRepository
from neuroproctor.modules.exams.models import ExamRow
from neuroproctor.modules.verification.models import CheckRow, ReceiptRow, ScheduleRow

TABLES = (ScheduleRow, ReceiptRow, CheckRow)


async def request(
    s: Stack,
    label: str | None,
    attempt_id: object,
    body: dict[str, object] | None = None,
    *,
    csrf: bool = True,
    origin: str = "http://localhost:5173",
    client: httpx.AsyncClient | None = None,
) -> httpx.Response:
    headers: dict[str, str] = {}
    if label is not None:
        current = s.sessions[label]
        headers = {"Cookie": f"np_session={current.session_id}", "Origin": origin}
        if csrf:
            headers["X-CSRF-Token"] = current.csrf_token
    suffix = "/commands" if body is not None else ""
    return await (client or s.client).request(
        "POST" if body is not None else "GET",
        f"/api/v1/verification/attempts/{attempt_id}{suffix}",
        json=body,
        headers=headers,
    )


def command(revision: int, action: str, **extra: object) -> dict[str, object]:
    return {
        "command_id": str(uuid4()),
        "expected_revision": revision,
        "action": action,
        **extra,
    }


def honest(response: httpx.Response) -> dict[str, Any]:
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    assert body["status"] == "NOT_ANALYZED"
    assert body["capture_available"] is False
    assert body["automatic_action"] == "NONE"
    checks = body["recent_checks"]
    assert isinstance(checks, list) and len(checks) <= 5
    assert all(check["status"] == "NOT_ANALYZED" for check in checks)
    for forbidden in ("embedding", "similarity_score", "match_score", "ciphertext", "nonce"):
        assert forbidden not in response.text
    return body


async def counts(s: Stack) -> tuple[int, ...]:
    async with s.admin.connect() as db:
        return tuple(
            [
                int(
                    await db.scalar(
                        select(func.count())
                        .select_from(table)
                        .where(table.institution_id == s.tenant)
                    )
                    or 0
                )
                for table in TABLES
            ]
        )


async def configured(
    s: Stack, *, supervised: bool = False
) -> tuple[dict[str, object], dict[str, object], UUID]:
    exam = await published(s, open_now=False)
    assert isinstance(exam["policy"], dict)
    policy = dict(exam["policy"])
    policy["live_requests_allowed"] = True
    policy["verification"] = {
        "enabled": True,
        "notice_text": "Synthetic verification notice; assisted checks remain available.",
        "basis_sha256": "a" * 64,
        "approved_until": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
        "cadence_seconds": 30,
        "cooldown_seconds": 1,
        "max_attempts": 3,
        "request_ttl_seconds": 30,
    }
    updated = await exam_request(
        s, "exam_admin", "PUT", f"/{exam['id']}/policy", {"policy": policy, **revision(exam)}
    )
    assert updated.status_code == 200, updated.text
    exam = dict(updated.json())
    async with async_sessionmaker(s.admin)() as db, db.begin():
        row = await db.get(ExamRow, UUID(str(exam["id"])))
        assert row is not None
        # Only the disposable operator fixture moves the approved future schedule;
        # the public API still freezes policies after the real start.
        row.start_at = datetime.now(UTC) - timedelta(minutes=1)
        row.end_at = row.start_at + timedelta(hours=1)
    attempt, device = await join(s, exam), uuid4()
    attempt = await act(
        s, attempt, device, "check_in", path="supervised" if supervised else "standard"
    )
    attempt = await act(s, attempt, device, "acknowledge", policy_version=exam["policy_version"])
    if not supervised:
        attempt = await act(s, attempt, device, "ready")
        attempt = await act(s, attempt, device, "start")
    return exam, attempt, device


async def enrollment_consent(s: Stack) -> int:
    policy = await publish(s)
    response = await enrollment_request(
        s, "student", "POST", "/choices", biometric_choice(policy, 0)
    )
    assert response.status_code == 200, response.text
    assert response.json()["eligibility"]["reason"] == "MODEL_NOT_CONFIGURED"
    return int(response.json()["revision"])


def revision_number(view: dict[str, object], key: str = "revision") -> int:
    value = view[key]
    assert isinstance(value, int) and not isinstance(value, bool)
    return value


def biometric(view: dict[str, object]) -> dict[str, object]:
    policy = view["policy"]
    assert isinstance(policy, dict)
    return command(
        revision_number(view),
        "CHOOSE_BIOMETRIC",
        policy_version=policy["version"],
        notice_sha256=policy["notice_sha256"],
    )


def check(view: dict[str, object], attempt: dict[str, object], device: UUID) -> dict[str, object]:
    return command(
        revision_number(view),
        "CHECK",
        device_id=str(device),
        lease_generation=attempt["lease_generation"],
    )


def test_verification_guards_bind_owner_tenant_notice_acknowledgement_and_device() -> None:
    async def scenario() -> None:
        async with stack() as s:
            _, attempt, device = await configured(s)
            aid = attempt["id"]
            initial = honest(await request(s, "student", aid))
            assert initial["attempt_id"] == aid and initial["revision"] == 0
            assert initial["choice"] is None and initial["dispatch_count"] == 0
            assert await counts(s) == (0, 0, 0)
            for label in (
                None,
                "unprovisioned",
                "other_student",
                "foreign_admin",
                "invigilator",
                "exam_admin",
            ):
                denied = await request(s, label, aid)
                expected = 401 if label is None else 404 if label == "foreign_admin" else 403
                assert denied.status_code == expected, denied.text
                denied_write = await request(s, label, aid, command(0, "DECLINE"))
                assert denied_write.status_code == denied.status_code, denied_write.text
            for options, code in (
                ({"csrf": False}, "CSRF_INVALID"),
                ({"origin": "https://synthetic-untrusted.invalid"}, "ORIGIN_DENIED"),
            ):
                response = await request(s, "student", aid, command(0, "DECLINE"), **options)
                assert response.status_code == 403 and response.json()["code"] == code
            for invalid in (
                {**command(0, "DECLINE"), "student_id": str(s.ids["other_student"])},
                {**command(0, "DECLINE"), "values": [0.25] * 16},
                {**command(0, "DECLINE"), "match_score": 1.0},
                command(0, "MATCHED"),
                command(0, "CHOOSE_BIOMETRIC"),
                command(0, "CHECK"),
                {**command(0, "DECLINE"), "expected_revision": "0"},
            ):
                rejected = await request(s, "student", aid, invalid)
                assert rejected.status_code == 422, rejected.text
            current = biometric(initial)
            for stale in (
                {**current, "policy_version": revision_number(current, "policy_version") + 1},
                {**current, "notice_sha256": "b" * 64},
                {**current, "expected_revision": 1},
            ):
                rejected = await request(s, "student", aid, stale)
                assert rejected.status_code == 409, rejected.text
            assert await counts(s) == (0, 0, 0)
            await enrollment_consent(s)
            chosen = honest(await request(s, "student", aid, current))
            baseline = await counts(s)
            for body in (
                check(chosen, attempt, uuid4()),
                {
                    **check(chosen, attempt, device),
                    "lease_generation": revision_number(attempt, "lease_generation") + 1,
                },
            ):
                rejected = await request(s, "student", aid, body)
                assert rejected.status_code == 409, rejected.text
                assert await counts(s) == baseline
            async with async_sessionmaker(s.admin)() as db, db.begin():
                row = await db.get(AttemptRow, UUID(str(aid)))
                assert row is not None
                row.acknowledged_policy_version = None
            rejected = await request(s, "student", aid, check(chosen, attempt, device))
            assert rejected.status_code == 409, rejected.text
            assert await counts(s) == baseline

    asyncio.run(scenario())


def test_verification_choices_dispatch_receipts_restart_replay_and_session_revocation() -> None:
    async def scenario() -> None:
        async with stack() as s:
            _, attempt, device = await configured(s)
            aid = attempt["id"]
            await enrollment_consent(s)
            initial = honest(await request(s, "student", aid))
            choice = biometric(initial)
            chosen = honest(await request(s, "student", aid, choice))
            replay = honest(await request(s, "student", aid, choice))
            assert replay["revision"] == chosen["revision"] and replay["choice"] == "BIOMETRIC"
            dispatched_body = check(chosen, attempt, device)
            dispatched = honest(await request(s, "student", aid, dispatched_body))
            assert dispatched["reason"] == "MODEL_NOT_CONFIGURED"
            assert dispatched["dispatch_count"] == 1 and len(dispatched["recent_checks"]) == 1
            baseline = await counts(s)
            retried = honest(await request(s, "student", aid, dispatched_body))
            assert retried == dispatched and await counts(s) == baseline
            conflicting = await request(
                s, "student", aid, {**dispatched_body, "device_id": str(uuid4())}
            )
            assert conflicting.status_code == 409 and await counts(s) == baseline

            staff = await attempt_request(
                s,
                "invigilator",
                "POST",
                f"/{aid}/live-requests",
                {
                    "command_id": str(uuid4()),
                    "kind": "reverification",
                    "message": "Synthetic request: arrange a supervised identity check.",
                },
            )
            assert staff.status_code == 200, staff.text
            await asyncio.sleep(1.05)
            dispatched = honest(
                await request(s, "student", aid, check(dispatched, attempt, device))
            )
            assert dispatched["dispatch_count"] == 2
            assert dispatched["recent_checks"][0]["kind"] == "STAFF_REQUEST"
            acknowledged = await attempt_request(
                s, "student", "POST", f"/{aid}/live-requests/{staff.json()['id']}/acknowledge", {}
            )
            assert acknowledged.status_code == 200, acknowledged.text
            assert acknowledged.json()["identity_verification"] == "NOT_PERFORMED"
            attempt = await act(s, attempt, device, "disconnect")
            attempt = await act(s, attempt, device, "rejoin")
            await asyncio.sleep(1.05)
            dispatched = honest(
                await request(s, "student", aid, check(dispatched, attempt, device))
            )
            assert dispatched["dispatch_count"] == 3
            assert dispatched["recent_checks"][0]["kind"] == "RECONNECT"
            # An ACTIVE rejoin retry has no immutable reconnect event.
            attempt = await act(s, attempt, device, "rejoin")
            dispatched = honest(
                await request(s, "student", aid, check(dispatched, attempt, device))
            )
            assert dispatched["dispatch_count"] == 3

            # Reconstruct the application/repositories over the same PostgreSQL rows.
            restarted = create_app(
                s.app.state.settings,
                identity_service=s.app.state.identity_service,
                authorization_repository=SQLAuthorizationRepository(s.runtime),
            )
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=restarted, raise_app_exceptions=False),
                base_url="http://localhost:5173",
            ) as client:
                persisted = honest(await request(s, "student", aid, client=client))
                assert persisted["revision"] == dispatched["revision"]
                assert persisted["dispatch_count"] == 3
                assert persisted["recent_checks"] == dispatched["recent_checks"]
            declined = honest(
                await request(s, "student", aid, command(int(dispatched["revision"]), "DECLINE"))
            )
            assert declined["choice"] == "DECLINED"
            blocked = honest(await request(s, "student", aid, check(declined, attempt, device)))
            assert blocked["dispatch_count"] == 3 and blocked["reason"] != "MODEL_NOT_CONFIGURED"
            assisted = honest(
                await request(
                    s, "student", aid, command(int(blocked["revision"]), "CHOOSE_ASSISTED")
                )
            )
            assert assisted["choice"] == "ASSISTED" and assisted["dispatch_count"] == 3
            assert (await counts(s))[2] == 3
            before_revocation = await counts(s)
            await s.store.delete_session(s.sessions["student"].session_id)
            expired = await request(
                s, "student", aid, command(int(assisted["revision"]), "WITHDRAW")
            )
            assert expired.status_code == 401
            assert await counts(s) == before_revocation

        async with stack() as s:
            _, attempt, device = await configured(s, supervised=True)
            initial = honest(await request(s, "student", attempt["id"]))
            assisted = honest(
                await request(
                    s,
                    "student",
                    attempt["id"],
                    command(int(initial["revision"]), "CHOOSE_ASSISTED"),
                )
            )
            assert assisted["choice"] == "ASSISTED" and assisted["dispatch_count"] == 0
            blocked = honest(
                await request(s, "student", attempt["id"], check(assisted, attempt, device))
            )
            assert blocked["dispatch_count"] == 0 and blocked["recent_checks"] == []
            assert blocked["reason"] != "MODEL_NOT_CONFIGURED"

    asyncio.run(scenario())


def test_verification_forced_rls_immutable_history_concurrency_audit_and_revocation() -> None:
    async def scenario() -> None:
        async with stack() as s:
            exam, attempt, device = await configured(s)
            aid = attempt["id"]
            consent_revision = await enrollment_consent(s)
            initial = honest(await request(s, "student", aid))
            chosen = honest(await request(s, "student", aid, biometric(initial)))
            dispatched = honest(await request(s, "student", aid, check(chosen, attempt, device)))
            assert dispatched["dispatch_count"] == 1
            async with s.admin.connect() as db:
                security = (
                    await db.execute(
                        text(
                            "SELECT relrowsecurity,relforcerowsecurity FROM pg_class "
                            "WHERE relname IN ('verification_schedules','verification_receipts',"
                            "'verification_checks')"
                        )
                    )
                ).all()
                assert len(security) == 3 and all(
                    enabled and forced for enabled, forced in security
                )
            for tenant, expected in (
                (None, (0, 0, 0)),
                (s.tenant, await counts(s)),
                (s.foreign_tenant, (0, 0, 0)),
                (None, (0, 0, 0)),
            ):
                async with s.runtime.begin() as db:
                    if tenant is not None:
                        await db.execute(
                            text("SELECT set_config('np.institution_id',:tenant,true)"),
                            {"tenant": str(tenant)},
                        )
                    observed = tuple(
                        [
                            int(await db.scalar(select(func.count()).select_from(table)) or 0)
                            for table in TABLES
                        ]
                    )
                    assert observed == expected
            with pytest.raises(SQLAlchemyError):
                async with s.admin.begin() as db:
                    await db.execute(
                        text(
                            "INSERT INTO verification_schedules SELECT (jsonb_populate_record("
                            "NULL::verification_schedules,to_jsonb(original) || "
                            "jsonb_build_object('institution_id',CAST(:tenant AS text)))).* "
                            "FROM verification_schedules original "
                            "WHERE institution_id=:owner AND attempt_id=:attempt"
                        ),
                        {
                            "tenant": str(s.foreign_tenant),
                            "owner": s.tenant,
                            "attempt": UUID(str(aid)),
                        },
                    )
            for statement in (
                "UPDATE verification_receipts SET payload_sha256=repeat('b',64) "
                "WHERE institution_id=:tenant",
                "UPDATE verification_checks SET reason='MODEL_RUNTIME_UNAVAILABLE' "
                "WHERE institution_id=:tenant",
                "UPDATE authz_audit SET action='verification.tampered' "
                "WHERE institution_id=:tenant AND action LIKE 'verification.%'",
            ):
                with pytest.raises(SQLAlchemyError):
                    async with s.admin.begin() as db:
                        await db.execute(text(statement), {"tenant": s.tenant})
            before = await counts(s)
            one, two = await asyncio.gather(
                *[
                    request(s, "student", aid, command(int(dispatched["revision"]), action))
                    for action in ("DECLINE", "CHOOSE_ASSISTED")
                ]
            )
            assert sorted((one.status_code, two.status_code)) == [200, 409]
            current = honest(one if one.status_code == 200 else two)
            assert current["revision"] == int(dispatched["revision"]) + 1
            assert await counts(s) == (before[0], before[1] + 1, before[2])
            async with s.admin.begin() as db:
                await db.execute(text("REVOKE INSERT ON authz_audit FROM neuroproctor_app"))
            try:
                failed = await request(
                    s, "student", aid, command(int(current["revision"]), "WITHDRAW")
                )
                assert failed.status_code == 503, failed.text
            finally:
                async with s.admin.begin() as db:
                    await db.execute(text("GRANT INSERT ON authz_audit TO neuroproctor_app"))
            after_failure = honest(await request(s, "student", aid))
            assert after_failure["revision"] == current["revision"]
            assert after_failure["choice"] == current["choice"]
            assert await counts(s) == (before[0], before[1] + 1, before[2])
            renewed = honest(await request(s, "student", aid, biometric(after_failure)))
            withdrawn = await enrollment_request(
                s,
                "student",
                "POST",
                "/withdraw",
                {"command_id": str(uuid4()), "expected_revision": consent_revision},
            )
            assert withdrawn.status_code == 200, withdrawn.text
            blocked = honest(await request(s, "student", aid, check(renewed, attempt, device)))
            assert blocked["dispatch_count"] == 1 and blocked["reason"] != "MODEL_NOT_CONFIGURED"
            assert isinstance(exam["policy"], dict)
            disabled_policy = dict(exam["policy"])
            disabled_settings = dict(disabled_policy["verification"])
            disabled_settings["enabled"] = False
            disabled_policy["verification"] = disabled_settings
            disabled = await exam_request(
                s,
                "exam_admin",
                "PUT",
                f"/{exam['id']}/policy",
                {"policy": disabled_policy, **revision(exam)},
            )
            assert disabled.status_code == 409 and disabled.json()["code"] == "POLICY_FROZEN"
            closed = await exam_request(
                s, "exam_admin", "POST", f"/{exam['id']}/close", revision(exam)
            )
            assert closed.status_code == 200, closed.text
            changed = honest(await request(s, "student", aid))
            assert changed["reason"] == "ATTEMPT_NOT_ACTIVE"
            assert changed["dispatch_count"] == 1
            rejected = await request(s, "student", aid, check(changed, attempt, device))
            assert rejected.status_code == 409, rejected.text
            assert (await counts(s))[2] == 1
            final_withdraw = honest(
                await request(s, "student", aid, command(int(changed["revision"]), "WITHDRAW"))
            )
            assert final_withdraw["choice"] == "DECLINED" and final_withdraw["withdrawn_at"]
            assert final_withdraw["dispatch_count"] == 1

    asyncio.run(scenario())
