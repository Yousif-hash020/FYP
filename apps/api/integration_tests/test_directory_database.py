from __future__ import annotations

import asyncio
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker

from integration_tests.test_authorization_database import Stack, stack
from neuroproctor.modules.authorization.models import AuditRow, PrincipalRow
from neuroproctor.modules.directory.models import (
    ImportRow,
    InstitutionRow,
    MemberRow,
    PersonRow,
    RosterRow,
    SupportRow,
)


async def seed_profiles(s: Stack) -> None:
    async with async_sessionmaker(s.admin)() as db, db.begin():
        db.add(InstitutionRow(id=s.tenant, code="SYNTHETIC", display_name="Synthetic Institution"))
        for label, person_id in s.ids.items():
            if label == "unprovisioned":
                continue
            db.add(
                PersonRow(
                    id=person_id,
                    institution_id=s.foreign_tenant if label == "foreign_admin" else s.tenant,
                    kind="student" if label in {"student", "other_student"} else "staff",
                    display_name="Synthetic " + label,
                    reference="SYN_" + label.upper(),
                )
            )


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
    headers: dict[str, str] = {}
    if label:
        session = s.sessions[label]
        headers = {"Cookie": f"np_session={session.session_id}", "Origin": origin}
        if csrf:
            headers["X-CSRF-Token"] = session.csrf_token
    return await s.client.request(method, "/api/v1/directory" + path, json=body, headers=headers)


def person_body(reference: str = "SYN_NEW") -> dict[str, object]:
    return {
        "external_subject": str(uuid4()),
        "kind": "student",
        "display_name": "Synthetic New",
        "reference": reference,
    }


def csv_body() -> dict[str, object]:
    return {
        "idempotency_key": str(uuid4()),
        "csv_data": "external_subject,kind,display_name,reference\n"
        f"{uuid4()},student,Synthetic One,SYN_ONE\n"
        f"{uuid4()},staff,Synthetic Two,SYN_TWO\n",
    }


def routes(s: Stack) -> list[tuple[str, str, dict[str, object] | None]]:
    person, roster = s.ids["other_student"], uuid4()
    return [
        ("GET", "/institution", None),
        (
            "PUT",
            "/institution",
            {"code": "SYNTHETIC", "display_name": "Synthetic", "expected_revision": 1},
        ),
        ("DELETE", "/institution", None),
        ("GET", "/people", None),
        ("POST", "/people", person_body()),
        ("GET", f"/people/{person}", None),
        (
            "PATCH",
            f"/people/{person}",
            {"display_name": "Synthetic", "reference": "SYN_UPDATE", "expected_revision": 1},
        ),
        ("DELETE", f"/people/{person}?expected_revision=1", None),
        ("GET", f"/people/{person}/support", None),
        (
            "PUT",
            f"/people/{person}/support",
            {"requires_support": True, "supervised_alternative": True, "expected_revision": 0},
        ),
        ("GET", "/rosters", None),
        ("POST", "/rosters", {"name": "Synthetic Roster"}),
        ("GET", f"/rosters/{roster}", None),
        ("PATCH", f"/rosters/{roster}", {"name": "Synthetic", "expected_revision": 1}),
        ("DELETE", f"/rosters/{roster}?expected_revision=1", None),
        ("GET", f"/rosters/{roster}/members", None),
        ("PUT", f"/rosters/{roster}/members/{person}", None),
        ("DELETE", f"/rosters/{roster}/members/{person}", None),
        ("POST", "/imports", csv_body()),
    ]


@pytest.mark.parametrize("label", ["student", "invigilator", "reviewer", "exam_admin"])
def test_every_directory_route_cross_role_and_student_denial(label: str) -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            for method, path, body in routes(s):
                result = await request(s, label, method, path, body)
                expected = 200 if method == "GET" and path == "/institution" else 403
                assert result.status_code == expected, (method, path, result.text)
            assert (await request(s, label, "GET", f"/people/{s.ids[label]}")).status_code == 200

    asyncio.run(scenario())


def test_every_directory_route_unauthenticated_and_unprovisioned_denial() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            for method, path, body in routes(s):
                assert (await request(s, None, method, path, body)).status_code == 401
                assert (await request(s, "unprovisioned", method, path, body)).status_code == 403

    asyncio.run(scenario())


