from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import UUID

from neuroproctor.modules.privacy.models import (
    DataCategory,
    DataClassificationItem,
    DataInventoryResponse,
    DestructionEntityType,
    DestructionMethod,
)
from neuroproctor.modules.privacy.ports import (
    AttemptPrivacyPort,
    DirectoryPrivacyPort,
    EnrollmentPrivacyPort,
)


class LegalHoldChecker(Protocol):
    async def has_active_hold(
        self, institution_id: UUID, target_type: str, target_id: UUID
    ) -> bool: ...


class LegalHoldConflictError(Exception):
    """Raised when deletion/erasure is blocked by an active legal hold."""


def get_default_inventory() -> DataInventoryResponse:
    classifications = [
        DataClassificationItem(
            category=DataCategory.BIOMETRIC_REFERENCE,
            description=(
                "Reference face crop and 512-d normalized "
                "embedding vector for identity verification."
            ),
            default_retention_days=90,
            storage_residency="Isolated PostgreSQL (AES-256 encrypted at rest, institutional RLS).",
            third_party_sharing=False,
        ),
        DataClassificationItem(
            category=DataCategory.BIOMETRIC_TELEMETRY,
            description=(
                "Real-time head pose yaw/pitch/roll angles, gaze vectors, and eye aspect ratios."
            ),
            default_retention_days=180,
            storage_residency=(
                "On-premise institutional database; never dispatched to third parties."
            ),
            third_party_sharing=False,
        ),
        DataClassificationItem(
            category=DataCategory.MEDIA_RECORDING,
            description="Encrypted WebM video/audio recording of student examination session.",
            default_retention_days=30,
            storage_residency=(
                "Self-hosted SFU/MinIO private media storage with crypto-shredding keys."
            ),
            third_party_sharing=False,
        ),
        DataClassificationItem(
            category=DataCategory.ATTEMPT_METADATA,
            description=(
                "Examination attempt timestamps, IP network telemetry, and proctor interventions."
            ),
            default_retention_days=365,
            storage_residency="Local institution schema; immutable audit trails.",
            third_party_sharing=False,
        ),
        DataClassificationItem(
            category=DataCategory.STUDENT_IDENTIFIER,
            description=(
                "Student institutional reference code, full name, and university email address."
            ),
            default_retention_days=365,
            storage_residency=(
                "Institutional directory schema; subject to DSR rectification & erasure."
            ),
            third_party_sharing=False,
        ),
    ]
    return DataInventoryResponse(
        classifications=classifications,
        residency_declared=(
            "Strict Local / On-Premise Institutional Boundary (FERPA / GDPR Defensible)"
        ),
        vendor_isolation_verified=True,
        non_biometric_alternative_supported=True,
    )


def compute_verification_hash(
    institution_id: UUID,
    entity_type: str,
    entity_id: UUID,
    key_fingerprint: str,
    destroyed_at: datetime,
) -> str:
    seed = (
        f"{institution_id}:{entity_type}:{entity_id}:{key_fingerprint}:{destroyed_at.isoformat()}"
    )
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()


class DSRExecutionEngine:
    def __init__(
        self,
        directory_port: DirectoryPrivacyPort,
        attempt_port: AttemptPrivacyPort,
        enrollment_port: EnrollmentPrivacyPort,
    ) -> None:
        self.directory_port = directory_port
        self.attempt_port = attempt_port
        self.enrollment_port = enrollment_port

    async def build_export(self, institution_id: UUID, subject_id: UUID) -> dict[str, Any]:
        """Compile a defensible data export bundle for the subject."""
        person = await self.directory_port.get_person_summary(institution_id, subject_id)
        enrollment = await self.enrollment_port.get_subject_enrollment(institution_id, subject_id)
        attempts = await self.attempt_port.get_subject_attempts(institution_id, subject_id)

        return {
            "subject_id": str(subject_id),
            "institution_id": str(institution_id),
            "generated_at": datetime.now(UTC).isoformat(),
            "profile": person or {"status": "unregistered"},
            "biometric_enrollment": enrollment or {"status": "none"},
            "attempts": attempts,
            "data_retention_notice": "NeuroProctor cryptographic zero-leak data export format.",
        }

    async def execute_erasure(
        self,
        institution_id: UUID,
        subject_id: UUID,
        actor_id: UUID,
        hold_checker: LegalHoldChecker,
        dsr_id: UUID | None = None,
    ) -> list[dict[str, Any]]:
        """Execute verifiable right-to-be-forgotten / crypto-shredding."""
        # 1. Verify that no active legal hold protects this subject
        if await hold_checker.has_active_hold(institution_id, "person", subject_id):
            raise LegalHoldConflictError(
                f"Subject {subject_id} is under an active legal hold; erasure refused."
            )

        attempts = await self.attempt_port.get_subject_attempts(institution_id, subject_id)
        for att in attempts:
            att_id = UUID(att["id"]) if isinstance(att["id"], str) else att["id"]
            if await hold_checker.has_active_hold(institution_id, "attempt", att_id):
                raise LegalHoldConflictError(
                    f"Attempt {att_id} is under an active legal hold; erasure refused."
                )

        destruction_records: list[dict[str, Any]] = []
        now = datetime.now(UTC)

        # 2. Crypto-shred biometric reference
        bio_fingerprint = await self.enrollment_port.purge_biometric_reference(
            institution_id, subject_id
        )
        bio_hash = compute_verification_hash(
            institution_id,
            DestructionEntityType.ENROLLMENT_EMBEDDING.value,
            subject_id,
            bio_fingerprint,
            now,
        )
        destruction_records.append(
            {
                "dsr_id": dsr_id,
                "entity_type": DestructionEntityType.ENROLLMENT_EMBEDDING.value,
                "entity_id": subject_id,
                "destruction_method": DestructionMethod.CRYPTO_SHREDDING.value,
                "key_fingerprint": bio_fingerprint,
                "actor_id": actor_id,
                "verification_hash": bio_hash,
                "destroyed_at": now,
            }
        )

        # 3. Purge attempt media & telemetry
        for att in attempts:
            att_id = UUID(att["id"]) if isinstance(att["id"], str) else att["id"]
            media_fingerprint = await self.attempt_port.purge_attempt_media(institution_id, att_id)
            media_hash = compute_verification_hash(
                institution_id,
                DestructionEntityType.MEDIA_RECORDING.value,
                att_id,
                media_fingerprint,
                now,
            )
            destruction_records.append(
                {
                    "dsr_id": dsr_id,
                    "entity_type": DestructionEntityType.MEDIA_RECORDING.value,
                    "entity_id": att_id,
                    "destruction_method": DestructionMethod.CRYPTO_SHREDDING.value,
                    "key_fingerprint": media_fingerprint,
                    "actor_id": actor_id,
                    "verification_hash": media_hash,
                    "destroyed_at": now,
                }
            )

        # 4. Tombstone directory identity
        await self.directory_port.mark_person_erased(institution_id, subject_id)

        return destruction_records
