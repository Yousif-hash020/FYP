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
from neuroproctor.modules.authorization.models import AssignmentRow, AuditRow, PrincipalRow
from neuroproctor.modules.directory.models import MemberRow, PersonRow, RosterRow
from neuroproctor.modules.exams.models import EnrollmentRow, ExamRow, InvigilatorRow, PolicyRow


def exam_body(day: int = 1) -> dict[str, object]:
    start = datetime.now(UTC).replace(microsecond=0) + timedelta(days=day)
    return {
        "title": "Synthetic Exam",
        "course": "SYN101",
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=1)).isoformat(),
        "policy": {"coverage_notice": "Models not configured; supervised alternative available."},
    }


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
    return await s.client.request(method, "/api/v1/exams" + path, json=body, headers=headers)


async def create(s: Stack, *, label: str = "exam_admin", day: int = 1) -> dict[str, object]:
    response = await request(s, label, "POST", "", exam_body(day))
    assert response.status_code == 201, response.text
    return dict(response.json())


def revision(exam: dict[str, object]) -> dict[str, object]:
    return {"expected_revision": exam["revision"]}


async def member(
    s: Stack,
    exam: dict[str, object],
    label: str,
    *,
    invigilator: bool = False,
    remove: bool = False,
) -> dict[str, object]:
    category = "invigilators" if invigilator else "enrollments"
    response = await request(
        s,
        "exam_admin",
        "DELETE" if remove else "PUT",
        f"/{exam['id']}/{category}/{s.ids[label]}",
        revision(exam),
    )
    assert response.status_code == 200, response.text
    return dict(response.json())


def routes(s: Stack, exam: dict[str, object]) -> list[tuple[str, str, dict[str, object] | None]]:
    eid = exam["id"]
    return [
        ("GET", "", None),
        ("POST", "", exam_body()),
        ("GET", f"/{eid}", None),
        (
            "PATCH",
            f"/{eid}",
            {**{k: v for k, v in exam_body().items() if k != "policy"}, **revision(exam)},
        ),
        ("GET", f"/{eid}/policies", None),
        ("PUT", f"/{eid}/policy", {"policy": exam_body()["policy"], **revision(exam)}),
        ("GET", f"/{eid}/enrollments", None),
        ("GET", f"/{eid}/invigilators", None),
        ("PUT", f"/{eid}/enrollments/{s.ids['student']}", revision(exam)),
        ("DELETE", f"/{eid}/enrollments/{s.ids['student']}", revision(exam)),
        ("PUT", f"/{eid}/invigilators/{s.ids['invigilator']}", revision(exam)),
        ("DELETE", f"/{eid}/invigilators/{s.ids['invigilator']}", revision(exam)),
        ("POST", f"/{eid}/roster-enrollment", {"roster_id": str(uuid4()), **revision(exam)}),
        ("POST", f"/{eid}/publish", revision(exam)),
        ("POST", f"/{eid}/close", revision(exam)),
    ]


@pytest.mark.parametrize("label", [None, "unprovisioned", "student", "invigilator", "reviewer"])
def test_every_exam_route_denies_unassigned_roles(label: str | None) -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            exam = await create(s)
            for method, path, body in routes(s, exam):
                result = await request(s, label, method, path, body)
                assert result.status_code == (401 if label is None else 403), result.text

    asyncio.run(scenario())


