import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker

from integration_tests.test_attempts_database import act, active, join, request
from integration_tests.test_authorization_database import stack
from integration_tests.test_directory_database import seed_profiles
from integration_tests.test_exams_database import exam_body, member, revision
from integration_tests.test_exams_database import request as exam_request
from neuroproctor.modules.authorization.models import AssignmentRow
from neuroproctor.modules.exams.models import ExamRow


def test_disabled_policy_denies_live_request() -> None:
    async def scenario() -> None:
        async with stack() as s:
            _, attempt, _ = await active(s)
            result = await request(
                s,
                "invigilator",
                "POST",
                f"/{attempt['id']}/live-requests",
                {
                    "command_id": str(uuid4()),
                    "kind": "message",
                    "message": "Synthetic notice",
                },
            )
            assert result.status_code == 409
            assert result.json()["code"] == "LIVE_REQUEST_DISABLED"

    asyncio.run(scenario())


def test_assigned_live_request_owner_ack_idempotency_revocation_and_tenant_rls() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            body = exam_body()
            body["policy"] = {
                "coverage_notice": "Synthetic messages only",
                "live_requests_allowed": True,
            }
            created = await exam_request(s, "exam_admin", "POST", "", body)
            assert created.status_code == 201
            exam = dict(created.json())
            exam = await member(s, exam, "student")
            exam = await member(s, exam, "invigilator", invigilator=True)
            published = await exam_request(
                s, "exam_admin", "POST", f"/{exam['id']}/publish", revision(exam)
            )
            assert published.status_code == 200
            async with async_sessionmaker(s.admin)() as db, db.begin():
                row = await db.get(ExamRow, UUID(str(exam["id"])))
                assert row is not None
                row.start_at = datetime.now(UTC) - timedelta(minutes=1)
                row.end_at = row.start_at + timedelta(hours=1)
            attempt, device = await join(s, exam), uuid4()
            steps: list[tuple[str, dict[str, object]]] = [
                ("check_in", {"path": "standard"}),
                ("acknowledge", {"policy_version": 1}),
                ("ready", {}),
                ("start", {}),
            ]
            for action, extras in steps:
                attempt = await act(s, attempt, device, action, **extras)
            path = f"/{attempt['id']}/live-requests"
            payload: dict[str, object] = {
                "command_id": str(uuid4()),
                "kind": "reverification",
                "message": "Please request supervised review.",
            }
            for label in (None, "student", "other_student", "exam_admin", "foreign_admin"):
                denied = await request(s, label, "POST", path, payload)
                assert denied.status_code in {401, 403, 404}
            assert (
                await request(s, "invigilator", "POST", path, payload, csrf=False)
            ).status_code == 403
            sent = await request(s, "invigilator", "POST", path, payload)
            assert sent.status_code == 200
            notice = sent.json()
            assert notice["identity_verification"] == "NOT_PERFORMED"
            assert notice["acknowledged_at"] is None
            repeated = await request(s, "invigilator", "POST", path, payload)
            assert repeated.json()["id"] == notice["id"]
            conflict = await request(
                s, "invigilator", "POST", path, {**payload, "message": "Changed input"}
            )
            assert conflict.status_code == 409
            assert conflict.json()["code"] == "IDEMPOTENCY_CONFLICT"
            for label in ("other_student", "foreign_admin", "exam_admin"):
                assert (await request(s, label, "GET", path)).status_code in {403, 404}
            assert (await request(s, "student", "GET", path)).json()["items"][0]["id"] == notice[
                "id"
            ]
            ack_path = f"{path}/{notice['id']}/acknowledge"
            assert (await request(s, "invigilator", "POST", ack_path)).status_code == 403
            acknowledged = await request(s, "student", "POST", ack_path)
            assert acknowledged.status_code == 200
            assert acknowledged.json()["acknowledged_at"] is not None
            assert acknowledged.json()["identity_verification"] == "NOT_PERFORMED"
            duplicate_ack = await request(s, "student", "POST", ack_path)
            assert duplicate_ack.json()["acknowledged_at"] == acknowledged.json()["acknowledged_at"]
            async with s.runtime.begin() as connection:
                await connection.execute(
                    text("SELECT set_config('np.institution_id', :tenant, true)"),
                    {"tenant": str(s.foreign_tenant)},
                )
                assert (
                    await connection.scalar(text("SELECT count(*) FROM attempts_live_requests"))
                    == 0
                )
                rls = (
                    await connection.execute(
                        text(
                            "SELECT relrowsecurity, relforcerowsecurity FROM pg_class "
                            "WHERE relname='attempts_live_requests'"
                        )
                    )
                ).one()
                assert rls == (True, True)
            with pytest.raises(SQLAlchemyError):
                async with s.runtime.begin() as connection:
                    await connection.execute(
                        text("SELECT set_config('np.institution_id', :tenant, true)"),
                        {"tenant": str(s.tenant)},
                    )
                    await connection.execute(
                        text("UPDATE attempts_live_requests SET message='changed'")
                    )
            async with async_sessionmaker(s.admin)() as db, db.begin():
                scope = await db.scalar(
                    select(AssignmentRow).where(
                        AssignmentRow.principal_id == s.ids["invigilator"],
                        AssignmentRow.scope_type == "exam",
                    )
                )
                assert scope is not None
                scope.revoked = True
            assert (
                await request(
                    s, "invigilator", "POST", path, {**payload, "command_id": str(uuid4())}
                )
            ).status_code == 403
            assert (await request(s, "invigilator", "GET", path)).status_code == 403
            await act(s, attempt, device, "submit")
            closed = await request(s, "student", "GET", path)
            assert closed.status_code == 409
            assert closed.json()["code"] == "LIVE_REQUEST_WINDOW_CLOSED"

    asyncio.run(scenario())
