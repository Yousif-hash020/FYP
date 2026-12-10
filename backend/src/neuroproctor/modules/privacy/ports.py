from __future__ import annotations

from typing import Any, Protocol
from uuid import UUID


class DirectoryPrivacyPort(Protocol):
    async def get_person_summary(
        self, institution_id: UUID, person_id: UUID
    ) -> dict[str, Any] | None:
        """Fetch subject identity details for DSR export."""
        ...

    async def set_supervised_alternative(
        self, institution_id: UUID, person_id: UUID, enabled: bool
    ) -> None:
        """Configure non-biometric supervised alternative accommodation."""
        ...

    async def mark_person_erased(self, institution_id: UUID, person_id: UUID) -> None:
        """Tombstone or anonymize subject directory record."""
        ...


class AttemptPrivacyPort(Protocol):
    async def get_subject_attempts(
        self, institution_id: UUID, subject_id: UUID
    ) -> list[dict[str, Any]]:
        """Fetch all attempts for a student for DSR export."""
        ...

    async def purge_attempt_media(self, institution_id: UUID, attempt_id: UUID) -> str:
        """Purge and crypto-shred recording keys, returning key fingerprint."""
        ...

    async def purge_attempt_telemetry(self, institution_id: UUID, attempt_id: UUID) -> str:
        """Purge and crypto-shred telemetry records, returning key fingerprint."""
        ...


class EnrollmentPrivacyPort(Protocol):
    async def get_subject_enrollment(
        self, institution_id: UUID, subject_id: UUID
    ) -> dict[str, Any] | None:
        """Fetch subject biometric enrollment status for DSR export."""
        ...

    async def purge_biometric_reference(self, institution_id: UUID, subject_id: UUID) -> str:
        """Crypto-shred and purge biometric reference embedding, returning key fingerprint."""
        ...