def test_exam_lifecycle_policy_history_and_invigilator_removal() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            exam = await create(s)
            eid = str(exam["id"])
            assert (
                await request(s, "exam_admin", "POST", f"/{eid}/publish", revision(exam))
            ).status_code == 409
            exam = await member(s, exam, "student")
            exam = await member(s, exam, "invigilator", invigilator=True)
            assert (await request(s, "invigilator", "GET", f"/{eid}")).status_code == 200
            visible = await request(s, "invigilator", "GET", "")
            assert [row["id"] for row in visible.json()["items"]] == [eid]
            assert (
                await request(s, "invigilator", "POST", f"/{eid}/publish", revision(exam))
            ).status_code == 403
            response = await request(s, "exam_admin", "POST", f"/{eid}/publish", revision(exam))
            assert response.status_code == 200 and response.json()["status"] == "published"
            exam = dict(response.json())
            assert (
                await request(
                    s,
                    "exam_admin",
                    "PUT",
                    f"/{eid}/enrollments/{s.ids['other_student']}",
                    revision(exam),
                )
            ).status_code == 409
            changed = {
                "coverage_notice": "Synthetic changed notice; models still not configured.",
                "screen_required": True,
            }
            response = await request(
                s, "exam_admin", "PUT", f"/{eid}/policy", {"policy": changed, **revision(exam)}
            )
            assert response.status_code == 200 and response.json()["policy_version"] == 2
            exam = dict(response.json())
            history = (await request(s, "invigilator", "GET", f"/{eid}/policies")).json()["items"]
            assert [p["version"] for p in history] == [1, 2]
            assert (
                not history[0]["policy"]["screen_required"]
                and history[1]["policy"]["screen_required"]
            )
            exam = await member(s, exam, "invigilator", invigilator=True, remove=True)
            for path in (
                f"/{eid}",
                f"/{eid}/policies",
                f"/{eid}/enrollments",
                f"/{eid}/invigilators",
                "",
            ):
                assert (await request(s, "invigilator", "GET", path)).status_code == 403
            response = await request(s, "exam_admin", "POST", f"/{eid}/close", revision(exam))
            assert response.status_code == 200 and response.json()["status"] == "closed"
            assert (
                await request(
                    s, "exam_admin", "POST", f"/{eid}/publish", revision(dict(response.json()))
                )
            ).status_code == 409

    asyncio.run(scenario())


def test_cross_tenant_mass_assignment_and_all_mutation_csrf() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            exam = await create(s)
            for method, path, body in routes(s, exam):
                if method not in {"GET", "POST"} or path:
                    foreign = await request(s, "foreign_admin", method, path, body)
                    assert foreign.status_code == 404, (method, path, foreign.text)
                if method != "GET":
                    assert (
                        await request(s, "exam_admin", method, path, body, csrf=False)
                    ).status_code == 403
                    assert (
                        await request(
                            s, "exam_admin", method, path, body, origin="https://untrusted.invalid"
                        )
                    ).status_code == 403
            for extra in ("institution_id", "status", "policy_version", "revision", "actor_id"):
                response = await request(
                    s, "exam_admin", "POST", "", {**exam_body(), extra: str(uuid4())}
                )
                assert response.status_code == 422 and str(s.foreign_tenant) not in response.text
            foreign_member = await request(
                s,
                "exam_admin",
                "PUT",
                f"/{exam['id']}/enrollments/{s.ids['foreign_admin']}",
                revision(exam),
            )
            assert foreign_member.status_code == 404
            oversized = await request(s, "exam_admin", "GET", "?limit=101")
            assert oversized.status_code == 422

    asyncio.run(scenario())


def test_schedule_conflicts_edit_and_adjacent_intervals() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            first, second = await create(s), await create(s)
            first = await member(s, first, "student")
            first = await member(s, first, "invigilator", invigilator=True)
            for category, pid in (
                ("enrollments", s.ids["student"]),
                ("invigilators", s.ids["invigilator"]),
            ):
                result = await request(
                    s, "exam_admin", "PUT", f"/{second['id']}/{category}/{pid}", revision(second)
                )
                assert result.status_code == 409 and result.json()["code"] == "SCHEDULE_CONFLICT"
            start = datetime.fromisoformat(str(first["end_at"]).replace("Z", "+00:00"))
            response = await request(
                s,
                "exam_admin",
                "PATCH",
                f"/{second['id']}",
                {
                    "title": "Adjacent Synthetic",
                    "course": "SYN102",
                    "start_at": start.isoformat(),
                    "end_at": (start + timedelta(hours=1)).isoformat(),
                    **revision(second),
                },
            )
            assert response.status_code == 200
            second = await member(s, dict(response.json()), "student")
            second = await member(s, second, "invigilator", invigilator=True)
            response = await request(
                s,
                "exam_admin",
                "PATCH",
                f"/{second['id']}",
                {
                    **{k: first[k] for k in ("title", "course", "start_at", "end_at")},
                    **revision(second),
                },
            )
            assert response.status_code == 409 and response.json()["code"] == "SCHEDULE_CONFLICT"
            invalid = {
                **exam_body(),
                "start_at": "2000-01-01T10:00:00Z",
                "end_at": "2000-01-01T11:00:00Z",
            }
            assert (await request(s, "exam_admin", "POST", "", invalid)).status_code == 409

    asyncio.run(scenario())