def test_people_crud_validation_owner_support_archive_and_no_role_grants() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            body = person_body()
            created = await request(s, "university_admin", "POST", "/people", body)
            assert created.status_code == 201, created.text
            person = created.json()
            pid = person["id"]
            assert person["institution_id"] == str(s.tenant)
            assert set(person) == {
                "id",
                "institution_id",
                "kind",
                "display_name",
                "reference",
                "status",
                "revision",
            }
            roles = await s.request("university_admin", "GET", f"/assignments?principal_id={pid}")
            assert roles.json()["items"] == []
            assert (
                await request(s, "university_admin", "POST", "/people", body)
            ).status_code == 409
            assert (
                await request(
                    s,
                    "university_admin",
                    "POST",
                    "/people",
                    {**person_body(), "role": "university_admin"},
                )
            ).status_code == 422
            updated = await request(
                s,
                "university_admin",
                "PATCH",
                f"/people/{pid}",
                {
                    "display_name": "Synthetic Updated",
                    "reference": "SYN_NEW",
                    "expected_revision": 1,
                },
            )
            assert updated.status_code == 200 and updated.json()["revision"] == 2
            assert (
                await request(
                    s,
                    "university_admin",
                    "PATCH",
                    f"/people/{pid}",
                    {"display_name": "Stale", "reference": "SYN_NEW", "expected_revision": 1},
                )
            ).status_code == 409
            support_path = f"/people/{s.ids['student']}/support"
            assert (await request(s, "student", "GET", support_path)).json()["revision"] == 0
            written = await request(
                s,
                "university_admin",
                "PUT",
                support_path,
                {"requires_support": True, "supervised_alternative": True, "expected_revision": 0},
            )
            assert written.status_code == 200 and written.json()["revision"] == 1
            assert (await request(s, "student", "GET", support_path)).json()[
                "supervised_alternative"
            ] is True
            listed = (
                await request(
                    s, "university_admin", "GET", "/people?kind=student&search=Synthetic&limit=1"
                )
            ).json()
            assert len(listed["items"]) == 1 and "requires_support" not in str(listed)
            assert (
                await request(s, "university_admin", "GET", "/people?limit=101")
            ).status_code == 422
            assert (
                await request(s, "university_admin", "DELETE", f"/people/{pid}?expected_revision=2")
            ).status_code == 204
            archived = (await request(s, "university_admin", "GET", f"/people/{pid}")).json()
            assert archived["status"] == "archived" and archived["revision"] == 3
            assert (await s.request("university_admin", "GET", f"/principals/{pid}")).json()[
                "status"
            ] == "disabled"

    asyncio.run(scenario())


def test_each_object_route_cross_tenant_uniform_denial_and_csrf() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            foreign = s.ids["foreign_admin"]
            for method, path, body in routes(s):
                if str(s.ids["other_student"]) in path:
                    path = path.replace(str(s.ids["other_student"]), str(foreign))
                    assert (
                        await request(s, "university_admin", method, path, body)
                    ).status_code == 404
                if method in {"POST", "PUT", "PATCH", "DELETE"}:
                    assert (
                        await request(s, "university_admin", method, path, body, csrf=False)
                    ).status_code == 403
                    assert (
                        await request(
                            s, "university_admin", method, path, body, origin="https://evil.invalid"
                        )
                    ).status_code == 403
            result = await request(
                s,
                "university_admin",
                "POST",
                "/people",
                {**person_body(), "institution_id": str(s.foreign_tenant)},
            )
            assert result.status_code == 422
            assert (
                await request(
                    s,
                    "university_admin",
                    "POST",
                    "/people",
                    {**person_body(), "external_subject": str(foreign)},
                )
            ).status_code == 409

    asyncio.run(scenario())


def test_import_replay_conflict_atomic_rollback_and_concurrent_duplicates() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            body = csv_body()
            first, second = await asyncio.gather(
                request(s, "university_admin", "POST", "/imports", body),
                request(s, "university_admin", "POST", "/imports", body),
            )
            assert first.status_code == second.status_code == 200, (first.text, second.text)
            assert first.json()["id"] == second.json()["id"]
            assert {first.json()["replayed"], second.json()["replayed"]} == {False, True}
            assert first.json()["created_count"] == 2
            changed = await request(
                s,
                "university_admin",
                "POST",
                "/imports",
                {**body, "csv_data": str(body["csv_data"]).replace("Synthetic One", "Changed")},
            )
            assert changed.status_code == 409 and changed.json()["code"] == "IDEMPOTENCY_CONFLICT"
            duplicate = csv_body()
            duplicate["csv_data"] = (
                str(duplicate["csv_data"])
                .replace("SYN_TWO", "SYN_STUDENT")
                .replace("SYN_ONE", "SYN_ROLLBACK")
            )
            assert (
                await request(s, "university_admin", "POST", "/imports", duplicate)
            ).status_code == 409
            async with s.admin.connect() as db:
                count = await db.scalar(
                    select(func.count())
                    .select_from(PersonRow)
                    .where(
                        PersonRow.institution_id == s.tenant, PersonRow.reference == "SYN_ROLLBACK"
                    )
                )
                assert count == 0
                events = list(
                    await db.scalars(
                        select(AuditRow.action).where(AuditRow.institution_id == s.tenant)
                    )
                )
                assert events.count("directory.import.completed") == 1
            invalid = await request(
                s,
                "university_admin",
                "POST",
                "/imports",
                {"idempotency_key": str(uuid4()), "csv_data": "malformed,private,cells"},
            )
            assert invalid.status_code == 422 and "private" not in invalid.text

    asyncio.run(scenario())


