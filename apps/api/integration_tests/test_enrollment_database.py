"""Focused PostgreSQL enrollment checks; all people, approvals and vectors are synthetic."""

from __future__ import annotations

import asyncio
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import SecretBytes
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker

from integration_tests.test_analysis_database import request as model_request
from integration_tests.test_authorization_database import Stack, stack
from integration_tests.test_directory_database import seed_profiles
from neuroproctor.common.errors import ApiError
from neuroproctor.modules.analysis.contracts import ModelManifest
from neuroproctor.modules.authorization.models import AssignmentRow, AuditRow
from neuroproctor.modules.authorization.repository import (
    AuthorizationTransaction,
    SQLAuthorizationRepository,
)
from neuroproctor.modules.directory.eligibility import SQLDirectoryEligibility
from neuroproctor.modules.directory.models import PersonRow
from neuroproctor.modules.enrollment.access import SQLEnrollmentAccess
from neuroproctor.modules.enrollment.api_contracts import EnrollmentPolicy, EnrollmentView
from neuroproctor.modules.enrollment.models import EnrollmentRow, EventRow, PolicyRow, ReferenceRow
from neuroproctor.modules.enrollment.quality import QualityCapability, ReferenceCandidate
from neuroproctor.modules.enrollment.repository import EnrollmentRepository
from neuroproctor.modules.enrollment.sealing import TemplateSealer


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
    if label is not None:
        current = s.sessions[label]
        headers = {"Cookie": f"np_session={current.session_id}", "Origin": origin}
        if csrf:
            headers["X-CSRF-Token"] = current.csrf_token
    return await s.client.request(method, "/api/v1/enrollment" + path, json=body, headers=headers)


def command(revision: int) -> dict[str, object]:
    return {"command_id": str(uuid4()), "expected_revision": revision}


def policy_body(version: int, *, enabled: bool = True) -> dict[str, object]:
    return {
        "command_id": str(uuid4()),
        "expected_version": version,
        "notice_text": "Synthetic identity reference notice with an assisted alternative.",
        "enabled": enabled,
        "processing_basis_approval_sha256": "a" * 64 if enabled else None,
        "approved_until": (datetime.now(UTC) + timedelta(hours=1)).isoformat() if enabled else None,
        "choice_valid_seconds": 300,
        "reference_valid_seconds": 300,
    }


def biometric_choice(policy: EnrollmentPolicy, revision: int) -> dict[str, object]:
    return {
        **command(revision),
        "choice": "BIOMETRIC",
        "policy_version": policy.version,
        "notice_version": policy.notice_version,
        "notice_sha256": policy.notice_sha256,
    }


async def publish(s: Stack, version: int = 0) -> EnrollmentPolicy:
    response = await request(s, "university_admin", "POST", "/policies", policy_body(version))
    assert response.status_code == 201, response.text
    return EnrollmentPolicy.model_validate(response.json())


def view(response: httpx.Response) -> EnrollmentView:
    assert response.status_code == 200, response.text
    value = EnrollmentView.model_validate(response.json())
    assert value.capture_available is False
    assert value.eligibility.biometric_capture_eligible is False
    assert value.eligibility.quality == "NOT_ANALYZED"
    return value