def test_current_status_roles_and_publish_race() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            exam = await member(s, await create(s), "student")
            exam = await member(s, exam, "invigilator", invigilator=True)
            async with async_sessionmaker(s.admin)() as db, db.begin():
                principal = await db.get(PrincipalRow, s.ids["student"])
                assert principal is not None
                principal.status = "disabled"
            response = await request(
                s, "exam_admin", "POST", f"/{exam['id']}/publish", revision(exam)
            )
            assert (
                response.status_code == 409 and response.json()["code"] == "PRINCIPAL_NOT_ELIGIBLE"
            )
            async with async_sessionmaker(s.admin)() as db, db.begin():
                principal = await db.get(PrincipalRow, s.ids["student"])
                assert principal is not None
                principal.status = "active"
                invig = await db.scalar(
                    select(AssignmentRow).where(
                        AssignmentRow.scope_type == "exam",
                        AssignmentRow.scope_id == UUID(str(exam["id"])),
                    )
                )
                assert invig is not None
                invig.revoked = True
            response = await request(
                s, "exam_admin", "POST", f"/{exam['id']}/publish", revision(exam)
            )
            assert response.status_code == 409
            assert (await request(s, "invigilator", "GET", f"/{exam['id']}")).status_code == 403
            exam = await member(s, exam, "invigilator", invigilator=True)
            results = await asyncio.gather(
                *[
                    request(s, "exam_admin", "POST", f"/{exam['id']}/publish", revision(exam))
                    for _ in range(2)
                ]
            )
            assert sorted(r.status_code for r in results) == [200, 409]
            async with async_sessionmaker(s.admin)() as db, db.begin():
                role = await db.get(AssignmentRow, s.roles["exam_admin"])
                assert role is not None
                role.revoked = True
            assert (await request(s, "exam_admin", "GET", f"/{exam['id']}")).status_code == 403

    asyncio.run(scenario())


def test_roster_enrollment_atomic_current_eligibility_and_duplicate_safe() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            rid = uuid4()
            async with async_sessionmaker(s.admin)() as db, db.begin():
                db.add(RosterRow(id=rid, institution_id=s.tenant, name="Synthetic eligible roster"))
                await db.flush()
                db.add_all(
                    [
                        MemberRow(institution_id=s.tenant, roster_id=rid, person_id=s.ids[label])
                        for label in ("student", "other_student")
                    ]
                )
                role = await db.get(AssignmentRow, s.roles["other_student"])
                assert role is not None
                role.revoked = True
            exam = await create(s)
            body = {"roster_id": str(rid), **revision(exam)}
            assert (
                await request(s, "exam_admin", "POST", f"/{exam['id']}/roster-enrollment", body)
            ).status_code == 409
            async with async_sessionmaker(s.admin)() as db, db.begin():
                assert (
                    await db.scalar(
                        select(func.count())
                        .select_from(EnrollmentRow)
                        .where(EnrollmentRow.exam_id == UUID(str(exam["id"])))
                    )
                    == 0
                )
                role = await db.get(AssignmentRow, s.roles["other_student"])
                assert role is not None
                role.revoked = False
            response = await request(
                s, "exam_admin", "POST", f"/{exam['id']}/roster-enrollment", body
            )
            assert response.status_code == 200
            exam = dict(response.json())
            response = await request(
                s,
                "exam_admin",
                "POST",
                f"/{exam['id']}/roster-enrollment",
                {"roster_id": str(rid), **revision(exam)},
            )
            assert response.status_code == 200 and response.json()["revision"] == exam["revision"]
            participants = await request(
                s, "exam_admin", "GET", f"/{exam['id']}/enrollments?limit=1"
            )
            assert len(participants.json()["principal_ids"]) == 1
            bad_staff = await request(
                s,
                "exam_admin",
                "PUT",
                f"/{exam['id']}/enrollments/{s.ids['invigilator']}",
                revision(exam),
            )
            assert bad_staff.status_code == 409

    asyncio.run(scenario())


