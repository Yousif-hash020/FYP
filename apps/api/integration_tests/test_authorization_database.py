from __future__ import annotations

import asyncio
import json
import os
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from neuroproctor.common.config import Settings
from neuroproctor.common.database import create_database
from neuroproctor.main import create_app
from neuroproctor.modules.authorization.bootstrap import bootstrap_synthetic
from neuroproctor.modules.authorization.models import (
    AssignmentRow,
    AuditRow,
    PrincipalRow,
    Role,
    TenantRow,
    identity_key,
)
from neuroproctor.modules.authorization.repository import SQLAuthorizationRepository
from neuroproctor.modules.identity.models import UserSession, VerifiedIdentity
from neuroproctor.modules.identity.service import IdentityService
from neuroproctor.modules.identity.store import InMemoryIdentityStore


class UnusedProvider:
    async def authorization_url(self, state: str, nonce: str, code_challenge: str) -> str:
        raise AssertionError("Database tests do not replace real OIDC integration")

    async def exchange_code(
        self, code: str, code_verifier: str, expected_nonce: str
    ) -> VerifiedIdentity:
        raise AssertionError("Database tests do not replace real OIDC integration")


class Stack:
    def __init__(self) -> None:
        # Absent DB credentials fail, never skip or fall back to SQLite/mocks.
        self.admin = create_async_engine(
            os.environ["NP_TEST_ADMIN_DATABASE_URL"], hide_parameters=True
        )
        self.runtime = create_async_engine(
            os.environ["NP_TEST_RUNTIME_DATABASE_URL"],
            pool_size=2,
            max_overflow=0,
            hide_parameters=True,
        )
        self.tenant, self.foreign_tenant = uuid4(), uuid4()
        self.ids = {str(role): uuid4() for role in Role}
        self.ids["other_student"] = uuid4()
        self.ids["foreign_admin"] = uuid4()
        self.ids["unprovisioned"] = uuid4()
        self.roles: dict[str, UUID] = {}
        self.sessions: dict[str, UserSession] = {}
        self.store = InMemoryIdentityStore()
        repository = SQLAuthorizationRepository(self.runtime)
        service = IdentityService(
            self.store,
            UnusedProvider(),
            transaction_ttl=300,
            session_ttl=3600,
            current_status=repository.identity_is_active,
            issue_epoch=repository.identity_epoch,
        )
        app = create_app(
            Settings(
                environment="test",
                oidc_issuer="https://synthetic.invalid",
                allowed_origins=["http://localhost:5173", "http://127.0.0.1:4175"],
            ),
            identity_service=service,
            authorization_repository=repository,
        )
        self.app = app
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
            base_url="http://localhost:5173",
        )

    async def seed(self) -> None:
        factory = async_sessionmaker(self.admin, expire_on_commit=False)
        async with factory() as db, db.begin():
            db.add_all([TenantRow(id=self.tenant), TenantRow(id=self.foreign_tenant)])
            await db.flush()
            for label, pid in self.ids.items():
                current = UserSession(
                    session_id=uuid4().hex,
                    issuer="https://synthetic.invalid",
                    subject=str(pid),
                    display_name="Synthetic Principal",
                    email=None,
                    authenticated_at=int(time.time()),
                    expires_at=int(time.time()) + 3600,
                    issued_at_ms=time.time_ns() // 1_000_000,
                    session_epoch=0,
                    csrf_token=uuid4().hex,
                )
                self.sessions[label] = current
                await self.store.save_session(current, 3600)
                if label == "unprovisioned":
                    continue
                tenant = self.foreign_tenant if label == "foreign_admin" else self.tenant
                db.add(
                    PrincipalRow(
                        id=pid,
                        institution_id=tenant,
                        identity_key=identity_key(current.issuer, current.subject),
                    )
                )
                await db.flush()
                role = (
                    "university_admin"
                    if label == "foreign_admin"
                    else "student"
                    if label == "other_student"
                    else label
                )
                assignment = AssignmentRow(
                    institution_id=tenant,
                    principal_id=pid,
                    role=role,
                    scope_type="institution",
                    scope_id=tenant,
                )
                db.add(assignment)
                await db.flush()
                self.roles[label] = assignment.id

    async def request(
        self,
        label: str | None,
        method: str,
        path: str,
        *,
        csrf: bool = True,
        body: dict[str, str] | None = None,
        origin: str = "http://localhost:5173",
    ) -> httpx.Response:
        headers = {}
        if label is not None:
            current = self.sessions[label]
            headers["Cookie"] = f"np_session={current.session_id}"
            headers["Origin"] = origin
            if csrf:
                headers["X-CSRF-Token"] = current.csrf_token
        return await self.client.request(
            method, f"/api/v1/authorization{path}", headers=headers, json=body
        )


