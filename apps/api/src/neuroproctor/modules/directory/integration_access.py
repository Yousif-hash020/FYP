"""Directory domain access adapter for SIS/LMS university integrations."""

from __future__ import annotations

from uuid import UUID, uuid4

from sqlalchemy import select

from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.directory.models import MemberRow, PersonRow, RosterRow
from neuroproctor.modules.integrations.contracts import ExternalPersonRecord
from neuroproctor.modules.integrations.ports import (
    DirectoryIntegrationPort,
    SyncedPersonResult,
    SyncedRosterResult,
)


class SQLDirectoryIntegrationAccess(DirectoryIntegrationPort):
    """Provides directory sync capabilities for SIS/LMS integrations."""

    async def upsert_person(
        self,
        tx: AuthorizationTransaction,
        record: ExternalPersonRecord,
    ) -> SyncedPersonResult:
        # Check if person already exists by reference in this institution
        person = await tx.session.scalar(
            select(PersonRow).where(
                PersonRow.institution_id == tx.principal.institution_id,
                PersonRow.reference == record.reference,
            )
        )
        if person is not None:
            if person.display_name != record.display_name:
                person.display_name = record.display_name
                person.revision += 1
                await tx.session.flush()
            return SyncedPersonResult(
                person_id=person.id, is_created=False, reference=record.reference
            )

        # Provision principal through authorization transaction
        principal = await tx.provision_identity("https://sis.univ.edu", record.external_id, uuid4())

        kind = "staff" if record.role in ("instructor", "proctor") else "student"
        new_person = PersonRow(
            id=principal.id,
            institution_id=tx.principal.institution_id,
            kind=kind,
            display_name=record.display_name,
            reference=record.reference,
            status="active",
            revision=1,
        )
        tx.session.add(new_person)
        await tx.session.flush()

        return SyncedPersonResult(
            person_id=new_person.id, is_created=True, reference=record.reference
        )

    async def upsert_roster(
        self,
        tx: AuthorizationTransaction,
        name: str,
        member_person_ids: list[UUID],
    ) -> SyncedRosterResult:
        roster = await tx.session.scalar(
            select(RosterRow).where(
                RosterRow.institution_id == tx.principal.institution_id,
                RosterRow.name == name,
            )
        )
        if roster is None:
            roster = RosterRow(
                id=uuid4(),
                institution_id=tx.principal.institution_id,
                name=name,
                status="active",
                revision=1,
            )
            tx.session.add(roster)
            await tx.session.flush()

        # Add missing members
        existing_members = set(
            await tx.session.scalars(
                select(MemberRow.person_id).where(
                    MemberRow.institution_id == tx.principal.institution_id,
                    MemberRow.roster_id == roster.id,
                )
            )
        )

        for person_id in member_person_ids:
            if person_id not in existing_members:
                tx.session.add(
                    MemberRow(
                        institution_id=tx.principal.institution_id,
                        roster_id=roster.id,
                        person_id=person_id,
                    )
                )

        await tx.session.flush()
        return SyncedRosterResult(
            roster_id=roster.id,
            name=roster.name,
            member_count=len(member_person_ids),
        )

    async def get_existing_references(
        self,
        tx: AuthorizationTransaction,
        references: list[str],
    ) -> dict[str, UUID]:
        if not references:
            return {}
        rows = await tx.session.execute(
            select(PersonRow.reference, PersonRow.id).where(
                PersonRow.institution_id == tx.principal.institution_id,
                PersonRow.reference.in_(references),
            )
        )
        return {ref: pid for ref, pid in rows.all()}

    async def get_roster_member_ids(
        self,
        tx: AuthorizationTransaction,
        roster_id: UUID,
    ) -> list[UUID]:
        return list(
            await tx.session.scalars(
                select(MemberRow.person_id).where(
                    MemberRow.institution_id == tx.principal.institution_id,
                    MemberRow.roster_id == roster_id,
                )
            )
        )

    async def get_people_by_ids(
        self,
        tx: AuthorizationTransaction,
        person_ids: list[UUID],
    ) -> dict[UUID, tuple[str, str]]:
        if not person_ids:
            return {}
        people = await tx.session.execute(
            select(PersonRow.id, PersonRow.display_name, PersonRow.reference).where(
                PersonRow.institution_id == tx.principal.institution_id,
                PersonRow.id.in_(person_ids),
            )
        )
        return {pid: (name, ref) for pid, name, ref in people.all()}