def test_scope_resolution_is_real_tenant_scoped_and_not_assignment_authority() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            exam = await create(s)
            for scope in (uuid4(), s.foreign_tenant):
                response = await s.request(
                    "university_admin",
                    "POST",
                    "/assignments",
                    body={
                        "principal_id": str(s.ids["invigilator"]),
                        "role": "invigilator",
                        "scope_type": "exam",
                        "scope_id": str(scope),
                    },
                )
                assert response.status_code == 409
            response = await s.request(
                "university_admin",
                "POST",
                "/assignments",
                body={
                    "principal_id": str(s.ids["invigilator"]),
                    "role": "invigilator",
                    "scope_type": "exam",
                    "scope_id": str(exam["id"]),
                },
            )
            assert response.status_code == 201
            assert (await request(s, "invigilator", "GET", f"/{exam['id']}")).status_code == 403
            assert (await request(s, "invigilator", "GET", "")).json()["items"] == []
            await request(s, "exam_admin", "POST", f"/{exam['id']}/close", revision(exam))
            response = await s.request(
                "university_admin",
                "POST",
                "/assignments",
                body={
                    "principal_id": str(s.ids["reviewer"]),
                    "role": "reviewer",
                    "scope_type": "exam",
                    "scope_id": str(exam["id"]),
                },
            )
            assert response.status_code == 409

    asyncio.run(scenario())


def test_audit_failure_rolls_back_exam_and_scope_changes() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            exam = await create(s)
            async with s.admin.begin() as db:
                await db.execute(text("REVOKE INSERT ON authz_audit FROM neuroproctor_app"))
            try:
                failed = await request(
                    s,
                    "exam_admin",
                    "PUT",
                    f"/{exam['id']}/invigilators/{s.ids['invigilator']}",
                    revision(exam),
                )
                assert failed.status_code == 503
                assert (await request(s, "exam_admin", "POST", "", exam_body(2))).status_code == 503
            finally:
                async with s.admin.begin() as db:
                    await db.execute(text("GRANT INSERT ON authz_audit TO neuroproctor_app"))
            async with async_sessionmaker(s.admin)() as db:
                assert (
                    await db.scalar(
                        select(func.count())
                        .select_from(ExamRow)
                        .where(ExamRow.institution_id == s.tenant)
                    )
                    == 1
                )
                assert (
                    await db.scalar(
                        select(func.count())
                        .select_from(PolicyRow)
                        .where(PolicyRow.institution_id == s.tenant)
                    )
                    == 1
                )
                assert (
                    await db.scalar(
                        select(func.count())
                        .select_from(InvigilatorRow)
                        .where(InvigilatorRow.institution_id == s.tenant)
                    )
                    == 0
                )
                assert (
                    await db.scalar(
                        select(func.count())
                        .select_from(AssignmentRow)
                        .where(
                            AssignmentRow.institution_id == s.tenant,
                            AssignmentRow.scope_type == "exam",
                        )
                    )
                    == 0
                )

    asyncio.run(scenario())


def test_exam_scoped_administrator_has_no_create_or_other_exam_authority() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            first, second = await create(s), await create(s, day=2)
            response = await s.request(
                "university_admin",
                "POST",
                "/assignments",
                body={
                    "principal_id": str(s.ids["reviewer"]),
                    "role": "exam_admin",
                    "scope_type": "exam",
                    "scope_id": str(first["id"]),
                },
            )
            assert response.status_code == 201
            assert (await request(s, "reviewer", "POST", "", exam_body(3))).status_code == 403
            assert (await request(s, "reviewer", "GET", f"/{second['id']}")).status_code == 403
            response = await request(s, "reviewer", "GET", "")
            assert [row["id"] for row in response.json()["items"]] == [first["id"]]
            changed = {key: first[key] for key in ("title", "course", "start_at", "end_at")}
            changed.update(title="Synthetic scoped edit", **revision(first))
            response = await request(s, "reviewer", "PATCH", f"/{first['id']}", changed)
            assert response.status_code == 200
            assert (
                await request(s, "reviewer", "PATCH", f"/{first['id']}", changed)
            ).status_code == 409
            role = await s.request(
                "university_admin", "GET", f"/assignments?principal_id={s.ids['reviewer']}"
            )
            scoped = next(a for a in role.json()["items"] if a["scope_type"] == "exam")
            assert (
                await s.request("university_admin", "DELETE", f"/assignments/{scoped['id']}")
            ).status_code == 204
            assert (await request(s, "reviewer", "GET", f"/{first['id']}")).status_code == 403

    asyncio.run(scenario())


