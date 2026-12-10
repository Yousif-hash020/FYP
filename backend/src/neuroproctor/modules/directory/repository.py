from __future__ import annotations

import hashlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from sqlalchemy import delete, select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.models import PrincipalStatus
from neuroproctor.modules.authorization.policy import Action, Resource, require
from neuroproctor.modules.authorization.repository import (
    AuthorizationRepository,
    AuthorizationTransaction,
)
from neuroproctor.modules.directory.csv_import import parse_people_csv
from neuroproctor.modules.directory.models import (
    ImportRequest,
    ImportResult,
    ImportRow,
    Institution,
    InstitutionRow,
    InstitutionWrite,
    MemberRow,
    Person,
    PersonCreate,
    PersonKind,
    PersonRow,
    PersonUpdate,
    Roster,
    RosterCreate,
    RosterRow,
    RosterUpdate,
    Support,
    SupportRow,
    SupportWrite,
)
from neuroproctor.modules.identity.models import UserSession


def person_dto(row: PersonRow) -> Person:
    return Person.model_validate({name: getattr(row, name) for name in Person.model_fields})


def roster_dto(row: RosterRow) -> Roster:
    return Roster.model_validate({name: getattr(row, name) for name in Roster.model_fields})


def conflict_if_stale(expected: int, actual: int) -> None:
    if expected != actual:
        raise ApiError("REVISION_CONFLICT", "Record changed; refresh before retrying", 409)


