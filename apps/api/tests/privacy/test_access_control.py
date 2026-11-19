from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.privacy.models import (
    DSRCreate,
    DSRType,
    LegalHoldCreate,
    LegalHoldTargetType,
    PrivacyDSRRequestRow,
    PrivacyLegalHoldRow,
    PrivacyPolicyCreate,
)
from neuroproctor.modules.privacy.repository import PrivacyRepository

INSTITUTION_ID = uuid4()
ADMIN_ID = uuid4()
STUDENT_ID = uuid4()
OTHER_STUDENT_ID = uuid4()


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


def setup_privacy_repo(actor_id: UUID, role: str) -> tuple[PrivacyRepository, MagicMock, AsyncMock]:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = actor_id
    tx.principal.role = role
    tx.assignments = [MagicMock(role=role)]
    tx.session.add = MagicMock()
    tx.session.flush = AsyncMock()
    access.transaction.return_value.__aenter__.return_value = tx

    directory_port = AsyncMock()
    attempt_port = AsyncMock()
    enrollment_port = AsyncMock()

    directory_port.get_person_summary.return_value = {
        "id": str(actor_id),
        "kind": "student",
        "display_name": "Test Student",
        "reference": "REF-001",
    }
    enrollment_port.get_subject_enrollment.return_value = {
        "choice": "ENROLLED",
        "assistance_state": "NONE",
    }
    attempt_port.get_subject_attempts.return_value = []
    attempt_port.purge_attempt_media.return_value = "0" * 64
    enrollment_port.purge_biometric_reference.return_value = "1" * 64

    repo = PrivacyRepository(access, directory_port, attempt_port, enrollment_port)
    return repo, access, tx


@pytest.mark.anyio
async def test_student_cannot_create_privacy_policy() -> None:
    repo, _, _ = setup_privacy_repo(STUDENT_ID, "student")
    session = user_session(STUDENT_ID, "student")
    with pytest.raises(ApiError) as exc_info:
        await repo.create_policy(
            session,
            PrivacyPolicyCreate(
                name="Illegal Policy",
                consent_notice_text="Notice text greater than 20 characters.",
            ),
        )
    assert exc_info.value.code == "FORBIDDEN"


@pytest.mark.anyio
async def test_admin_can_create_privacy_policy() -> None:
    repo, _, tx = setup_privacy_repo(ADMIN_ID, "university_admin")
    session = user_session(ADMIN_ID, "university_admin")

    # Mock version query returning 1
    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = 1
    tx.session.execute.return_value = result_mock

    policy = await repo.create_policy(
        session,
        PrivacyPolicyCreate(
            name="Institutional Policy V2",
            retention_days_recording=45,
            consent_notice_text="Notice text greater than 20 characters.",
        ),
    )
    assert policy.version == 2
    assert policy.name == "Institutional Policy V2"
    assert policy.retention_days_recording == 45


@pytest.mark.anyio
async def test_student_cannot_place_legal_hold() -> None:
    repo, _, _ = setup_privacy_repo(STUDENT_ID, "student")
    session = user_session(STUDENT_ID, "student")
    with pytest.raises(ApiError) as exc_info:
        await repo.place_hold(
            session,
            LegalHoldCreate(
                target_type=LegalHoldTargetType.ATTEMPT,
                target_id=uuid4(),
                case_reference="REF-001",
                reason="Reason greater than 5 chars",
            ),
        )
    assert exc_info.value.code == "FORBIDDEN"


@pytest.mark.anyio
async def test_admin_can_place_and_release_legal_hold() -> None:
    repo, _, tx = setup_privacy_repo(ADMIN_ID, "university_admin")
    session = user_session(ADMIN_ID, "university_admin")
    target_id = uuid4()

    hold = await repo.place_hold(
        session,
        LegalHoldCreate(
            target_type=LegalHoldTargetType.ATTEMPT,
            target_id=target_id,
            case_reference="DISCIPLINE-CASE",
            reason="Holding for board review",
        ),
    )
    assert hold.is_active is True
    assert hold.target_id == target_id

    # Mock select for release
    hold_row = PrivacyLegalHoldRow(
        id=hold.id,
        institution_id=INSTITUTION_ID,
        target_type="attempt",
        target_id=target_id,
        case_reference="DISCIPLINE-CASE",
        reason="Holding for board review",
        placed_by=ADMIN_ID,
        is_active=True,
        created_at=datetime.now(UTC),
    )
    mock_res = MagicMock()
    mock_res.scalar_one_or_none.return_value = hold_row
    tx.session.execute.return_value = mock_res

    released = await repo.release_hold(session, hold.id)
    assert released.is_active is False
    assert released.released_by == ADMIN_ID