def test_exact_student_scope_is_eligible_only_for_its_actual_exam() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            first, second = await create(s), await create(s, day=2)
            assert (
                await s.request("university_admin", "DELETE", f"/assignments/{s.roles['student']}")
            ).status_code == 204
            granted = await s.request(
                "university_admin",
                "POST",
                "/assignments",
                body={
                    "principal_id": str(s.ids["student"]),
                    "role": "student",
                    "scope_type": "exam",
                    "scope_id": str(first["id"]),
                },
            )
            assert granted.status_code == 201
            first = await member(s, first, "student")
            assert (
                await request(
                    s,
                    "exam_admin",
                    "PUT",
                    f"/{second['id']}/enrollments/{s.ids['student']}",
                    revision(second),
                )
            ).status_code == 409
            first = await member(s, first, "invigilator", invigilator=True)
            response = await request(
                s, "exam_admin", "POST", f"/{first['id']}/publish", revision(first)
            )
            assert response.status_code == 200 and response.json()["status"] == "published"

    asyncio.run(scenario())


@pytest.mark.parametrize("state", ["empty", "archived", "oversized"])
def test_bounded_roster_rejection_without_partial_enrollment(state: str) -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            exam, rid = await create(s), uuid4()
            async with async_sessionmaker(s.admin)() as db, db.begin():
                db.add(
                    RosterRow(
                        id=rid,
                        institution_id=s.tenant,
                        name="Synthetic rejected roster",
                        status="archived" if state == "archived" else "active",
                    )
                )
                await db.flush()
                if state == "oversized":
                    for _ in range(101):
                        pid = uuid4()
                        db.add(
                            PrincipalRow(
                                id=pid,
                                institution_id=s.tenant,
                                identity_key=uuid4().hex + uuid4().hex,
                            )
                        )
                        await db.flush()

                        db.add(
                            PersonRow(
                                id=pid,
                                institution_id=s.tenant,
                                kind="student",
                                display_name="Synthetic bound fixture",
                                reference=uuid4().hex.upper(),
                            )
                        )
                        await db.flush()
                        db.add(MemberRow(institution_id=s.tenant, roster_id=rid, person_id=pid))
            response = await request(
                s,
                "exam_admin",
                "POST",
                f"/{exam['id']}/roster-enrollment",
                {"roster_id": str(rid), **revision(exam)},
            )
            assert response.status_code == 409 and response.json()["code"] == "ROSTER_NOT_ELIGIBLE"
            async with async_sessionmaker(s.admin)() as db:
                assert (
                    await db.scalar(
                        select(func.count())
                        .select_from(EnrollmentRow)
                        .where(EnrollmentRow.exam_id == UUID(str(exam["id"])))
                    )
                    == 0
                )

    asyncio.run(scenario())


def test_exam_rls_policy_immutability_and_runtime_grants() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            exam = await member(s, await create(s), "student")
            exam = await member(s, exam, "invigilator", invigilator=True)
            tables = (ExamRow, PolicyRow, EnrollmentRow, InvigilatorRow)
            for table in tables:
                async with s.runtime.begin() as db:
                    assert await db.scalar(select(func.count()).select_from(table)) == 0
                    await db.execute(
                        text("SELECT set_config('np.institution_id', :id, true)"),
                        {"id": str(s.tenant)},
                    )
                    assert await db.scalar(select(func.count()).select_from(table)) == 1
                async with s.runtime.begin() as db:
                    assert await db.scalar(select(func.count()).select_from(table)) == 0
            for command in (
                "UPDATE exams_policies SET version=version",
                "DELETE FROM exams_policies",
                "DELETE FROM exams_exams",
                "CREATE TABLE forbidden_exam_table(id int)",
            ):
                with pytest.raises(SQLAlchemyError):
                    async with s.runtime.begin() as db:
                        await db.execute(
                            text("SELECT set_config('np.institution_id', :id, true)"),
                            {"id": str(s.tenant)},
                        )
                        await db.execute(text(command))
            with pytest.raises(SQLAlchemyError):
                async with s.admin.begin() as db:
                    await db.execute(
                        text("UPDATE exams_policies SET policy=policy WHERE exam_id=:id"),
                        {"id": exam["id"]},
                    )
            with pytest.raises(SQLAlchemyError):
                async with s.admin.begin() as db:
                    await db.execute(
                        text(
                            "INSERT INTO exams_enrollments(institution_id,exam_id,principal_id) "
                            "VALUES (:tenant,:exam,:pid)"
                        ),
                        {
                            "tenant": str(s.tenant),
                            "exam": exam["id"],
                            "pid": str(s.ids["foreign_admin"]),
                        },
                    )

    asyncio.run(scenario())


