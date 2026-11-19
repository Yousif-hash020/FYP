"""Tests for role-scoped access control and tenant isolation on reports."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.reports.models import ReportExportRow
from neuroproctor.modules.reports.ports import AttemptReportContext, ExamReportContext
from neuroproctor.modules.reports.repository import ReportRepository

INSTITUTION_ID = uuid4()
EXAM_ID = uuid4()
ATTEMPT_ID = uuid4()
STUDENT_ID = uuid4()
OTHER_STUDENT_ID = uuid4()
PROCTOR_ID = uuid4()
ADMIN_ID = uuid4()
OTHER_USER_ID = uuid4()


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


def setup_repo(actor_id: UUID, role: str) -> tuple[ReportRepository, AsyncMock, AsyncMock]:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = actor_id
    tx.principal.role = role
    tx.assignments = []
    tx.session.add = MagicMock()
    tx.session.flush = AsyncMock()
    access.transaction.return_value.__aenter__.return_value = tx

    exam_access = AsyncMock()
    attempt_access = AsyncMock()
    incident_access = AsyncMock()
    appeals_access = AsyncMock()

    repo = ReportRepository(access, exam_access, attempt_access, incident_access, appeals_access)
    return repo, exam_access, attempt_access


@pytest.mark.anyio
async def test_student_cannot_view_exam_summary_report() -> None:
    repo, exam_access, _ = setup_repo(STUDENT_ID, "student")
    exam_access.get_exam_context.return_value = ExamReportContext(
        exam_id=EXAM_ID,
        title="Physics Exam",
        time_window_start=datetime.now(UTC),
        time_window_end=datetime.now(UTC),
        total_enrolled=100,
    )
    exam_access.is_principal_assigned_to_exam.return_value = False

    with pytest.raises(ApiError) as exc:
        await repo.get_exam_summary_report(user_session(STUDENT_ID, "student"), EXAM_ID)
    assert exc.value.status_code == 403


@pytest.mark.anyio
async def test_unassigned_proctor_cannot_view_exam_summary_report() -> None:
    repo, exam_access, _ = setup_repo(PROCTOR_ID, "proctor")
    exam_access.get_exam_context.return_value = ExamReportContext(
        exam_id=EXAM_ID,
        title="Physics Exam",
        time_window_start=datetime.now(UTC),
        time_window_end=datetime.now(UTC),
        total_enrolled=100,
    )
    exam_access.is_principal_assigned_to_exam.return_value = False  # Not assigned

    with pytest.raises(ApiError) as exc:
        await repo.get_exam_summary_report(user_session(PROCTOR_ID, "proctor"), EXAM_ID)
    assert exc.value.status_code == 403


@pytest.mark.anyio
async def test_student_cannot_view_other_student_attempt_report() -> None:
    repo, exam_access, attempt_access = setup_repo(STUDENT_ID, "student")
    attempt_access.get_attempt_context.return_value = AttemptReportContext(
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        student_id=OTHER_STUDENT_ID,  # Different student!
        student_name="Other Student",
        status="ACTIVE",
        started_at=datetime.now(UTC),
        ended_at=None,
        duration_seconds=100.0,
    )
    exam_access.is_principal_assigned_to_exam.return_value = False

    with pytest.raises(ApiError) as exc:
        await repo.get_attempt_activity_timeline_report(
            user_session(STUDENT_ID, "student"), ATTEMPT_ID
        )
    assert exc.value.status_code == 403


@pytest.mark.anyio
async def test_student_cannot_view_operational_analytics() -> None:
    repo, _, _ = setup_repo(STUDENT_ID, "student")

    with pytest.raises(ApiError) as exc:
        await repo.get_operational_analytics_report(user_session(STUDENT_ID, "student"))
    assert exc.value.status_code == 403


@pytest.mark.anyio
async def test_proctor_cannot_view_operational_analytics() -> None:
    repo, _, _ = setup_repo(PROCTOR_ID, "proctor")

    with pytest.raises(ApiError) as exc:
        await repo.get_operational_analytics_report(user_session(PROCTOR_ID, "proctor"))
    assert exc.value.status_code == 403


@pytest.mark.anyio
async def test_unauthorized_user_cannot_download_export() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.principal.id = OTHER_USER_ID  # Neither requester nor admin
    tx.principal.role = "student"
    tx.assignments = []
    access.transaction.return_value.__aenter__.return_value = tx

    repo = ReportRepository(access, AsyncMock(), AsyncMock(), AsyncMock(), AsyncMock())
    export_id = uuid4()
    export_row = ReportExportRow(
        id=export_id,
        institution_id=INSTITUTION_ID,
        requested_by_id=ADMIN_ID,  # Requested by ADMIN_ID
        report_type="EXAM",
        export_format="JSON",
        status="COMPLETED",
        payload_bytes=b"{}",
        manifest_sha256="c" * 64,
        file_size_bytes=2,
        download_count=0,
        expires_at=datetime.now(UTC) + timedelta(hours=1),
        created_at=datetime.now(UTC),
    )
    tx.session.scalar.return_value = export_row

    with pytest.raises(ApiError) as exc:
        await repo.download_export(user_session(OTHER_USER_ID, "student"), export_id)
    assert exc.value.status_code == 403