@asynccontextmanager
async def stack() -> AsyncIterator[Stack]:
    value = Stack()
    try:
        await value.seed()
        yield value
    finally:
        await value.client.aclose()
        await value.runtime.dispose()
        await value.admin.dispose()


@pytest.mark.parametrize("label", ["student", "invigilator", "reviewer", "exam_admin"])
def test_all_privileged_routes_deny_each_nonadmin_role(label: str) -> None:
    async def scenario() -> None:
        async with stack() as s:
            body = {
                "principal_id": str(s.ids[label]),
                "role": "university_admin",
                "scope_type": "institution",
                "scope_id": str(s.tenant),
            }
            routes = [
                ("POST", "/assignments", body),
                ("DELETE", f"/assignments/{s.roles['university_admin']}", None),
                (
                    "PATCH",
                    f"/principals/{s.ids['university_admin']}/status",
                    {"status": "disabled"},
                ),
                ("GET", "/audit", None),
            ]
            for method, path, data in routes:
                response = await s.request(label, method, path, body=data)
                assert response.status_code == 403, response.text
                assert response.json()["code"] == "AUTHORIZATION_DENIED"
            assert (
                await s.request(label, "GET", f"/principals/{s.ids['other_student']}")
            ).status_code == 403
            assert (
                await s.request(label, "GET", f"/assignments?principal_id={s.ids['other_student']}")
            ).status_code == 403
            assert (await s.request(label, "GET", "/context")).status_code == 200
            assert (await s.request(label, "GET", f"/principals/{s.ids[label]}")).status_code == 200
            assert (await s.request(label, "GET", "/assignments")).status_code == 200

    asyncio.run(scenario())


def test_all_routes_deny_unauthenticated_and_unprovisioned() -> None:
    async def scenario() -> None:
        async with stack() as s:
            routes = [
                ("GET", "/context"),
                ("GET", f"/principals/{s.ids['student']}"),
                ("GET", "/assignments"),
                ("POST", "/assignments"),
                ("DELETE", f"/assignments/{s.roles['student']}"),
                ("PATCH", f"/principals/{s.ids['student']}/status"),
                ("GET", "/audit"),
            ]
            for method, path in routes:
                body = (
                    {
                        "principal_id": str(s.ids["student"]),
                        "role": "student",
                        "scope_type": "institution",
                        "scope_id": str(s.tenant),
                    }
                    if method == "POST"
                    else {"status": "disabled"}
                    if method == "PATCH"
                    else None
                )
                assert (await s.request(None, method, path, body=body)).status_code == 401
                response = await s.request("unprovisioned", method, path, body=body)
                assert response.status_code == 403
                assert response.json()["code"] == "PRINCIPAL_NOT_PROVISIONED"

    asyncio.run(scenario())


def test_cross_institution_idor_scoping_and_mass_assignment() -> None:
    async def scenario() -> None:
        async with stack() as s:
            label, target = "university_admin", s.ids["foreign_admin"]
            for method, path, body in [
                ("GET", f"/principals/{target}", None),
                ("GET", f"/assignments?principal_id={target}", None),
                ("PATCH", f"/principals/{target}/status", {"status": "disabled"}),
                ("DELETE", f"/assignments/{s.roles['foreign_admin']}", None),
                (
                    "POST",
                    "/assignments",
                    {
                        "principal_id": str(target),
                        "role": "student",
                        "scope_type": "institution",
                        "scope_id": str(s.tenant),
                    },
                ),
            ]:
                assert (await s.request(label, method, path, body=body)).status_code == 404
            payload = {
                "principal_id": str(s.ids["student"]),
                "role": "reviewer",
                "scope_type": "institution",
                "scope_id": str(s.foreign_tenant),
            }
            assert (await s.request(label, "POST", "/assignments", body=payload)).status_code == 403
            payload["scope_id"] = str(s.tenant)
            assert (
                await s.request(
                    label, "POST", "/assignments", body={**payload, "institution_id": str(s.tenant)}
                )
            ).status_code == 422
            assert (
                await s.request(
                    label,
                    "POST",
                    "/assignments",
                    body={**payload, "scope_type": "exam", "scope_id": str(uuid4())},
                )
            ).status_code == 409
            assert (await s.request(label, "GET", "/assignments?limit=101")).status_code == 422

    asyncio.run(scenario())