@pytest.mark.parametrize("invigilator,count", [(False, 101), (True, 21)])
def test_publication_and_schedule_reject_over_limit_stored_membership(
    invigilator: bool, count: int
) -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            exam = await create(s)
            exam = await member(
                s, exam, "student" if invigilator else "invigilator", invigilator=not invigilator
            )
            model = InvigilatorRow if invigilator else EnrollmentRow
            async with async_sessionmaker(s.admin)() as db, db.begin():
                for _ in range(count):
                    pid = uuid4()
                    db.add(
                        PrincipalRow(
                            id=pid, institution_id=s.tenant, identity_key=uuid4().hex + uuid4().hex
                        )
                    )
                    await db.flush()
                    db.add(
                        model(
                            institution_id=s.tenant, exam_id=UUID(str(exam["id"])), principal_id=pid
                        )
                    )
            result = await request(
                s, "exam_admin", "POST", f"/{exam['id']}/publish", revision(exam)
            )
            assert result.status_code == 409 and result.json()["code"] == "EXAM_CAPACITY_LIMIT"
            body = {key: exam[key] for key in ("title", "course", "start_at", "end_at")}
            result = await request(
                s, "exam_admin", "PATCH", f"/{exam['id']}", {**body, **revision(exam)}
            )
            assert result.status_code == 409 and result.json()["code"] == "EXAM_CAPACITY_LIMIT"
            async with async_sessionmaker(s.admin)() as db:
                row = await db.get(ExamRow, UUID(str(exam["id"])))
                assert (
                    row is not None and row.status == "draft" and row.revision == exam["revision"]
                )
                assert (
                    await db.scalar(
                        select(func.count())
                        .select_from(AuditRow)
                        .where(
                            AuditRow.institution_id == s.tenant, AuditRow.action == "exam.published"
                        )
                    )
                    == 0
                )

    asyncio.run(scenario())


def test_frozen_started_policy_and_measured_exam_reads() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            exam = await create(s)
            async with s.admin.begin() as db:
                await db.execute(
                    text(
                        "UPDATE exams_exams SET start_at=now()-interval '1 hour', "
                        "end_at=now()+interval '1 hour' WHERE id=:id"
                    ),
                    {"id": exam["id"]},
                )
            response = await request(
                s,
                "exam_admin",
                "PUT",
                f"/{exam['id']}/policy",
                {"policy": exam_body()["policy"], **revision(exam)},
            )
            assert response.status_code == 409 and response.json()["code"] == "POLICY_FROZEN"
            semaphore = asyncio.Semaphore(5)

            async def read_one() -> float:
                async with semaphore:
                    started = time.perf_counter()
                    result = await request(s, "exam_admin", "GET", f"/{exam['id']}")
                    assert result.status_code == 200
                    return (time.perf_counter() - started) * 1000

            times = sorted(await asyncio.gather(*[read_one() for _ in range(50)]))
            measured = {
                "timestamp": datetime.now(UTC).isoformat(),
                "scope": "synthetic audited exam ASGI reads with real PostgreSQL",
                "requests": 50,
                "concurrency": 5,
                "pool_connections": 2,
                "failures": 0,
                "p50_ms": round(times[24], 2),
                "p95_ms": round(times[47], 2),
                "network_latency_included": False,
                "production_capacity_evaluated": False,
            }
            output = (
                Path(__file__).resolve().parents[3] / "artifacts/test-results/exams-resilience.json"
            )
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(measured, indent=2) + "\n", encoding="utf-8")

    asyncio.run(scenario())
