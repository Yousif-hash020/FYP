"""Seed permanent local demo users into Keycloak and PostgreSQL."""

from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import create_async_engine

from local_database import ROOT, database_url, local_environment
from neuroproctor.modules.authorization.models import (
    AssignmentRow,
    PrincipalRow,
    TenantRow,
)
from neuroproctor.modules.directory.models import InstitutionRow, PersonRow
from neuroproctor.modules.exams.models import ExamRow

ISSUER = "http://localhost:8081/realms/neuroproctor"
TENANT_ID = UUID("e0000000-0000-0000-0000-000000000001")
EXAM_ID = UUID("e0000000-0000-0000-0000-000000000010")

DEMO_USERS = [
    {
        "username": "admin",
        "password": "Password123!",
        "firstName": "University",
        "lastName": "Administrator",
        "email": "admin@neuroproctor.edu",
        "role": "university_admin",
        "person_kind": "staff",
        "person_ref": "ADMIN-001",
    },
    {
        "username": "invigilator",
        "password": "Password123!",
        "firstName": "Chief",
        "lastName": "Invigilator",
        "email": "invigilator@neuroproctor.edu",
        "role": "invigilator",
        "person_kind": "staff",
        "person_ref": "INVIG-001",
    },
    {
        "username": "student",
        "password": "Password123!",
        "firstName": "Alex",
        "lastName": "Student",
        "email": "student@neuroproctor.edu",
        "role": "student",
        "person_kind": "student",
        "person_ref": "STU-001",
    },
]


def identity_key(issuer: str, subject: str) -> str:
    return hashlib.sha256(f"{issuer}\0{subject}".encode()).hexdigest()


async def seed_keycloak(env_values: dict[str, str]) -> dict[str, str]:
    keycloak_ids = {}
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8081", timeout=15) as client:
        # Get admin token
        token_res = await client.post(
            "/realms/master/protocol/openid-connect/token",
            data={
                "grant_type": "password",
                "client_id": "admin-cli",
                "username": env_values["NEUROPROCTOR_KEYCLOAK_ADMIN"],
                "password": env_values["NEUROPROCTOR_KEYCLOAK_ADMIN_PASSWORD"],
            },
        )
        token_res.raise_for_status()
        token = token_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Query existing users in realm
        existing_res = await client.get("/admin/realms/neuroproctor/users", headers=headers)
        existing_users = {u["username"]: u["id"] for u in existing_res.json()}

        for user_def in DEMO_USERS:
            uname = user_def["username"]
            if uname in existing_users:
                user_id = existing_users[uname]
                # Reset password to ensure known state
                await client.put(
                    f"/admin/realms/neuroproctor/users/{user_id}/reset-password",
                    headers=headers,
                    json={"type": "password", "value": user_def["password"], "temporary": False},
                )
            else:
                create_res = await client.post(
                    "/admin/realms/neuroproctor/users",
                    headers=headers,
                    json={
                        "username": uname,
                        "enabled": True,
                        "firstName": user_def["firstName"],
                        "lastName": user_def["lastName"],
                        "email": user_def["email"],
                        "emailVerified": True,
                        "credentials": [
                            {"type": "password", "value": user_def["password"], "temporary": False}
                        ],
                    },
                )
                create_res.raise_for_status()
                user_id = create_res.headers["location"].rsplit("/", 1)[1]
            keycloak_ids[uname] = user_id
            print(f"Keycloak user '{uname}' ready with ID: {user_id}")
    return keycloak_ids


