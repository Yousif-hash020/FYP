from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

import pytest

from neuroproctor.modules.privacy.lifecycle import (
    DSRExecutionEngine,
    LegalHoldConflictError,
)
from neuroproctor.modules.privacy.models import DestructionEntityType, DestructionMethod


class MockDirectoryPort:
    def __init__(self) -> None:
        self.erased_subjects: set[UUID] = set()

    async def get_person_summary(
        self, institution_id: UUID, person_id: UUID
    ) -> dict[str, Any] | None:
        return {
            "id": str(person_id),
            "kind": "student",
            "display_name": "Test Candidate",
            "reference": "STU-8821",
            "status": "active" if person_id not in self.erased_subjects else "archived",
        }

    async def set_supervised_alternative(
        self, institution_id: UUID, person_id: UUID, enabled: bool
    ) -> None:
        pass

    async def mark_person_erased(self, institution_id: UUID, person_id: UUID) -> None:
        self.erased_subjects.add(person_id)


class MockAttemptPort:
    def __init__(self, attempt_ids: list[UUID] | None = None) -> None:
        self.attempt_ids = attempt_ids or [uuid4(), uuid4()]
        self.purged_media: set[UUID] = set()
        self.purged_telemetry: set[UUID] = set()

    async def get_subject_attempts(
        self, institution_id: UUID, subject_id: UUID
    ) -> list[dict[str, Any]]:
        return [
            {
                "id": str(aid),
                "exam_id": str(uuid4()),
                "state": "SUBMITTED",
            }
            for aid in self.attempt_ids
        ]

    async def purge_attempt_media(self, institution_id: UUID, attempt_id: UUID) -> str:
        self.purged_media.add(attempt_id)
        return "a" * 64

    async def purge_attempt_telemetry(self, institution_id: UUID, attempt_id: UUID) -> str:
        self.purged_telemetry.add(attempt_id)
        return "b" * 64


class MockEnrollmentPort:
    def __init__(self) -> None:
        self.purged_subjects: set[UUID] = set()

    async def get_subject_enrollment(
        self, institution_id: UUID, subject_id: UUID
    ) -> dict[str, Any] | None:
        return {
            "choice": "ENROLLED" if subject_id not in self.purged_subjects else "WITHDRAWN",
            "assistance_state": "NONE",
        }

    async def purge_biometric_reference(self, institution_id: UUID, subject_id: UUID) -> str:
        self.purged_subjects.add(subject_id)
        return "c" * 64


class MockHoldChecker:
    def __init__(self, held_targets: set[tuple[str, UUID]] | None = None) -> None:
        self.held_targets = held_targets or set()

    async def has_active_hold(
        self, institution_id: UUID, target_type: str, target_id: UUID
    ) -> bool:
        return (target_type, target_id) in self.held_targets


@pytest.mark.anyio
async def test_build_export_aggregates_subject_records() -> None:
    inst_id = uuid4()
    sub_id = uuid4()
    dir_port = MockDirectoryPort()
    att_port = MockAttemptPort()
    enr_port = MockEnrollmentPort()
    engine = DSRExecutionEngine(dir_port, att_port, enr_port)

    bundle = await engine.build_export(inst_id, sub_id)
    assert bundle["subject_id"] == str(sub_id)
    assert bundle["profile"]["reference"] == "STU-8821"
    assert bundle["biometric_enrollment"]["choice"] == "ENROLLED"
    assert len(bundle["attempts"]) == 2


@pytest.mark.anyio
async def test_execute_erasure_blocked_by_subject_legal_hold() -> None:
    inst_id = uuid4()
    sub_id = uuid4()
    dir_port = MockDirectoryPort()
    att_port = MockAttemptPort()
    enr_port = MockEnrollmentPort()
    checker = MockHoldChecker(held_targets={("person", sub_id)})
    engine = DSRExecutionEngine(dir_port, att_port, enr_port)

    with pytest.raises(LegalHoldConflictError, match="erasure refused"):
        await engine.execute_erasure(inst_id, sub_id, actor_id=uuid4(), hold_checker=checker)


@pytest.mark.anyio
async def test_execute_erasure_blocked_by_attempt_legal_hold() -> None:
    inst_id = uuid4()
    sub_id = uuid4()
    held_attempt_id = uuid4()
    dir_port = MockDirectoryPort()
    att_port = MockAttemptPort(attempt_ids=[held_attempt_id])
    enr_port = MockEnrollmentPort()
    checker = MockHoldChecker(held_targets={("attempt", held_attempt_id)})
    engine = DSRExecutionEngine(dir_port, att_port, enr_port)

    with pytest.raises(LegalHoldConflictError, match="under an active legal hold"):
        await engine.execute_erasure(inst_id, sub_id, actor_id=uuid4(), hold_checker=checker)


@pytest.mark.anyio
async def test_execute_erasure_success_records_crypto_shredding() -> None:
    inst_id = uuid4()
    sub_id = uuid4()
    actor_id = uuid4()
    dsr_id = uuid4()
    att_id1 = uuid4()
    att_id2 = uuid4()
    dir_port = MockDirectoryPort()
    att_port = MockAttemptPort(attempt_ids=[att_id1, att_id2])
    enr_port = MockEnrollmentPort()
    checker = MockHoldChecker(held_targets=set())  # No holds
    engine = DSRExecutionEngine(dir_port, att_port, enr_port)

    logs = await engine.execute_erasure(
        inst_id, sub_id, actor_id=actor_id, hold_checker=checker, dsr_id=dsr_id
    )

    # Biometric reference + 2 attempts = 3 destruction records
    assert len(logs) == 3
    assert logs[0]["entity_type"] == DestructionEntityType.ENROLLMENT_EMBEDDING.value
    assert logs[0]["destruction_method"] == DestructionMethod.CRYPTO_SHREDDING.value
    assert len(logs[0]["verification_hash"]) == 64
    assert logs[0]["dsr_id"] == dsr_id

    # Verify ports were triggered
    assert sub_id in enr_port.purged_subjects
    assert att_id1 in att_port.purged_media
    assert att_id2 in att_port.purged_media
    assert sub_id in dir_port.erased_subjects