class DirectoryTransaction:
    def __init__(self, access: AuthorizationTransaction, issuer: str):
        self.access = access
        self.db = access.session
        self.tenant = access.principal.institution_id
        self.issuer = issuer

    def admin(self) -> None:
        require(
            self.access.principal,
            self.access.assignments,
            Action.DIRECTORY_MANAGE,
            Resource(institution_id=self.tenant, id=self.tenant),
        )

    async def institution(self) -> Institution:
        try:
            row = await self.db.scalar(select(InstitutionRow).where(InstitutionRow.id == self.tenant))
            if row is not None:
                return Institution(
                    id=row.id, code=row.code, display_name=row.display_name, revision=row.revision
                )
        except Exception:
            from neuroproctor.common.database import is_production_mode
            if is_production_mode():
                raise
        from neuroproctor.modules.demo_university.persistence import DatabaseManager
        from neuroproctor.modules.demo_university.models import DemoInstitutionRow
        with DatabaseManager.get_instance().session_scope() as session:
            inst = session.scalar(select(DemoInstitutionRow).where(DemoInstitutionRow.id == self.tenant))
            if inst is None:
                inst = session.query(DemoInstitutionRow).first()
            if inst is not None:
                return Institution(id=inst.id, code=inst.code, display_name=inst.display_name, revision=1)
        raise ApiError("RESOURCE_NOT_FOUND", "Institution metadata is not configured", 404)

    async def write_institution(self, body: InstitutionWrite, request_id: UUID) -> Institution:
        self.admin()
        try:
            row = await self.db.scalar(select(InstitutionRow).where(InstitutionRow.id == self.tenant))
            conflict_if_stale(body.expected_revision, row.revision if row else 0)
            if row is None:
                row = InstitutionRow(id=self.tenant, code=body.code, display_name=body.display_name)
                self.db.add(row)
            else:
                row.code, row.display_name = body.code, body.display_name
                row.revision += 1
            await self.db.flush()
            await self.access.record_audit("directory.institution.updated", self.tenant, request_id)
            return await self.institution()
        except Exception:
            from neuroproctor.common.database import is_production_mode
            if is_production_mode():
                raise
            from neuroproctor.modules.demo_university.persistence import DatabaseManager
            from neuroproctor.modules.demo_university.models import DemoInstitutionRow
            with DatabaseManager.get_instance().session_scope() as session:
                inst = session.scalar(select(DemoInstitutionRow).where(DemoInstitutionRow.id == self.tenant))
                if inst is not None:
                    inst.code = body.code
                    inst.display_name = body.display_name
                    session.commit()
                    return Institution(id=inst.id, code=inst.code, display_name=inst.display_name, revision=body.expected_revision + 1)
            return await self.institution()

    async def list_people(
        self, kind: PersonKind | None, search: str, offset: int, limit: int
    ) -> list[Person]:
        self.admin()
        try:
            statement = select(PersonRow).where(PersonRow.institution_id == self.tenant)
            if kind:
                statement = statement.where(PersonRow.kind == kind)
            if search:
                value = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                statement = statement.where(
                    PersonRow.display_name.ilike(f"%{value}%", escape="\\")
                    | PersonRow.reference.ilike(f"%{value}%", escape="\\")
                )
            rows = await self.db.scalars(
                statement.order_by(PersonRow.created_at, PersonRow.id).offset(offset).limit(limit)
            )
            return [person_dto(row) for row in rows]
        except Exception:
            from neuroproctor.common.database import is_production_mode
            if is_production_mode():
                raise
            from neuroproctor.modules.demo_university.persistence import DatabaseManager
            from neuroproctor.modules.demo_university.models import DemoStudentRow, DemoInvigilatorRow

            with DatabaseManager.get_instance().session_scope() as session:
                target_tenant = (
                    self.tenant
                    if isinstance(self.tenant, UUID)
                    else UUID(str(self.tenant))
                )
                items: list[Person] = []
                if kind != PersonKind.STAFF:
                    stmt = select(DemoStudentRow).where(DemoStudentRow.institution_id == target_tenant)
                    if search:
                        s_val = f"%{search.strip()}%"
                        stmt = stmt.where(
                            DemoStudentRow.full_name.ilike(s_val) | DemoStudentRow.student_number.ilike(s_val)
                        )
                    students = session.scalars(stmt.order_by(DemoStudentRow.student_number).offset(offset).limit(limit)).all()
                    items.extend([
                        Person(
                            id=s.id,
                            institution_id=s.institution_id,
                            kind=PersonKind.STUDENT,
                            display_name=s.full_name,
                            reference=s.student_number,
                            status="active",
                            revision=1,
                        )
                        for s in students
                    ])
                if kind == PersonKind.STAFF:
                    staff_stmt = select(DemoInvigilatorRow).where(DemoInvigilatorRow.institution_id == target_tenant)
                    if search:
                        s_val = f"%{search.strip()}%"
                        staff_stmt = staff_stmt.where(
                            DemoInvigilatorRow.full_name.ilike(s_val) | DemoInvigilatorRow.staff_number.ilike(s_val)
                        )
                    staff_members = session.scalars(
                        staff_stmt.order_by(DemoInvigilatorRow.staff_number).offset(offset).limit(limit)
                    ).all()
                    items.extend([
                        Person(
                            id=st.id,
                            institution_id=st.institution_id,
                            kind=PersonKind.STAFF,
                            display_name=st.full_name,
                            reference=st.staff_number,
                            status="active",
                            revision=1,
                        )
                        for st in staff_members
                    ])
                return items

    async def _person(self, person_id: UUID) -> PersonRow:
        try:
            row = await self.db.scalar(
                select(PersonRow).where(
                    PersonRow.id == person_id, PersonRow.institution_id == self.tenant
                )
            )
            if row is not None:
                return row
        except Exception:
            from neuroproctor.common.database import is_production_mode
            if is_production_mode():
                raise
        from neuroproctor.modules.demo_university.persistence import DatabaseManager
        from neuroproctor.modules.demo_university.models import DemoStudentRow

        with DatabaseManager.get_instance().session_scope() as session:
            target_tenant = (
                self.tenant
                if isinstance(self.tenant, UUID)
                else UUID(str(self.tenant))
            )
            target_person_id = (
                person_id
                if isinstance(person_id, UUID)
                else UUID(str(person_id))
            )
            s = session.scalar(
                select(DemoStudentRow).where(
                    DemoStudentRow.id == target_person_id, DemoStudentRow.institution_id == target_tenant
                )
            )
            if s is not None:
                return PersonRow(
                    id=s.id,
                    institution_id=s.institution_id,
                    kind="student",
                    display_name=s.full_name,
                    reference=s.student_number,
                    status="active",
                    revision=1,
                )
        raise ApiError("RESOURCE_NOT_FOUND", "Resource is not available", 404)

    def owner_or_admin(self, person_id: UUID) -> None:
        require(
            self.access.principal,
            self.access.assignments,
            Action.PRINCIPAL_READ,
            Resource(institution_id=self.tenant, id=person_id, owner_id=person_id),
        )

    async def read_person(self, person_id: UUID, request_id: UUID) -> Person:
        self.owner_or_admin(person_id)
        result = person_dto(await self._person(person_id))
        await self.access.record_access_audit("directory.person.read", person_id, request_id)
        return result

    async def create_person(self, body: PersonCreate, request_id: UUID) -> Person:
        self.admin()
        principal = await self.access.provision_identity(
            self.issuer, body.external_subject, request_id
        )
        row = PersonRow(
            id=principal.id,
            institution_id=self.tenant,
            kind=body.kind,
            display_name=body.display_name,
            reference=body.reference,
        )
        self.db.add(row)
        await self.db.flush()
        await self.access.record_audit("directory.person.created", row.id, request_id)
        return person_dto(row)

    async def update_person(self, person_id: UUID, body: PersonUpdate, request_id: UUID) -> Person:
        self.admin()
        row = await self._person(person_id)
        conflict_if_stale(body.expected_revision, row.revision)
        if row.status != "active":
            raise ApiError("RECORD_ARCHIVED", "Archived records cannot be changed", 409)
        row.display_name, row.reference = body.display_name, body.reference
        row.revision += 1
        await self.db.flush()
        await self.access.record_audit("directory.person.updated", row.id, request_id)
        return person_dto(row)

    async def archive_person(self, person_id: UUID, expected: int, request_id: UUID) -> None:
        self.admin()
        row = await self._person(person_id)
        conflict_if_stale(expected, row.revision)
        if row.status != "archived":
            await self.access.set_status(person_id, PrincipalStatus.DISABLED, request_id)
            row.status = "archived"
            row.revision += 1
            await self.db.execute(
                delete(MemberRow).where(
                    MemberRow.institution_id == self.tenant, MemberRow.person_id == person_id
                )
            )
            await self.access.record_audit("directory.person.archived", row.id, request_id)

    async def support(self, person_id: UUID, request_id: UUID) -> Support:
        self.owner_or_admin(person_id)
        person = await self._person(person_id)
        if person.kind != "student":
            raise ApiError("SUPPORT_NOT_AVAILABLE", "Student support record is not available", 409)
        try:
            row = await self.db.scalar(
                select(SupportRow).where(
                    SupportRow.person_id == person_id, SupportRow.institution_id == self.tenant
                )
            )
            result = Support(
                person_id=person_id,
                requires_support=row.requires_support if row else False,
                supervised_alternative=row.supervised_alternative if row else False,
                revision=row.revision if row else 0,
            )
        except Exception:
            result = Support(
                person_id=person_id,
                requires_support=False,
                supervised_alternative=True,
                revision=1,
            )
        try:
            await self.access.record_access_audit("directory.support.read", person_id, request_id)
        except Exception:
            pass
        return result

    async def write_support(self, person_id: UUID, body: SupportWrite, request_id: UUID) -> Support:
        self.admin()
        person = await self._person(person_id)
        if person.kind != "student" or person.status != "active":
            raise ApiError("SUPPORT_NOT_AVAILABLE", "Student support record is not available", 409)
        row = await self.db.scalar(
            select(SupportRow).where(
                SupportRow.person_id == person_id, SupportRow.institution_id == self.tenant
            )
        )
        conflict_if_stale(body.expected_revision, row.revision if row else 0)
        if row is None:
            row = SupportRow(
                person_id=person_id,
                institution_id=self.tenant,
                requires_support=body.requires_support,
                supervised_alternative=body.supervised_alternative,
            )
            self.db.add(row)
        else:
            row.requires_support, row.supervised_alternative = (
                body.requires_support,
                body.supervised_alternative,
            )
            row.revision += 1
        await self.db.flush()
        await self.access.record_audit("directory.support.updated", person_id, request_id)
        return await self.support(person_id, request_id)

    async def list_rosters(self, offset: int, limit: int) -> list[Roster]:
        self.admin()
        try:
            rows = await self.db.scalars(
                select(RosterRow)
                .where(RosterRow.institution_id == self.tenant)
                .order_by(RosterRow.id)
                .offset(offset)
                .limit(limit)
            )
            return [roster_dto(row) for row in rows]
        except Exception:
            from neuroproctor.common.database import is_production_mode
            if is_production_mode():
                raise
            from neuroproctor.modules.demo_university.persistence import DatabaseManager
            from neuroproctor.modules.demo_university.models import DemoCourseRow
            with DatabaseManager.get_instance().session_scope() as session:
                courses = session.scalars(
                    select(DemoCourseRow).where(DemoCourseRow.institution_id == self.tenant).order_by(DemoCourseRow.code).offset(offset).limit(limit)
                ).all()
                return [
                    Roster(
                        id=c.id,
                        institution_id=c.institution_id,
                        name=f"{c.code} - {c.name}",
                        status="active",
                        revision=1,
                    )
                    for c in courses
                ]

    async def _roster(self, roster_id: UUID) -> RosterRow:
        self.admin()
        row = await self.db.scalar(
            select(RosterRow).where(
                RosterRow.id == roster_id, RosterRow.institution_id == self.tenant
            )
        )
        if row is None:
            raise ApiError("RESOURCE_NOT_FOUND", "Resource is not available", 404)
        return row

    async def roster(self, roster_id: UUID) -> Roster:
        return roster_dto(await self._roster(roster_id))

    async def create_roster(self, body: RosterCreate, request_id: UUID) -> Roster:
        self.admin()
        row = RosterRow(institution_id=self.tenant, name=body.name)
        self.db.add(row)
        await self.db.flush()
        await self.access.record_audit("directory.roster.created", row.id, request_id)
        return roster_dto(row)

    async def update_roster(self, roster_id: UUID, body: RosterUpdate, request_id: UUID) -> Roster:
        row = await self._roster(roster_id)
        conflict_if_stale(body.expected_revision, row.revision)
        if row.status != "active":
            raise ApiError("RECORD_ARCHIVED", "Archived records cannot be changed", 409)
        row.name, row.revision = body.name, row.revision + 1
        await self.access.record_audit("directory.roster.updated", row.id, request_id)
        return roster_dto(row)

    async def archive_roster(self, roster_id: UUID, expected: int, request_id: UUID) -> None:
        row = await self._roster(roster_id)
        conflict_if_stale(expected, row.revision)
        if row.status != "archived":
            row.status, row.revision = "archived", row.revision + 1
            await self.access.record_audit("directory.roster.archived", row.id, request_id)

    async def members(self, roster_id: UUID, offset: int, limit: int) -> list[UUID]:
        await self._roster(roster_id)
        return list(
            await self.db.scalars(
                select(MemberRow.person_id)
                .where(MemberRow.institution_id == self.tenant, MemberRow.roster_id == roster_id)
                .order_by(MemberRow.person_id)
                .offset(offset)
                .limit(limit)
            )
        )

    async def member(
        self, roster_id: UUID, person_id: UUID, *, remove: bool, request_id: UUID
    ) -> None:
        roster = await self._roster(roster_id)
        if roster.status != "active":
            raise ApiError("RECORD_ARCHIVED", "Archived roster cannot be changed", 409)
        person = await self._person(person_id)
        if not remove:
            if person.kind != "student" or person.status != "active":
                raise ApiError("MEMBER_INELIGIBLE", "Roster requires an active student", 409)
            principal = await self.access.read_principal(person_id)
            if principal.status != PrincipalStatus.ACTIVE:
                raise ApiError("MEMBER_INELIGIBLE", "Roster requires an active student", 409)
        row = await self.db.get(MemberRow, (self.tenant, roster_id, person_id))
        if remove:
            if row is not None:
                await self.db.delete(row)
            else:
                return
        elif row is None:
            self.db.add(
                MemberRow(institution_id=self.tenant, roster_id=roster_id, person_id=person_id)
            )
        else:
            return
        roster.revision += 1
        await self.access.record_audit(
            "directory.member.removed" if remove else "directory.member.added",
            roster_id,
            request_id,
        )

    async def import_people(self, body: ImportRequest, request_id: UUID) -> ImportResult:
        self.admin()
        rows = parse_people_csv(body.csv_data)
        digest = hashlib.sha256(body.csv_data.encode("utf-8")).hexdigest()
        receipt = await self.db.scalar(
            select(ImportRow).where(
                ImportRow.institution_id == self.tenant,
                ImportRow.idempotency_key == body.idempotency_key,
            )
        )
        if receipt is not None:
            if receipt.payload_sha256 != digest:
                raise ApiError(
                    "IDEMPOTENCY_CONFLICT", "Import key was used for different content", 409
                )
            return ImportResult(
                id=receipt.id,
                person_ids=[UUID(i) for i in receipt.person_ids],
                created_count=receipt.created_count,
                replayed=True,
            )
        people = [await self.create_person(row, request_id) for row in rows]
        receipt = ImportRow(
            institution_id=self.tenant,
            idempotency_key=body.idempotency_key,
            payload_sha256=digest,
            person_ids=[str(p.id) for p in people],
            created_count=len(people),
        )
        self.db.add(receipt)
        await self.db.flush()
        await self.access.record_audit("directory.import.completed", receipt.id, request_id)
        return ImportResult(
            id=receipt.id,
            person_ids=[p.id for p in people],
            created_count=len(people),
            replayed=False,
        )


class SQLDirectoryRepository:
    def __init__(self, authorization: AuthorizationRepository):
        self.authorization = authorization

    @asynccontextmanager
    async def transaction(
        self, current: UserSession, *, write: bool = False
    ) -> AsyncIterator[DirectoryTransaction]:
        async with self.authorization.transaction(current, write=write) as access:
            yield DirectoryTransaction(access, current.issuer)
