"""Unit tests for temporal monitoring repository and orchestration logic."""

from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.temporal.contracts import (
    TemporalEvaluationRequest,
    TemporalMonitoringPolicy,
    TemporalRuleConfig,
    TemporalSignalQuery,
)
from neuroproctor.modules.temporal.ports import AttemptTemporalAdmission, ExamTemporalAdmission
from neuroproctor.modules.temporal.repository import TemporalRepository

INSTITUTION_ID = uuid4()
ATTEMPT_ID = uuid4()
EXAM_ID = uuid4()
STUDENT_ID = uuid4()
ACTOR_ID = uuid4()


def user_session() -> UserSession:
    return UserSession(
        session_id="temporal_sess_test",
        csrf_token="csrf_temporal",
        issuer="https://auth.univ.edu",
        subject="sub_staff",
        display_name="Test Staff",
        email="staff@univ.edu",
        authenticated_at=1700000000,
        expires_at=2000000000,
    )


def attempt_admission() -> AttemptTemporalAdmission:
    return AttemptTemporalAdmission(
        institution_id=INSTITUTION_ID,
        attempt_id=ATTEMPT_ID,
        exam_id=EXAM_ID,
        student_id=STUDENT_ID,
        actor_id=ACTOR_ID,
        is_staff=True,
        status="ACTIVE",
    )


def exam_admission() -> ExamTemporalAdmission:
    return ExamTemporalAdmission(
        institution_id=INSTITUTION_ID,
        exam_id=EXAM_ID,
        actor_id=ACTOR_ID,
        is_staff=True,
    )


@pytest.mark.anyio
async def test_get_policy_returns_default_when_not_in_db() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.session = AsyncMock()
    tx.session.scalar.return_value = None  # No persisted policy
    access.transaction.return_value.__aenter__.return_value = tx

    attempts = AsyncMock()
    attempts.authorize_exam.return_value = exam_admission()

    observations = AsyncMock()
    repo = TemporalRepository(access, attempts, observations)

    policy = await repo.get_policy(user_session(), EXAM_ID)
    assert policy.exam_id == EXAM_ID
    assert policy.version == 1
    assert len(policy.rules) == 5


@pytest.mark.anyio
async def test_put_policy_increments_version() -> None:
    access = MagicMock()
    tx = AsyncMock()
    tx.principal.institution_id = INSTITUTION_ID
    tx.session = AsyncMock()
    tx.session.scalar.return_value = 2  # Current max version is 2
    tx.session.add = MagicMock()
    access.transaction.return_value.__aenter__.return_value = tx

    attempts = AsyncMock()
    attempts.authorize_exam.return_value = exam_admission()

    observations = AsyncMock()
    repo = TemporalRepository(access, attempts, observations)

    new_policy = TemporalMonitoringPolicy(
        exam_id=EXAM_ID,
        version=1,
        gap_tolerance_seconds=3.0,
        rules=(
            TemporalRuleConfig(rule_type="MULTIPLE_PERSONS", min_duration_seconds=3.0),
        ),
    )

    saved = await repo.put_policy(user_session(), EXAM_ID, new_policy)
    assert saved.version == 3  # Incremented 2 + 1
    assert saved.gap_tolerance_seconds == 3.0
    tx.session.add.assert_called_once()