def test_policy_notice_choice_authority_and_request_guards() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            assert (await request(s, None, "GET", "/me")).status_code == 401
            assert (await request(s, "unprovisioned", "GET", "/me")).status_code == 403
            assert (await request(s, "student", "GET", "/policy")).json() is None
            initial = view(await request(s, "student", "GET", "/me"))
            assert initial.student_id == s.ids["student"]
            assert initial.revision == 0 and initial.choice is None and initial.policy is None
            assert initial.eligibility.assisted_alternative_available is True

            for label in ("invigilator", "reviewer", "exam_admin"):
                assert (await request(s, label, "GET", "/policy")).status_code == 403
                assert (await request(s, label, "GET", "/me")).status_code == 403
                assert (
                    await request(s, label, "POST", "/policies", policy_body(0))
                ).status_code == 403
            assert (await request(s, "university_admin", "GET", "/me")).status_code == 403
            assert (
                await request(s, "student", "POST", "/policies", policy_body(0))
            ).status_code == 403

            guarded_mutations = [
                ("university_admin", "/policies", policy_body(0)),
                ("student", "/choices", {**command(0), "choice": "ASSISTED"}),
                ("student", "/withdraw", command(0)),
                ("student", "/assistance", command(0)),
                (
                    "university_admin",
                    f"/students/{s.ids['student']}/assistance",
                    {**command(0), "decision": "APPROVED", "reason": "IN_PERSON_CHECK"},
                ),
                ("student", f"/references/{uuid4()}/delete", command(0)),
            ]
            for label, path, body in guarded_mutations:
                missing_csrf = await request(s, label, "POST", path, body, csrf=False)
                assert missing_csrf.status_code == 403
                assert missing_csrf.json()["code"] == "CSRF_INVALID"
                wrong_origin = await request(
                    s, label, "POST", path, body, origin="https://synthetic-evil.invalid"
                )
                assert wrong_origin.status_code == 403
                assert wrong_origin.json()["code"] == "ORIGIN_DENIED"

            disabled = await request(
                s, "university_admin", "POST", "/policies", policy_body(0, enabled=False)
            )
            assert disabled.status_code == 201, disabled.text
            disabled_policy = EnrollmentPolicy.model_validate(disabled.json())
            assert disabled_policy.enabled is False
            assert (
                await request(
                    s, "student", "POST", "/choices", biometric_choice(disabled_policy, 0)
                )
            ).status_code == 409
            policy = await publish(s, disabled_policy.version)
            assert policy.processing_basis_recorded is True
            assert policy.approval_status == "DECLARED_BY_INSTITUTION_NOT_LEGAL_VERIFICATION"
            assert (await request(s, "student", "GET", "/policy")).json() == policy.model_dump(
                mode="json"
            )
            assert (await request(s, "foreign_admin", "GET", "/policy")).json() is None
            assert (
                await request(s, "university_admin", "POST", "/policies", policy_body(0))
            ).status_code == 409
            assert (
                await request(
                    s,
                    "university_admin",
                    "POST",
                    "/policies",
                    {**policy_body(policy.version), "enabled": "true"},
                )
            ).status_code == 422

            current_choice = biometric_choice(policy, 0)
            for override in (
                {"notice_sha256": "b" * 64},
                {"notice_version": policy.notice_version + 1},
                {"policy_version": policy.version + 1},
            ):
                assert (
                    await request(s, "student", "POST", "/choices", {**current_choice, **override})
                ).status_code == 409
            for invalid_input in (
                {"expected_revision": "0"},
                {"student_id": str(s.ids["other_student"])},
                {"institution_id": str(s.foreign_tenant)},
                {"embedding": [0.25] * 16},
            ):
                assert (
                    await request(
                        s, "student", "POST", "/choices", {**current_choice, **invalid_input}
                    )
                ).status_code == 422
            chosen = view(await request(s, "student", "POST", "/choices", current_choice))
            assert chosen.choice == "BIOMETRIC" and chosen.revision == 1
            assert chosen.eligibility.reason == "MODEL_NOT_CONFIGURED"
            assert chosen.references == []
            retried = view(await request(s, "student", "POST", "/choices", current_choice))
            assert retried.revision == chosen.revision
            other = view(await request(s, "other_student", "GET", "/me"))
            assert other.choice is None and other.revision == 0

            replacement = await publish(s, policy.version)
            invalidated = view(await request(s, "student", "GET", "/me"))
            assert invalidated.policy == replacement
            assert invalidated.eligibility.reason == "CURRENT_CHOICE_REQUIRED"
            assert (
                await request(s, "student", "POST", "/choices", biometric_choice(policy, 1))
            ).status_code == 409
            assert (
                await request(s, "student", "POST", "/choices", biometric_choice(replacement, 0))
            ).status_code == 409

            async with async_sessionmaker(s.admin)() as db, db.begin():
                profile = await db.get(PersonRow, s.ids["other_student"])
                assert profile is not None
                profile.status = "archived"
                role = await db.get(AssignmentRow, s.roles["student"])
                assert role is not None
                role.revoked = True
            archived = await request(s, "other_student", "GET", "/me")
            assert archived.status_code == 409
            assert archived.json()["code"] == "STUDENT_NOT_ELIGIBLE"
            assert (await request(s, "student", "GET", "/me")).status_code == 403

    asyncio.run(scenario())