def test_every_mutation_requires_csrf_and_exact_origin() -> None:
    async def scenario() -> None:
        async with stack() as s:
            routes = [
                (
                    "POST",
                    "/assignments",
                    {
                        "principal_id": str(s.ids["student"]),
                        "role": "reviewer",
                        "scope_type": "institution",
                        "scope_id": str(s.tenant),
                    },
                ),
                ("DELETE", f"/assignments/{s.roles['student']}", None),
                ("PATCH", f"/principals/{s.ids['student']}/status", {"status": "disabled"}),
            ]
            for method, path, body in routes:
                assert (
                    await s.request("university_admin", method, path, body=body, csrf=False)
                ).json()["code"] == "CSRF_INVALID"
                assert (
                    await s.request(
                        "university_admin", method, path, body=body, origin="https://evil.invalid"
                    )
                ).json()["code"] == "ORIGIN_DENIED"

    asyncio.run(scenario())


def test_grant_revoke_disable_current_status_and_atomic_audit() -> None:
    async def scenario() -> None:
        async with stack() as s:
            payload = {
                "principal_id": str(s.ids["exam_admin"]),
                "role": "university_admin",
                "scope_type": "institution",
                "scope_id": str(s.tenant),
            }
            grant = await s.request("university_admin", "POST", "/assignments", body=payload)
            assert grant.status_code == 201, grant.text
            assert (await s.request("exam_admin", "GET", "/audit")).status_code == 200
            assert (
                await s.request("university_admin", "POST", "/assignments", body=payload)
            ).status_code == 409
            assert (
                await s.request("university_admin", "DELETE", f"/assignments/{grant.json()['id']}")
            ).status_code == 204
            assert (await s.request("exam_admin", "GET", "/audit")).status_code == 403
            assert (
                await s.request(
                    "university_admin",
                    "PATCH",
                    f"/principals/{s.ids['student']}/status",
                    body={"status": "disabled"},
                )
            ).status_code == 200
            for path in ("/context", "/assignments", f"/principals/{s.ids['student']}", "/audit"):
                assert (await s.request("student", "GET", path)).json()["code"] in {
                    "IDENTITY_DEACTIVATED",
                    "SESSION_EXPIRED",
                }
            audit = (await s.request("university_admin", "GET", "/audit")).json()
            assert [r["action"] for r in audit["items"]] == [
                "role.granted",
                "role.revoked",
                "principal.disabled",
            ]
            assert "identity_key" not in str(audit) and "synthetic.invalid" not in str(audit)

    asyncio.run(scenario())


def test_concurrent_last_admin_protection() -> None:
    async def scenario() -> None:
        async with stack() as s:
            payload = {
                "principal_id": str(s.ids["exam_admin"]),
                "role": "university_admin",
                "scope_type": "institution",
                "scope_id": str(s.tenant),
            }
            grant = await s.request("university_admin", "POST", "/assignments", body=payload)
            responses = await asyncio.gather(
                s.request(
                    "university_admin", "DELETE", f"/assignments/{s.roles['university_admin']}"
                ),
                s.request("exam_admin", "DELETE", f"/assignments/{grant.json()['id']}"),
            )
            assert sorted(r.status_code for r in responses) == [204, 409]
            remaining = "university_admin" if responses[0].status_code == 409 else "exam_admin"
            denied = await s.request(
                remaining,
                "PATCH",
                f"/principals/{s.ids[remaining]}/status",
                body={"status": "disabled"},
            )
            assert denied.json()["code"] == "LAST_ADMIN_REQUIRED"

    asyncio.run(scenario())