@pytest.mark.anyio
async def test_student_dsr_self_allowed_other_forbidden() -> None:
    repo, _, _ = setup_privacy_repo(STUDENT_ID, "student")
    session = user_session(STUDENT_ID, "student")

    # Creating for another student raises FORBIDDEN
    with pytest.raises(ApiError) as exc_info:
        await repo.create_dsr(
            session,
            DSRCreate(request_type=DSRType.EXPORT, subject_id=OTHER_STUDENT_ID),
        )
    assert exc_info.value.code == "FORBIDDEN"

    # Creating for self succeeds
    dsr = await repo.create_dsr(
        session,
        DSRCreate(request_type=DSRType.EXPORT, subject_id=STUDENT_ID),
    )
    assert dsr.subject_id == STUDENT_ID
    assert dsr.request_type == DSRType.EXPORT


@pytest.mark.anyio
async def test_admin_process_dsr_export() -> None:
    repo, _, tx = setup_privacy_repo(ADMIN_ID, "university_admin")
    session = user_session(ADMIN_ID, "university_admin")
    dsr_id = uuid4()

    dsr_row = PrivacyDSRRequestRow(
        id=dsr_id,
        institution_id=INSTITUTION_ID,
        subject_id=STUDENT_ID,
        request_type=DSRType.EXPORT.value,
        status="PENDING",
        details={},
        requested_by=STUDENT_ID,
        requested_at=datetime.now(UTC),
    )
    mock_res = MagicMock()
    mock_res.scalar_one_or_none.return_value = dsr_row
    tx.session.execute.return_value = mock_res

    processed = await repo.process_dsr(session, dsr_id, action="approve")
    assert processed.status.value == "COMPLETED"
    assert processed.export_data is not None
    assert processed.export_data["subject_id"] == str(STUDENT_ID)


@pytest.mark.anyio
async def test_admin_process_dsr_erasure_blocked_by_hold() -> None:
    repo, _, tx = setup_privacy_repo(ADMIN_ID, "university_admin")
    session = user_session(ADMIN_ID, "university_admin")
    dsr_id = uuid4()

    dsr_row = PrivacyDSRRequestRow(
        id=dsr_id,
        institution_id=INSTITUTION_ID,
        subject_id=STUDENT_ID,
        request_type=DSRType.ERASURE.value,
        status="PENDING",
        details={},
        requested_by=STUDENT_ID,
        requested_at=datetime.now(UTC),
    )
    mock_res = MagicMock()
    mock_res.scalar_one_or_none.return_value = dsr_row
    tx.session.execute.return_value = mock_res

    # Mock active hold
    repo.has_active_hold = AsyncMock(return_value=True)  # type: ignore[method-assign]

    with pytest.raises(ApiError) as exc_info:
        await repo.process_dsr(session, dsr_id, action="approve")
    assert exc_info.value.code == "LEGAL_HOLD_ACTIVE"
    assert "erasure refused" in exc_info.value.message


@pytest.mark.anyio
async def test_admin_process_dsr_reject() -> None:
    repo, _, tx = setup_privacy_repo(ADMIN_ID, "university_admin")
    session = user_session(ADMIN_ID, "university_admin")
    dsr_id = uuid4()

    dsr_row = PrivacyDSRRequestRow(
        id=dsr_id,
        institution_id=INSTITUTION_ID,
        subject_id=STUDENT_ID,
        request_type=DSRType.ERASURE.value,
        status="PENDING",
        details={},
        requested_by=STUDENT_ID,
        requested_at=datetime.now(UTC),
    )
    mock_res = MagicMock()
    mock_res.scalar_one_or_none.return_value = dsr_row
    tx.session.execute.return_value = mock_res

    processed = await repo.process_dsr(
        session, dsr_id, action="reject", rejection_reason="Missing identification proof"
    )
    assert processed.status.value == "REJECTED"
    assert processed.rejection_reason == "Missing identification proof"