def test_assistance_is_independent_bounded_authorized_and_withdrawable() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            requested = view(await request(s, "student", "POST", "/assistance", command(0)))
            assert requested.policy is None and requested.choice is None
            assert requested.revision == 1 and requested.assistance_state == "REQUESTED"
            assert requested.eligibility.assisted_alternative_available is True
            for label in ("student", "invigilator", "reviewer", "exam_admin"):
                assert (await request(s, label, "GET", "/assistance")).status_code == 403
                assert (
                    await request(
                        s,
                        label,
                        "POST",
                        f"/students/{s.ids['student']}/assistance",
                        {**command(1), "decision": "APPROVED", "reason": "IN_PERSON_CHECK"},
                    )
                ).status_code == 403
            listed = await request(s, "university_admin", "GET", "/assistance?limit=1&offset=0")
            assert listed.status_code == 200, listed.text
            assert listed.json()["limit"] == 1 and listed.json()["offset"] == 0
            assert listed.json()["items"] == [
                {
                    "student_id": str(s.ids["student"]),
                    "revision": 1,
                    "state": "REQUESTED",
                    "requested_at": listed.json()["items"][0]["requested_at"],
                }
            ]
            assert (await request(s, "foreign_admin", "GET", "/assistance")).json()["items"] == []
            assert (
                await request(s, "university_admin", "GET", "/assistance?limit=101")
            ).status_code == 422
            decision = {**command(1), "decision": "APPROVED", "reason": "APPROVED_ALTERNATIVE"}
            assert (
                await request(
                    s, "foreign_admin", "POST", f"/students/{s.ids['student']}/assistance", decision
                )
            ).status_code == 404
            approved = view(
                await request(
                    s,
                    "university_admin",
                    "POST",
                    f"/students/{s.ids['student']}/assistance",
                    decision,
                )
            )
            assert approved.revision == 2 and approved.assistance_state == "APPROVED"
            assert approved.assistance_reason == "APPROVED_ALTERNATIVE"
            own = view(await request(s, "student", "GET", "/me"))
            assert own.assistance_state == "APPROVED" and own.capture_available is False
            assisted = view(
                await request(
                    s, "student", "POST", "/choices", {**command(2), "choice": "ASSISTED"}
                )
            )
            assert assisted.choice == "ASSISTED"
            assert assisted.eligibility.reason == "ASSISTED_OR_DECLINED"
            withdrawn = view(
                await request(s, "student", "POST", "/withdraw", command(assisted.revision))
            )
            assert withdrawn.withdrawn_at is not None
            assert withdrawn.eligibility.reason == "CHOICE_WITHDRAWN"
            assert withdrawn.eligibility.assisted_alternative_available is True
            renewed = view(
                await request(s, "student", "POST", "/assistance", command(withdrawn.revision))
            )
            assert renewed.assistance_state == "REQUESTED"
            assert renewed.eligibility.assisted_alternative_available is True
            assert renewed.references == []

            # A failed audit must also roll back the enrollment mutation.
            async with s.admin.begin() as db:
                await db.execute(text("REVOKE INSERT ON authz_audit FROM neuroproctor_app"))
            try:
                failed = await request(s, "student", "POST", "/withdraw", command(renewed.revision))
                assert failed.status_code == 503, failed.text
                assert failed.json()["code"] == "AUTHORIZATION_UNAVAILABLE"
            finally:
                async with s.admin.begin() as db:
                    await db.execute(text("GRANT INSERT ON authz_audit TO neuroproctor_app"))
            after_failure = view(await request(s, "student", "GET", "/me"))
            assert after_failure.revision == renewed.revision
            assert after_failure.assistance_state == renewed.assistance_state
            async with async_sessionmaker(s.admin)() as db:
                actions = list(
                    await db.scalars(
                        select(AuditRow.action).where(
                            AuditRow.institution_id == s.tenant,
                            AuditRow.action.like("enrollment.%"),
                        )
                    )
                )
            assert {
                "enrollment.assistance",
                "enrollment.assist_decision",
                "enrollment.choice",
                "enrollment.withdraw",
            } <= set(actions)

    asyncio.run(scenario())