def test_rls_pool_reset_composite_fk_and_audit_immutability() -> None:
    async def scenario() -> None:
        async with stack() as s:
            async with s.runtime.begin() as connection:
                assert await connection.scalar(text("SELECT count(*) FROM authz_principals")) == 0
                await connection.execute(
                    text("SELECT set_config('np.institution_id', :tenant, true)"),
                    {"tenant": str(s.tenant)},
                )
                assert (
                    await connection.scalar(
                        text("SELECT count(*) FROM authz_principals WHERE institution_id=:tenant"),
                        {"tenant": s.foreign_tenant},
                    )
                    == 0
                )
            async with s.runtime.begin() as connection:
                assert await connection.scalar(text("SELECT count(*) FROM authz_assignments")) == 0
                assert (
                    await connection.scalar(
                        text(
                            "SELECT rolsuper OR rolbypassrls OR rolcreatedb OR rolcreaterole "
                            "FROM pg_roles WHERE rolname=current_user"
                        )
                    )
                    is False
                )
            factory = async_sessionmaker(s.admin)
            with pytest.raises(SQLAlchemyError):
                async with factory() as db, db.begin():
                    db.add(
                        AssignmentRow(
                            institution_id=s.tenant,
                            principal_id=s.ids["foreign_admin"],
                            role="student",
                            scope_type="institution",
                            scope_id=s.tenant,
                        )
                    )
                    await db.flush()
            async with s.admin.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO authz_audit(id,institution_id,actor_id,action,"
                        "object_id,request_id,created_at) "
                        "VALUES (:id,:tenant,:actor,'test',:object,:request,now())"
                    ),
                    {
                        "id": uuid4(),
                        "tenant": s.tenant,
                        "actor": s.ids["university_admin"],
                        "object": uuid4(),
                        "request": uuid4(),
                    },
                )
            for statement in (
                "UPDATE authz_audit SET action='tampered'",
                "DELETE FROM authz_audit",
            ):
                with pytest.raises(SQLAlchemyError):
                    async with s.admin.begin() as connection:
                        await connection.execute(text(statement))
            # No institution or user fingerprint leaks across pooled transactions.
            for label in ("university_admin", "foreign_admin", "student", "foreign_admin"):
                result = await s.request(label, "GET", "/context")
                assert result.json()["principal"]["id"] == str(s.ids[label])

    asyncio.run(scenario())


def test_privilege_mutation_rolls_back_when_audit_write_fails() -> None:
    async def scenario() -> None:
        async with stack() as s:
            async with s.admin.begin() as connection:
                await connection.execute(text("REVOKE INSERT ON authz_audit FROM neuroproctor_app"))
            try:
                payload = {
                    "principal_id": str(s.ids["student"]),
                    "role": "reviewer",
                    "scope_type": "institution",
                    "scope_id": str(s.tenant),
                }
                result = await s.request("university_admin", "POST", "/assignments", body=payload)
                assert result.status_code == 503
                assert result.json()["code"] == "AUTHORIZATION_UNAVAILABLE"
                async with s.admin.connect() as connection:
                    assert (
                        await connection.scalar(
                            select(func.count())
                            .select_from(AssignmentRow)
                            .where(
                                AssignmentRow.principal_id == s.ids["student"],
                                AssignmentRow.role == "reviewer",
                            )
                        )
                        == 0
                    )
            finally:
                async with s.admin.begin() as connection:
                    await connection.execute(
                        text("GRANT INSERT ON authz_audit TO neuroproctor_app")
                    )

    asyncio.run(scenario())


def test_reactivation_does_not_revive_unobserved_old_cookie() -> None:
    async def scenario() -> None:
        async with stack() as s:
            old_session = s.sessions["student"].model_copy(
                update={"issued_at_ms": 99_999_999_999_999}
            )
            await s.store.save_session(old_session, 3600)
            s.sessions["student"] = old_session
            for status in ("disabled", "active"):
                result = await s.request(
                    "university_admin",
                    "PATCH",
                    f"/principals/{s.ids['student']}/status",
                    body={"status": status},
                )
                assert result.status_code == 200
            # The cookie was deliberately never presented while disabled. A Redis
            # marker alone cannot establish this durable invalidation property.
            denied = await s.request("student", "GET", "/context")
            assert denied.status_code == 401
            assert denied.json()["code"] == "IDENTITY_DEACTIVATED"
            assert await s.store.get_session(old_session.session_id) is None
            new_session = old_session.model_copy(
                update={
                    "session_id": uuid4().hex,
                    "issued_at_ms": time.time_ns() // 1_000_000,
                    "session_epoch": await SQLAuthorizationRepository(s.runtime).identity_epoch(
                        old_session.issuer, old_session.subject
                    ),
                }
            )
            await s.store.save_session(new_session, 3600)
            s.sessions["student"] = new_session
            assert (await s.request("student", "GET", "/context")).status_code == 200

    asyncio.run(scenario())


def test_database_outage_has_safe_unavailable_response_not_cached_authority() -> None:
    async def scenario() -> None:
        async with stack() as s:
            unavailable = create_database(
                "postgresql+asyncpg://synthetic:synthetic@127.0.0.1:1/absent"
            )
            repo = SQLAuthorizationRepository(unavailable)
            service = IdentityService(
                s.store,
                UnusedProvider(),
                transaction_ttl=300,
                session_ttl=3600,
                current_status=repo.identity_is_active,
            )
            app = create_app(
                Settings(environment="test", oidc_issuer="https://synthetic.invalid"),
                identity_service=service,
                authorization_repository=repo,
            )
            try:
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
                    base_url="http://localhost:5173",
                ) as client:
                    result = await client.get(
                        "/api/v1/authorization/context",
                        headers={"Cookie": f"np_session={s.sessions['student'].session_id}"},
                    )
                    assert result.status_code == 503
                    assert result.json()["code"] == "AUTHORIZATION_UNAVAILABLE"
                    assert "postgresql" not in result.text and "synthetic" not in result.text
            finally:
                await unavailable.dispose()

    asyncio.run(scenario())


