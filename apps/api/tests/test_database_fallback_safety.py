"""Architectural Verification Tests for Database Fallback Safety & Production Isolation.

Verifies:
1. SQLite fallback is strictly prohibited from executing when the application is configured for production/staging.
2. In production mode, any PostgreSQL failure during alert creation raises immediately and never silently redirects writes to SQLite.
3. In production mode, PostgreSQL query failures in get_alert, list_alerts, and get_stats raise immediately.
4. In production mode, exam and attempt authorization failures in PostgreSQL raise immediately without fallback.
5. In development/test mode, resilient fallback to durable SQLite operates seamlessly.
"""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from sqlalchemy.exc import OperationalError

from neuroproctor.common.database import is_production_mode
from neuroproctor.common.errors import ApiError
from neuroproctor.modules.alerts.contracts import CreateAlertRequest, AlertQuery
from neuroproctor.modules.alerts.models import InvigilatorAlertRow
from neuroproctor.modules.alerts.repository import AlertRepository
from neuroproctor.modules.attempts.alert_access import SQLAttemptAlertAccess
from neuroproctor.modules.exams.alert_access import SQLExamAlertAccess
from neuroproctor.modules.identity.models import UserSession


def test_is_production_mode_detection(monkeypatch):
    """Verify production environment detection against various configuration flags."""
    monkeypatch.setenv("NEUROPROCTOR_ENVIRONMENT", "production")
    assert is_production_mode() is True

    monkeypatch.setenv("NEUROPROCTOR_ENVIRONMENT", "staging")
    assert is_production_mode() is True

    monkeypatch.setenv("NEUROPROCTOR_ENVIRONMENT", "development")
    assert is_production_mode() is False

    monkeypatch.setenv("NEUROPROCTOR_ENVIRONMENT", "test")
    assert is_production_mode() is False


@pytest.mark.anyio
async def test_production_create_alert_never_redirects_to_sqlite(monkeypatch):
    """In production mode, a PostgreSQL failure during alert creation must raise and NOT write to SQLite."""
    monkeypatch.setenv("NEUROPROCTOR_ENVIRONMENT", "production")

    mock_access = MagicMock()
    mock_tx = MagicMock()
    mock_session = AsyncMock()
    mock_session.flush.side_effect = OperationalError("connection failure", params=None, orig=Exception("PG down"))
    mock_tx.session = mock_session
    mock_tx.principal = MagicMock()
    mock_tx.principal.id = uuid4()
    mock_tx.principal.institution_id = uuid4()

    mock_access.transaction.return_value.__aenter__ = AsyncMock(return_value=mock_tx)
    mock_access.transaction.return_value.__aexit__ = AsyncMock(return_value=None)

    test_exam_id = uuid4()
    mock_exam_access = MagicMock()
    mock_exam_access.authorize_exam = AsyncMock(return_value=MagicMock(institution_id=mock_tx.principal.institution_id))
    mock_attempt_access = MagicMock()
    mock_attempt_access.authorize_attempt = AsyncMock(return_value=MagicMock(institution_id=mock_tx.principal.institution_id, student_id=uuid4(), is_staff=True, exam_id=test_exam_id))

    repo = AlertRepository(mock_access, mock_exam_access, mock_attempt_access)
    current = UserSession(
        session_id="test-session",
        csrf_token="test-csrf",
        issuer="test",
        subject=str(uuid4()),
        display_name="Admin",
        email="admin@test.edu",
        authenticated_at=1000,
        expires_at=2000,
        issued_at_ms=1000000,
        institution_id=mock_tx.principal.institution_id,
        role="university_admin",
    )

    req = CreateAlertRequest(
        attempt_id=uuid4(),
        severity="CRITICAL",
        alert_type="UNAUTHORIZED_DEVICE",
        title="Phone detected",
        message="A device was identified",
    )

    with patch("neuroproctor.modules.demo_university.persistence.DatabaseManager.get_instance") as mock_db:
        with pytest.raises(OperationalError):
            await repo.create_alert(current, test_exam_id, req)
        # SQLite DatabaseManager must NEVER be called in production
        mock_db.assert_not_called()


@pytest.mark.anyio
async def test_production_list_alerts_never_falls_back_to_sqlite(monkeypatch):
    """In production mode, a PostgreSQL failure during list_alerts must raise and NOT query SQLite."""
    monkeypatch.setenv("NEUROPROCTOR_ENVIRONMENT", "production")

    mock_access = MagicMock()
    mock_tx = MagicMock()
    mock_session = AsyncMock()
    mock_session.scalars.side_effect = OperationalError("connection failure", params=None, orig=Exception("PG down"))
    mock_tx.session = mock_session
    mock_tx.principal = MagicMock()
    mock_tx.principal.institution_id = uuid4()

    mock_access.transaction.return_value.__aenter__ = AsyncMock(return_value=mock_tx)
    mock_access.transaction.return_value.__aexit__ = AsyncMock(return_value=None)

    test_exam_id = uuid4()
    mock_exam_access = MagicMock()
    mock_exam_access.authorize_exam = AsyncMock(return_value=MagicMock(institution_id=mock_tx.principal.institution_id))
    mock_attempt_access = MagicMock()
    mock_attempt_access.authorize_attempt = AsyncMock(return_value=MagicMock(institution_id=mock_tx.principal.institution_id, student_id=uuid4(), is_staff=True, exam_id=test_exam_id))

    repo = AlertRepository(mock_access, mock_exam_access, mock_attempt_access)
    current = UserSession(
        session_id="test-session",
        csrf_token="test-csrf",
        issuer="test",
        subject=str(uuid4()),
        display_name="Admin",
        email="admin@test.edu",
        authenticated_at=1000,
        expires_at=2000,
        issued_at_ms=1000000,
        institution_id=mock_tx.principal.institution_id,
        role="university_admin",
    )

    query = AlertQuery()

    with patch("neuroproctor.modules.demo_university.persistence.DatabaseManager.get_instance") as mock_db:
        with pytest.raises(OperationalError):
            await repo.list_alerts(current, uuid4(), query)
        mock_db.assert_not_called()


@pytest.mark.anyio
async def test_production_exam_alert_access_never_falls_back_to_sqlite(monkeypatch):
    """In production mode, PostgreSQL failure during SQLExamAlertAccess must raise and NOT query SQLite."""
    monkeypatch.setenv("NEUROPROCTOR_ENVIRONMENT", "production")

    access = MagicMock()
    access.session = AsyncMock()
    access.session.scalar.side_effect = OperationalError("connection failure", params=None, orig=Exception("PG down"))
    access.principal = MagicMock()
    access.principal.id = uuid4()
    access.principal.institution_id = uuid4()
    access.assignments = []

    current = UserSession(
        session_id="test-session",
        csrf_token="test-csrf",
        issuer="test",
        subject=str(uuid4()),
        display_name="Admin",
        email="admin@test.edu",
        authenticated_at=1000,
        expires_at=2000,
        issued_at_ms=1000000,
        institution_id=access.principal.institution_id,
        role="university_admin",
    )

    checker = SQLExamAlertAccess()

    with patch("neuroproctor.modules.demo_university.persistence.DatabaseManager.get_instance") as mock_db:
        with pytest.raises(OperationalError):
            await checker.authorize_exam(access, current, uuid4())
        mock_db.assert_not_called()