def test_roster_membership_eligibility_duplicates_version_archive_and_cleanup() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            created = await request(
                s, "university_admin", "POST", "/rosters", {"name": "Synthetic Roster"}
            )
            assert created.status_code == 201, created.text
            rid = created.json()["id"]
            member = f"/rosters/{rid}/members/{s.ids['student']}"
            assert (await request(s, "university_admin", "PUT", member)).status_code == 204
            assert (await request(s, "university_admin", "PUT", member)).status_code == 204
            assert (await request(s, "university_admin", "GET", f"/rosters/{rid}")).json()[
                "revision"
            ] == 2
            assert (await request(s, "university_admin", "GET", f"/rosters/{rid}/members")).json()[
                "person_ids"
            ] == [str(s.ids["student"])]
            assert (
                await request(
                    s, "university_admin", "PUT", f"/rosters/{rid}/members/{s.ids['reviewer']}"
                )
            ).status_code == 409
            assert (
                await request(
                    s, "university_admin", "PUT", f"/rosters/{rid}/members/{s.ids['foreign_admin']}"
                )
            ).status_code == 404
            assert (await request(s, "university_admin", "DELETE", member)).status_code == 204
            assert (await request(s, "university_admin", "DELETE", member)).status_code == 204
            assert (
                await request(
                    s, "university_admin", "DELETE", f"/rosters/{rid}?expected_revision=3"
                )
            ).status_code == 204
            assert (await request(s, "university_admin", "PUT", member)).status_code == 409
            assert (await request(s, "university_admin", "DELETE", "/institution")).json()[
                "code"
            ] == "INSTITUTION_IN_USE"

    asyncio.run(scenario())


def test_directory_audit_failure_rolls_back_principal_profile_and_import() -> None:
    async def scenario() -> None:
        async with stack() as s:
            body = person_body()
            async with s.admin.begin() as db:
                await db.execute(text("REVOKE INSERT ON authz_audit FROM neuroproctor_app"))
            try:
                result = await request(s, "university_admin", "POST", "/people", body)
                assert result.status_code == 503 and "password" not in result.text
                assert (
                    await request(s, "university_admin", "POST", "/imports", csv_body())
                ).status_code == 503
                async with s.admin.connect() as db:
                    assert (
                        await db.scalar(
                            select(func.count())
                            .select_from(PersonRow)
                            .where(PersonRow.institution_id == s.tenant)
                        )
                        == 0
                    )
                    assert (
                        await db.scalar(
                            select(func.count())
                            .select_from(PrincipalRow)
                            .where(PrincipalRow.institution_id == s.tenant)
                        )
                        == 6
                    )
            finally:
                async with s.admin.begin() as db:
                    await db.execute(text("GRANT INSERT ON authz_audit TO neuroproctor_app"))

    asyncio.run(scenario())


def test_directory_update_race_and_measured_bounded_reads() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            pid = s.ids["student"]
            patch = {
                "display_name": "Synthetic Race",
                "reference": "SYN_STUDENT",
                "expected_revision": 1,
            }
            responses = await asyncio.gather(
                *(
                    request(s, "university_admin", "PATCH", f"/people/{pid}", patch)
                    for _ in range(2)
                )
            )
            assert sorted(r.status_code for r in responses) == [200, 409]
            semaphore = asyncio.Semaphore(5)
            timings: list[float] = []

            async def read() -> None:
                async with semaphore:
                    started = time.perf_counter()
                    response = await request(s, "university_admin", "GET", "/people?limit=20")
                    timings.append((time.perf_counter() - started) * 1000)
                    assert response.status_code == 200

            await asyncio.gather(*(read() for _ in range(50)))
            timings.sort()
            report = {
                "timestamp": datetime.now(UTC).isoformat(),
                "scope": "synthetic directory ASGI reads, real PostgreSQL RLS and audit",
                "requests": 50,
                "concurrency": 5,
                "pool_connections": 2,
                "failures": 0,
                "p50_ms": round(timings[24], 2),
                "p95_ms": round(timings[47], 2),
                "network_latency_included": False,
                "production_capacity_evaluated": False,
            }
            output = (
                Path(__file__).resolve().parents[3]
                / "artifacts/test-results/directory-resilience.json"
            )
            output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    asyncio.run(scenario())