async def seed_database(env_values: dict[str, str], keycloak_ids: dict[str, str]) -> None:
    db_url = database_url(env_values, env_values["NEUROPROCTOR_POSTGRES_DB"])
    engine = create_async_engine(db_url, hide_parameters=True)

    async with engine.begin() as conn:
        # 1. Ensure Tenant exists
        tenant_exists = await conn.scalar(select(TenantRow.id).where(TenantRow.id == TENANT_ID))
        if not tenant_exists:
            await conn.execute(
                text("INSERT INTO authz_tenants (id, created_at) VALUES (:id, :now)").bindparams(
                    id=TENANT_ID, now=datetime.now(UTC)
                )
            )
            print(f"Provisioned Tenant: {TENANT_ID}")

        # 2. Ensure Directory Institution exists
        inst_exists = await conn.scalar(
            select(InstitutionRow.id).where(InstitutionRow.id == TENANT_ID)
        )
        if not inst_exists:
            await conn.execute(
                text(
                    "INSERT INTO directory_institutions (id, code, display_name, revision) "
                    "VALUES (:id, :code, :name, 1)"
                ).bindparams(
                    id=TENANT_ID, code="TECH-UNIV", name="Global Institute of Technology"
                )
            )
            print("Provisioned Institution: Global Institute of Technology (TECH-UNIV)")

        # 3. Provision Principals, Assignments & People
        principal_ids = {}
        for user_def in DEMO_USERS:
            uname = user_def["username"]
            k_id = keycloak_ids[uname]
            fprint = identity_key(ISSUER, k_id)

            p_id = await conn.scalar(
                select(PrincipalRow.id).where(PrincipalRow.identity_key == fprint)
            )
            if not p_id:
                new_pid = uuid4()
                await conn.execute(
                    text(
                        "INSERT INTO authz_principals (id, institution_id, identity_key, status, sessions_revoked_before_ms, sessions_epoch, created_at) "
                        "VALUES (:id, :inst, :key, 'active', 0, 0, :now)"
                    ).bindparams(id=new_pid, inst=TENANT_ID, key=fprint, now=datetime.now(UTC))
                )
                p_id = new_pid
                print(f"Created Principal for '{uname}': {p_id}")
            principal_ids[uname] = p_id

            # Ensure Assignment
            assign_exists = await conn.scalar(
                select(AssignmentRow.id).where(
                    AssignmentRow.institution_id == TENANT_ID,
                    AssignmentRow.principal_id == p_id,
                    AssignmentRow.role == user_def["role"],
                    AssignmentRow.scope_type == "institution",
                    AssignmentRow.scope_id == TENANT_ID,
                )
            )
            if not assign_exists:
                await conn.execute(
                    text(
                        "INSERT INTO authz_assignments (id, institution_id, principal_id, role, scope_type, scope_id, revoked, created_at) "
                        "VALUES (:id, :inst, :pid, :role, 'institution', :inst, false, :now)"
                    ).bindparams(
                        id=uuid4(), inst=TENANT_ID, pid=p_id, role=user_def["role"], now=datetime.now(UTC)
                    )
                )
                print(f"Assigned role '{user_def['role']}' to '{uname}'")

            # Ensure Directory Person
            person_exists = await conn.scalar(
                select(PersonRow.id).where(
                    PersonRow.institution_id == TENANT_ID, PersonRow.id == p_id
                )
            )
            if not person_exists:
                await conn.execute(
                    text(
                        "INSERT INTO directory_people (id, institution_id, kind, display_name, reference, status, revision, created_at) "
                        "VALUES (:pid, :inst, :kind, :name, :ref, 'active', 1, :now)"
                    ).bindparams(
                        pid=p_id,
                        inst=TENANT_ID,
                        kind=user_def["person_kind"],
                        name=f"{user_def['firstName']} {user_def['lastName']}",
                        ref=user_def["person_ref"],
                        now=datetime.now(UTC),
                    )
                )
                print(f"Created Directory Person for '{uname}'")

        # 4. Seed sample Exam for demonstration
        exam_exists = await conn.scalar(select(ExamRow.id).where(ExamRow.id == EXAM_ID))
        if not exam_exists:
            now = datetime.now(UTC)
            policy_data = {
                "verification": {
                    "enabled": False,
                    "notice_text": "Standard identity verification protocol.",
                    "cadence_seconds": 300,
                    "cooldown_seconds": 15,
                    "max_attempts": 3,
                    "request_ttl_seconds": 30,
                },
                "presentation_attack": {
                    "enabled": False,
                    "notice_text": "Standard presentation attack detection policy.",
                    "cadence_seconds": 300,
                    "cooldown_seconds": 15,
                    "max_attempts": 3,
                    "request_ttl_seconds": 30,
                },
            }
            # Insert ExamRow first (fk_exams_current_policy is DEFERRED)
            await conn.execute(
                text(
                    "INSERT INTO exams_exams (id, institution_id, title, course, start_at, end_at, status, revision, policy_version) "
                    "VALUES (:eid, :inst, :title, :course, :start, :end, 'published', 1, 1)"
                ).bindparams(
                    eid=EXAM_ID,
                    inst=TENANT_ID,
                    title="CS401: Advanced Distributed Systems",
                    course="Computer Science",
                    start=now - timedelta(hours=1),
                    end=now + timedelta(hours=3),
                )
            )
            # Insert PolicyRow
            await conn.execute(
                text(
                    "INSERT INTO exams_policies (institution_id, exam_id, version, policy, created_at) "
                    "VALUES (:inst, :eid, 1, CAST(:policy AS jsonb), :now)"
                ).bindparams(
                    inst=TENANT_ID,
                    eid=EXAM_ID,
                    policy=json.dumps(policy_data),
                    now=now,
                )
            )
            # Enroll the student
            student_pid = principal_ids["student"]
            await conn.execute(
                text(
                    "INSERT INTO exams_enrollments (institution_id, exam_id, principal_id) "
                    "VALUES (:inst, :eid, :pid)"
                ).bindparams(inst=TENANT_ID, eid=EXAM_ID, pid=student_pid)
            )
            print("Provisioned sample Exam 'CS401: Advanced Distributed Systems' and enrolled student.")

    await engine.dispose()
    print("Database demo seed complete!")


async def main() -> None:
    env_values = local_environment()
    keycloak_ids = await seed_keycloak(env_values)
    await seed_database(env_values, keycloak_ids)


if __name__ == "__main__":
    asyncio.run(main())
