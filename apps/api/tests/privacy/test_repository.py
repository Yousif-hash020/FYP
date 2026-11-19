from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID, uuid4

import pytest

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.privacy.models import (
    DSRCreate,
    DSRStatus,
    DSRType,
    LegalHoldCreate,
    LegalHoldTargetType,
    PrivacyPolicyCreate,
)
from neuroproctor.modules.privacy.repository import PrivacyRepository


class FakePrincipal:
    def __init__(self, pid: UUID, tenant_id: UUID, role: str = "university_admin") -> None:
        self.id = pid
        self.institution_id = tenant_id
        self.role = role


class FakeAssignment:
    def __init__(self, role: str) -> None:
        self.role = role


class FakeTransaction:
    def __init__(self, principal: FakePrincipal, session: Any) -> None:
        self.principal = principal
        self.assignments = [FakeAssignment(principal.role)]
        self.session = session


class FakeAuthRepository:
    def __init__(self, tenant_id: UUID, admin_id: UUID, role: str = "university_admin") -> None:
        self.tenant_id = tenant_id
        self.admin_id = admin_id
        self.role = role
        self.session: Any = None

    @asynccontextmanager
    async def transaction(self, current: UserSession, write: bool = False) -> Any:
        yield FakeTransaction(FakePrincipal(self.admin_id, self.tenant_id, self.role), self.session)

    async def identity_epoch(self, issuer: str, subject: str) -> int | None:
        return 1

    async def identity_is_active(self, current: UserSession) -> bool:
        return True


class MockSession:
    def __init__(self) -> None:
        self.policies: list[Any] = []
        self.holds: list[Any] = []
        self.dsrs: list[Any] = []
        self.destruction_logs: list[Any] = []

    def add(self, entity: Any) -> None:
        from neuroproctor.modules.privacy.models import (
            PrivacyDestructionLogRow,
            PrivacyDSRRequestRow,
            PrivacyLegalHoldRow,
            PrivacyPolicyRow,
        )

        if isinstance(entity, PrivacyPolicyRow):
            self.policies.append(entity)
        elif isinstance(entity, PrivacyLegalHoldRow):
            self.holds.append(entity)
        elif isinstance(entity, PrivacyDSRRequestRow):
            self.dsrs.append(entity)
        elif isinstance(entity, PrivacyDestructionLogRow):
            self.destruction_logs.append(entity)

    async def flush(self) -> None:
        pass

    async def execute(self, stmt: Any) -> Any:
        # Simple simulated query engine for the unit test
        class MockResult:
            def __init__(self, items: list[Any]) -> None:
                self._items = items

            def scalar_one_or_none(self) -> Any:
                return self._items[0] if self._items else None

            def scalars(self) -> Any:
                class Scalars:
                    def __init__(self, items: list[Any]) -> None:
                        self._items = items

                    def all(self) -> list[Any]:
                        return self._items

                return Scalars(self._items)

        # Inspect statement to return matching rows
        sql_str = str(stmt).lower()
        if "privacy_policies" in sql_str:
            if "version" in sql_str and "order_by" in sql_str:
                active_vers = [p.version for p in self.policies]
                return MockResult([max(active_vers)] if active_vers else [])
            active_pols = [p for p in self.policies if p.is_active]
            return MockResult(active_pols)
        elif "privacy_legal_holds" in sql_str:
            return MockResult([h for h in self.holds])
        elif "privacy_dsr_requests" in sql_str:
            return MockResult([d for d in self.dsrs])
        elif "privacy_destruction_logs" in sql_str:
            return MockResult([dl for dl in self.destruction_logs])
        return MockResult([])


class DummyDirectoryPort:
    async def get_person_summary(self, inst: UUID, pid: UUID) -> dict[str, Any]:
        return {"id": str(pid), "display_name": "Test Student", "status": "active"}

    async def set_supervised_alternative(self, inst: UUID, pid: UUID, enabled: bool) -> None:
        pass

    async def mark_person_erased(self, inst: UUID, pid: UUID) -> None:
        pass