class SyntheticQualityPort:
    """Explicit persistence fixture; this supplies no model execution or quality evidence."""

    def __init__(self, tenant: UUID, revision: UUID):
        self.tenant = tenant
        self.capability = QualityCapability(model_revision=revision, dimensions=16)

    async def current(self, tx: AuthorizationTransaction) -> QualityCapability | None:
        return self.capability if tx.principal.institution_id == self.tenant else None

    async def validate(self, tx: AuthorizationTransaction, candidate: ReferenceCandidate) -> bool:
        return (
            tx.principal.institution_id == self.tenant
            and candidate.model_revision == self.capability.model_revision
            and len(candidate.values) == self.capability.dimensions
            and candidate.outcome == "GOOD"
        )


async def synthetic_model(s: Stack) -> UUID:
    # The registry stores deliberately synthetic metadata in QUARANTINED state.
    # The injected quality port tests persistence only; it grants no ML acceptance.
    manifest = ModelManifest(
        schema_version="1",
        revision=uuid4(),
        task="face_verification",
        format="safetensors",
        artifact_sha256="1" * 64,
        artifact_bytes=16,
        config_sha256="2" * 64,
        dataset_manifest_sha256="3" * 64,
        license_expression="LicenseRef-Software-Fixture",
        provenance_sha256="4" * 64,
        labels=("synthetic",),
    )
    registered = await model_request(
        s,
        "university_admin",
        "POST",
        "",
        {
            "command_id": str(uuid4()),
            "quarantine_id": str(uuid4()),
            "manifest": manifest.model_dump(mode="json"),
        },
    )
    assert registered.status_code == 200, registered.text
    assert registered.json()["status"] == "QUARANTINED"
    return manifest.revision


