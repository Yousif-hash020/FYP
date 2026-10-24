"""Unit tests for integration contracts, schemas, and enums."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from neuroproctor.modules.integrations.contracts import (
    ConflictResolutionStrategy,
    ExternalPersonRecord,
    ExternalRosterRecord,
    ExternalScheduleRecord,
    GradePassbackCandidate,
    GradePassbackPreviewResponse,
    IntegrationConfigCreate,
    IntegrationConfigView,
    ProviderType,
    SyncConflict,
    SyncEntityType,
    SyncJobView,
    SyncStatus,
    TriggerSyncRequest,
)


def test_provider_type_and_sync_enums() -> None:
    assert ProviderType.SANDBOX == "SANDBOX"
    assert ProviderType.CANVAS == "CANVAS"
    assert ProviderType.MOODLE == "MOODLE"
    assert ProviderType.LTI_1_3 == "LTI_1_3"
    assert ProviderType.GENERIC_REST == "GENERIC_REST"

    assert SyncEntityType.ROSTERS == "ROSTERS"
    assert SyncEntityType.STUDENTS == "STUDENTS"
    assert SyncEntityType.EXAMS == "EXAMS"

    assert SyncStatus.PENDING == "PENDING"
    assert SyncStatus.COMPLETED == "COMPLETED"
    assert SyncStatus.PARTIAL_SUCCESS == "PARTIAL_SUCCESS"
    assert SyncStatus.FAILED == "FAILED"


def test_integration_config_create_validation() -> None:
    # Valid config
    cfg = IntegrationConfigCreate(
        provider_type=ProviderType.CANVAS,
        name="Main Campus Canvas",
        base_url="https://canvas.univ.edu",
        client_id="canvas-prod-01",
        client_secret="secure-secret-token-12345",
        is_active=True,
        grade_passback_enabled=False,
    )
    assert cfg.name == "Main Campus Canvas"
    assert cfg.grade_passback_enabled is False

    # Short secret fails
    with pytest.raises(ValidationError):
        IntegrationConfigCreate(
            provider_type=ProviderType.MOODLE,
            name="Moodle",
            base_url="https://moodle.univ.edu",
            client_id="client-01",
            client_secret="short",
        )


def test_external_records_validation() -> None:
    now = datetime.now(UTC)
    person = ExternalPersonRecord(
        external_id="ext-01",
        display_name="John Doe",
        email="john@univ.edu",
        reference="STU991",
        role="student",
    )
    assert person.reference == "STU991"

    roster = ExternalRosterRecord(
        external_course_id="crs-01",
        course_code="MATH101",
        course_name="Calculus I",
        members=[person],
    )
    assert len(roster.members) == 1

    sched = ExternalScheduleRecord(
        external_exam_id="sched-01",
        title="Midterm",
        course_code="MATH101",
        start_at=now,
        end_at=now + timedelta(hours=2),
    )
    assert sched.end_at > sched.start_at


def test_grade_passback_preview_contract() -> None:
    exam_id = uuid4()
    candidate = GradePassbackCandidate(
        student_id=uuid4(),
        student_name="Alice Smith",
        student_reference="STU101",
        attempt_status="COMPLETED",
        proctoring_verdict="VERIFIED_CLEAN",
        eligible_for_passback=True,
    )

    resp = GradePassbackPreviewResponse(
        exam_id=exam_id,
        total_candidates=1,
        eligible_count=1,
        ineligible_count=0,
        passback_allowed_by_policy=False,
        policy_notice="Disabled by default",
        candidates=[candidate],
    )
    assert resp.total_candidates == 1
    assert resp.passback_allowed_by_policy is False