class DummyAttemptPort:
    async def get_subject_attempts(self, inst: UUID, pid: UUID) -> list[dict[str, Any]]:
        return []

    async def purge_attempt_media(self, inst: UUID, aid: UUID) -> str:
        return "0" * 64

    async def purge_attempt_telemetry(self, inst: UUID, aid: UUID) -> str:
        return "1" * 64


class DummyEnrollmentPort:
    async def get_subject_enrollment(self, inst: UUID, pid: UUID) -> dict[str, Any]:
        return {"choice": "ENROLLED"}

    async def purge_biometric_reference(self, inst: UUID, pid: UUID) -> str:
        return "2" * 64


def user_session(actor_id: UUID, role: str) -> UserSession:
    return UserSession(
        session_id=f"sess_{actor_id}",
        csrf_token="csrf_token",  # noqa: S106 -- synthetic test value, never a credential
        issuer="https://auth.univ.edu",
        subject=str(actor_id),
        display_name=f"User {actor_id}",
        email=f"{role}@univ.edu",
        authenticated_at=1700000000,
        expires_at=2000000000,
    )


@pytest.mark.anyio
async def test_repository_policy_create_and_version() -> None:
    tenant_id = uuid4()
    admin_id = uuid4()
    auth_repo = FakeAuthRepository(tenant_id, admin_id, role="university_admin")
    mock_session = MockSession()
    auth_repo.session = mock_session

    repo = PrivacyRepository(
        auth_repo, DummyDirectoryPort(), DummyAttemptPort(), DummyEnrollmentPort()
    )
    session_user = user_session(admin_id, "university_admin")

    policy = await repo.create_policy(
        session_user,
        PrivacyPolicyCreate(
            name="Policy V1",
            retention_days_recording=30,
            consent_notice_text="Standard candidate notice statement.",
        ),
    )
    assert policy.version == 1
    assert policy.name == "Policy V1"
    assert policy.is_active is True


@pytest.mark.anyio
async def test_repository_legal_hold_management() -> None:
    tenant_id = uuid4()
    admin_id = uuid4()
    auth_repo = FakeAuthRepository(tenant_id, admin_id, role="university_admin")
    mock_session = MockSession()
    auth_repo.session = mock_session

    repo = PrivacyRepository(
        auth_repo, DummyDirectoryPort(), DummyAttemptPort(), DummyEnrollmentPort()
    )
    session_user = user_session(admin_id, "university_admin")

    target_id = uuid4()
    hold = await repo.place_hold(
        session_user,
        LegalHoldCreate(
            target_type=LegalHoldTargetType.ATTEMPT,
            target_id=target_id,
            case_reference="REF-2026",
            reason="Investigation pending",
        ),
    )
    assert hold.is_active is True
    assert hold.case_reference == "REF-2026"
    assert hold.placed_by == admin_id

    # Release hold
    released = await repo.release_hold(session_user, hold.id)
    assert released.is_active is False
    assert released.released_by == admin_id


@pytest.mark.anyio
async def test_repository_dsr_permissions() -> None:
    tenant_id = uuid4()
    student_id = uuid4()
    other_student_id = uuid4()
    auth_repo = FakeAuthRepository(tenant_id, student_id, role="student")
    mock_session = MockSession()
    auth_repo.session = mock_session

    repo = PrivacyRepository(
        auth_repo, DummyDirectoryPort(), DummyAttemptPort(), DummyEnrollmentPort()
    )
    session_user = user_session(student_id, "student")

    # Student cannot request DSR for another student
    with pytest.raises(ApiError) as exc_info:
        await repo.create_dsr(
            session_user,
            DSRCreate(request_type=DSRType.EXPORT, subject_id=other_student_id),
        )
    assert exc_info.value.code == "FORBIDDEN"

    # Student can request DSR for self
    dsr = await repo.create_dsr(
        session_user,
        DSRCreate(request_type=DSRType.EXPORT, subject_id=student_id),
    )
    assert dsr.subject_id == student_id
    assert dsr.status == DSRStatus.PENDING