def test_private_encrypted_references_isolation_expiry_delete_and_forced_rls() -> None:
    async def scenario() -> None:
        async with stack() as s:
            await seed_profiles(s)
            policy = await publish(s)
            chosen = view(
                await request(s, "student", "POST", "/choices", biometric_choice(policy, 0))
            )
            model = await synthetic_model(s)
            access = SQLAuthorizationRepository(s.runtime)
            sealer = TemplateSealer(SecretBytes(secrets.token_bytes(32)))
            repo = EnrollmentRepository(
                access,
                SQLEnrollmentAccess(SQLDirectoryEligibility()),
                sealer,
                SyntheticQualityPort(s.tenant, model),
            )
            s.app.state.enrollment_repository = repo
            student = s.sessions["student"]
            candidate = ReferenceCandidate(
                command_id=uuid4(),
                expected_revision=chosen.revision,
                model_revision=model,
                values=(0.25,) * 16,
                expires_at=datetime.now(UTC) + timedelta(seconds=2),
                outcome="GOOD",
            )
            low_quality = candidate.model_copy(update={"outcome": "LOW_QUALITY"})
            with pytest.raises(ApiError):
                await repo.store_reference(student, low_quality, uuid4())
            stored = await repo.store_reference(student, candidate, uuid4())
            assert stored.state == "ACTIVE" and stored.model_revision == model
            assert await repo.open_reference(student, stored.id, uuid4()) == candidate.values
            for label in ("other_student", "foreign_admin"):
                with pytest.raises(ApiError):
                    await repo.open_reference(s.sessions[label], stored.id, uuid4())
            public = await request(s, "student", "GET", "/me")
            assert public.status_code == 200 and public.json()["capture_available"] is False
            assert "ciphertext" not in public.text and "nonce" not in public.text
            assert "values" not in public.text and "embedding" not in public.text
            async with async_sessionmaker(s.admin)() as db:
                row = await db.get(ReferenceRow, stored.id)
                assert row is not None and row.ciphertext is not None and row.nonce is not None
                assert len(row.nonce) == 12 and len(row.ciphertext) == 16 * 4 + 16
                assert row.ciphertext != b"\x3e\x80\x00\x00" * 16

            tables = (PolicyRow, EnrollmentRow, ReferenceRow, EventRow)
            async with s.admin.connect() as connection:
                security = (
                    await connection.execute(
                        text(
                            "SELECT relrowsecurity, relforcerowsecurity FROM pg_class "
                            "WHERE relname IN ('enrollment_policies', 'enrollment_records', "
                            "'enrollment_references', 'enrollment_events')"
                        )
                    )
                ).all()
                assert len(security) == 4 and all(
                    enabled and forced for enabled, forced in security
                )
            async with s.runtime.begin() as connection:
                for table in tables:
                    assert await connection.scalar(select(func.count()).select_from(table)) == 0
            async with s.runtime.begin() as connection:
                await connection.execute(
                    text("SELECT set_config('np.institution_id', :id, true)"), {"id": str(s.tenant)}
                )
                assert await connection.scalar(select(func.count()).select_from(ReferenceRow)) == 1
            async with s.runtime.begin() as connection:
                await connection.execute(
                    text("SELECT set_config('np.institution_id', :id, true)"),
                    {"id": str(s.foreign_tenant)},
                )
                assert await connection.scalar(select(func.count()).select_from(ReferenceRow)) == 0
            async with s.runtime.begin() as connection:
                assert await connection.scalar(select(func.count()).select_from(ReferenceRow)) == 0
            with pytest.raises(SQLAlchemyError):
                async with async_sessionmaker(s.admin)() as db, db.begin():
                    db.add(
                        EnrollmentRow(institution_id=s.foreign_tenant, student_id=s.ids["student"])
                    )
            with pytest.raises(SQLAlchemyError):
                async with s.admin.begin() as connection:
                    await connection.execute(
                        text("UPDATE enrollment_references SET student_id=:student WHERE id=:id"),
                        {"student": s.ids["other_student"], "id": stored.id},
                    )

            await asyncio.sleep(
                max(0, (candidate.expires_at - datetime.now(UTC)).total_seconds()) + 0.1
            )
            expired_response = await request(s, "student", "GET", "/me")
            assert expired_response.status_code == 200, expired_response.text
            expired = EnrollmentView.model_validate(expired_response.json())
            assert next(ref for ref in expired.references if ref.id == stored.id).state == "EXPIRED"
            with pytest.raises(ApiError):
                await repo.open_reference(student, stored.id, uuid4())
            async with async_sessionmaker(s.admin)() as db:
                row = await db.get(ReferenceRow, stored.id)
                assert row is not None and row.ciphertext is None and row.nonce is None

            next_candidate = candidate.model_copy(
                update={
                    "command_id": uuid4(),
                    "expected_revision": expired.revision,
                    "expires_at": datetime.now(UTC) + timedelta(seconds=60),
                }
            )
            removable = await repo.store_reference(student, next_candidate, uuid4())
            current_response = await request(s, "student", "GET", "/me")
            current = EnrollmentView.model_validate(current_response.json())
            assert (
                await request(
                    s,
                    "other_student",
                    "POST",
                    f"/references/{removable.id}/delete",
                    command(0),
                )
            ).status_code == 404
            deleted_response = await request(
                s,
                "student",
                "POST",
                f"/references/{removable.id}/delete",
                command(current.revision),
            )
            assert deleted_response.status_code == 200, deleted_response.text
            deleted = EnrollmentView.model_validate(deleted_response.json())
            assert (
                next(ref for ref in deleted.references if ref.id == removable.id).state == "DELETED"
            )
            with pytest.raises(ApiError):
                await repo.open_reference(student, removable.id, uuid4())

            withdraw_candidate = next_candidate.model_copy(
                update={"command_id": uuid4(), "expected_revision": deleted.revision}
            )
            revocable = await repo.store_reference(student, withdraw_candidate, uuid4())
            before_withdraw = EnrollmentView.model_validate(
                (await request(s, "student", "GET", "/me")).json()
            )
            withdrawn = view(
                await request(s, "student", "POST", "/withdraw", command(before_withdraw.revision))
            )
            assert withdrawn.eligibility.reason == "CHOICE_WITHDRAWN"
            with pytest.raises(ApiError):
                await repo.open_reference(student, revocable.id, uuid4())
            async with async_sessionmaker(s.admin)() as db:
                for reference_id in (removable.id, revocable.id):
                    row = await db.get(ReferenceRow, reference_id)
                    assert row is not None and row.ciphertext is None and row.nonce is None
                actions = list(
                    await db.scalars(
                        select(AuditRow.action).where(
                            AuditRow.institution_id == s.tenant,
                            AuditRow.object_id.in_((stored.id, removable.id, revocable.id)),
                        )
                    )
                )
                student_actions = set(
                    await db.scalars(
                        select(AuditRow.action).where(
                            AuditRow.institution_id == s.tenant,
                            AuditRow.object_id == s.ids["student"],
                        )
                    )
                )
            assert {
                "enrollment.reference_store",
                "enrollment.reference_read",
                "enrollment.reference_delete",
            } <= set(actions)
            assert {"enrollment.expire", "enrollment.withdraw"} <= student_actions

    asyncio.run(scenario())