def test_measured_authenticated_authorization_concurrency() -> None:
    async def scenario() -> None:
        async with stack() as s:
            semaphore = asyncio.Semaphore(5)
            durations = []

            async def request() -> int:
                async with semaphore:
                    started = time.perf_counter()
                    response = await s.request("student", "GET", "/context")
                    durations.append((time.perf_counter() - started) * 1000)
                    assert response.json()["principal"]["id"] == str(s.ids["student"])
                    return response.status_code

            statuses = await asyncio.gather(*(request() for _ in range(50)))
            assert all(status == 200 for status in statuses)
            samples = sorted(durations)
            output = (
                Path(__file__).resolve().parents[3]
                / "artifacts"
                / "test-results"
                / "authorization-resilience.json"
            )
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(
                json.dumps(
                    {
                        "timestamp": datetime.now(UTC).isoformat(),
                        "scope": "synthetic authenticated ASGI requests with real PostgreSQL "
                        "and runtime RLS",
                        "requests": 50,
                        "concurrency": 5,
                        "database_pool_connections": 2,
                        "failures": 0,
                        "p50_ms": round(samples[24], 2),
                        "p95_ms": round(samples[47], 2),
                        "production_capacity_evaluated": False,
                        "network_latency_included": False,
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )

    asyncio.run(scenario())


def test_privileged_api_mutation_rate_limit() -> None:
    async def scenario() -> None:
        async with stack() as s:
            body = {
                "principal_id": str(s.ids["student"]),
                "role": "student",
                "scope_type": "institution",
                "scope_id": str(s.tenant),
            }
            # Duplicate grants remain rejected; they still consume the actor budget.
            for _ in range(30):
                assert (
                    await s.request("university_admin", "POST", "/assignments", body=body)
                ).status_code == 409
            result = await s.request("university_admin", "POST", "/assignments", body=body)
            assert result.status_code == 429
            assert result.json()["code"] == "ACTION_RATE_LIMITED"
            assert (await s.request("foreign_admin", "GET", "/context")).status_code == 200

    asyncio.run(scenario())


def test_operator_bootstrap_is_serialized_audited_and_refuses_existing_or_deployed_tenant() -> None:
    async def scenario() -> None:
        async with stack() as s:
            subject, tenant = uuid4(), uuid4()
            results = await asyncio.gather(
                *(
                    bootstrap_synthetic(s.admin, subject, tenant, environment="test")
                    for _ in range(2)
                ),
                return_exceptions=True,
            )
            assert sum(isinstance(result, UUID) for result in results) == 1
            assert sum(isinstance(result, RuntimeError) for result in results) == 1
            with pytest.raises(RuntimeError):
                await bootstrap_synthetic(s.admin, uuid4(), tenant, environment="test")
            with pytest.raises(RuntimeError):
                await bootstrap_synthetic(s.admin, uuid4(), uuid4(), environment="production")
            with pytest.raises(SQLAlchemyError):
                await bootstrap_synthetic(s.runtime, uuid4(), uuid4(), environment="test")
            async with s.admin.connect() as connection:
                assert (
                    await connection.scalar(
                        select(func.count())
                        .select_from(AuditRow)
                        .where(
                            AuditRow.institution_id == tenant,
                            AuditRow.action == "operator.synthetic_bootstrap",
                        )
                    )
                    == 1
                )

    asyncio.run(scenario())


def test_runtime_tenant_lock_privilege_does_not_allow_anchor_reassignment_or_ddl() -> None:
    async def scenario() -> None:
        async with stack() as s:
            with pytest.raises(SQLAlchemyError):
                async with s.runtime.begin() as connection:
                    await connection.execute(
                        text("SELECT set_config('np.institution_id', :tenant, true)"),
                        {"tenant": str(s.tenant)},
                    )
                    await connection.execute(
                        text("UPDATE authz_tenants SET id=:new WHERE id=:old"),
                        {"new": uuid4(), "old": s.tenant},
                    )
            with pytest.raises(SQLAlchemyError):
                async with s.runtime.begin() as connection:
                    await connection.execute(text("CREATE TABLE unapproved_runtime_ddl (id uuid)"))

    asyncio.run(scenario())
