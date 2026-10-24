"""Port definitions for SIS/LMS university integrations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.integrations.contracts import (
    ExternalPersonRecord,
    ExternalRosterRecord,
    ExternalScheduleRecord,
    GradePassbackCandidate,
    IntegrationConfigView,
)


@dataclass(frozen=True)
class SyncedPersonResult:
    person_id: UUID
    is_created: bool
    reference: str


@dataclass(frozen=True)
class SyncedRosterResult:
    roster_id: UUID
    name: str
    member_count: int


@dataclass(frozen=True)
class SyncedExamResult:
    exam_id: UUID
    title: str
    course: str
    is_created: bool


class DirectoryIntegrationPort(Protocol):
    """Protocol for safely synchronizing people and rosters into directory domain."""

    async def upsert_person(
        self,
        tx: AuthorizationTransaction,
        record: ExternalPersonRecord,
    ) -> SyncedPersonResult:
        """Create or update a person record in directory."""
        ...

    async def upsert_roster(
        self,
        tx: AuthorizationTransaction,
        name: str,
        member_person_ids: list[UUID],
    ) -> SyncedRosterResult:
        """Create or update a roster and its members in directory."""
        ...

    async def get_existing_references(
        self,
        tx: AuthorizationTransaction,
        references: list[str],
    ) -> dict[str, UUID]:
        """Fetch existing person IDs mapped by student reference."""
        ...

    async def get_roster_member_ids(
        self,
        tx: AuthorizationTransaction,
        roster_id: UUID,
    ) -> list[UUID]:
        """Fetch all member person IDs enrolled in a roster."""
        ...

    async def get_people_by_ids(
        self,
        tx: AuthorizationTransaction,
        person_ids: list[UUID],
    ) -> dict[UUID, tuple[str, str]]:
        """Fetch display name and reference mapped by person ID."""
        ...


class ExamIntegrationPort(Protocol):
    """Protocol for synchronizing schedules and enrollments in exams domain."""

    async def upsert_exam_schedule(
        self,
        tx: AuthorizationTransaction,
        schedule: ExternalScheduleRecord,
    ) -> SyncedExamResult:
        """Create or update an exam schedule in exams domain."""
        ...

    async def enroll_principals_in_exam(
        self,
        tx: AuthorizationTransaction,
        exam_id: UUID,
        principal_ids: list[UUID],
    ) -> int:
        """Enroll principals into an exam."""
        ...

    async def get_enrolled_principal_ids(
        self,
        tx: AuthorizationTransaction,
        exam_id: UUID,
    ) -> list[UUID]:
        """Fetch all enrolled principal IDs for an exam."""
        ...


class SISProviderPort(Protocol):
    """Protocol for external SIS / LMS providers (LTI 1.3, Canvas, Moodle, Sandbox)."""

    async def fetch_rosters(
        self,
        config: IntegrationConfigView,
    ) -> list[ExternalRosterRecord]:
        """Fetch rosters and student records from external SIS/LMS."""
        ...

    async def fetch_schedules(
        self,
        config: IntegrationConfigView,
    ) -> list[ExternalScheduleRecord]:
        """Fetch exam schedules and course calendar events from external SIS/LMS."""
        ...

    def validate_webhook(
        self,
        config: IntegrationConfigView,
        raw_body: bytes,
        signature_header: str,
        timestamp_header: str,
    ) -> bool:
        """Validate HMAC-SHA256 signature and replay protection on inbound webhooks."""
        ...