def test_directory_rls_pool_reuse_foreign_keys_and_append_only_receipts() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            # Check all six tables on a runtime connection with no trusted context.
            async with s.runtime.begin() as db:
                for row in (InstitutionRow, PersonRow, SupportRow, RosterRow, MemberRow, ImportRow):
                    assert await db.scalar(select(func.count()).select_from(row)) == 0
            async with s.runtime.begin() as db:
                await db.execute(
                    text("SELECT set_config('np.institution_id', :id, true)"), {"id": str(s.tenant)}
                )
                assert await db.scalar(select(func.count()).select_from(PersonRow)) == 6
            async with s.runtime.begin() as db:
                assert await db.scalar(select(func.count()).select_from(PersonRow)) == 0
            for statement in (
                "UPDATE directory_imports SET created_count=2",
                "DELETE FROM directory_imports",
                "DELETE FROM directory_people",
                "CREATE TABLE directory_forbidden(id integer)",
            ):
                with pytest.raises(SQLAlchemyError):
                    async with s.runtime.begin() as db:
                        await db.execute(text(statement))
            # Composite person/support FK rejects a mixed institution even for operator DML.
            with pytest.raises(SQLAlchemyError):
                async with async_sessionmaker(s.admin)() as session, session.begin():
                    session.add(
                        SupportRow(
                            person_id=s.ids["student"],
                            institution_id=s.foreign_tenant,
                            requires_support=False,
                            supervised_alternative=False,
                        )
                    )

    asyncio.run(scenario())


def test_current_privilege_and_status_revocation_apply_to_directory() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            # First create a second administrator through the existing audited role route.
            grant = {
                "principal_id": str(s.ids["reviewer"]),
                "role": "university_admin",
                "scope_type": "institution",
                "scope_id": str(s.tenant),
            }
            assert (
                await s.request("university_admin", "POST", "/assignments", body=grant)
            ).status_code == 201
            assert (
                await s.request("reviewer", "DELETE", f"/assignments/{s.roles['university_admin']}")
            ).status_code == 204
            assert (await request(s, "university_admin", "GET", "/people")).status_code == 403
            assert (
                await request(s, "university_admin", "POST", "/imports", csv_body())
            ).status_code == 403
            assert (
                await s.request(
                    "reviewer",
                    "PATCH",
                    f"/principals/{s.ids['student']}/status",
                    body={"status": "disabled"},
                )
            ).status_code == 200
            assert (
                await request(s, "student", "GET", f"/people/{s.ids['student']}")
            ).status_code == 401

    asyncio.run(scenario())


def test_institution_upsert_revision_and_import_limit_with_safe_errors() -> None:
    async def scenario() -> None:
        async with stack() as s:
            value: dict[str, object] = {
                "code": "SYN_NEW",
                "display_name": "Synthetic Campus",
                "expected_revision": 0,
            }
            response = await request(s, "university_admin", "PUT", "/institution", value)
            assert response.status_code == 200 and response.json()["revision"] == 1
            assert (
                await request(s, "university_admin", "PUT", "/institution", value)
            ).status_code == 409
            assert (
                await request(
                    s,
                    "university_admin",
                    "PUT",
                    "/institution",
                    {**value, "expected_revision": True},
                )
            ).status_code == 422
            many = "external_subject,kind,display_name,reference\n" + "".join(
                f"{uuid4()},student,Synthetic Row,SYN_{i}\n" for i in range(50)
            )
            started = time.perf_counter()
            imported = await request(
                s,
                "university_admin",
                "POST",
                "/imports",
                {"csv_data": many, "idempotency_key": str(uuid4())},
            )
            duration = (time.perf_counter() - started) * 1000
            assert imported.status_code == 200 and imported.json()["created_count"] == 50
            # Resource measurement is actual local bounded batch time, not model/capacity evidence.
            output = (
                Path(__file__).resolve().parents[3]
                / "artifacts/test-results/directory-import-measurement.json"
            )
            output.write_text(
                json.dumps(
                    {
                        "timestamp": datetime.now(UTC).isoformat(),
                        "synthetic_rows": 50,
                        "elapsed_ms": round(duration, 2),
                        "scope": "ASGI real PostgreSQL atomic CSV import",
                        "production_capacity_evaluated": False,
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            assert (
                await request(
                    s,
                    "university_admin",
                    "POST",
                    "/imports",
                    {
                        "csv_data": many + f"{uuid4()},student,Excess,SYN_EXCESS\n",
                        "idempotency_key": str(uuid4()),
                    },
                )
            ).status_code == 422

    asyncio.run(scenario())
