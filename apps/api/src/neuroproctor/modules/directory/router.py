from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.router import Current, csrf_guard, request_id
from neuroproctor.modules.directory.models import (
    ImportRequest,
    ImportResult,
    Institution,
    InstitutionWrite,
    MemberPage,
    Person,
    PersonCreate,
    PersonKind,
    PersonPage,
    PersonUpdate,
    Roster,
    RosterCreate,
    RosterPage,
    RosterUpdate,
    Support,
    SupportWrite,
)
from neuroproctor.modules.directory.repository import SQLDirectoryRepository

router = APIRouter(prefix="/api/v1/directory", tags=["directory"])
Offset = Annotated[int, Query(ge=0, le=10000)]
Limit = Annotated[int, Query(ge=1, le=100)]
Revision = Annotated[int, Query(ge=1)]


def repository(request: Request) -> SQLDirectoryRepository:
    value = request.app.state.directory_repository
    if value is None:
        raise ApiError("DIRECTORY_NOT_CONFIGURED", "Directory is not configured", 503)
    return cast(SQLDirectoryRepository, value)


Repository = Annotated[SQLDirectoryRepository, Depends(repository)]


@router.get("/institution", response_model=Institution)
async def institution(current: Current, repo: Repository) -> Institution:
    async with repo.transaction(current) as tx:
        return await tx.institution()


@router.put("/institution", response_model=Institution, dependencies=[Depends(csrf_guard)])
async def write_institution(
    body: InstitutionWrite, request: Request, current: Current, repo: Repository
) -> Institution:
    async with repo.transaction(current, write=True) as tx:
        return await tx.write_institution(body, request_id(request))


@router.delete("/institution", dependencies=[Depends(csrf_guard)])
async def delete_institution(current: Current, repo: Repository) -> None:
    async with repo.transaction(current, write=True) as tx:
        tx.admin()
        raise ApiError(
            "INSTITUTION_IN_USE", "Institution with security principals cannot be deleted", 409
        )


@router.get("/people", response_model=PersonPage)
async def people(
    request: Request,
    current: Current,
    repo: Repository,
    kind: PersonKind | None = None,
    search: Annotated[str, Query(max_length=80)] = "",
    offset: Offset = 0,
    limit: Limit = 50,
) -> PersonPage:
    async with repo.transaction(current) as tx:
        items = await tx.list_people(kind, search, offset, limit)
        await tx.access.record_audit("directory.people.list", tx.tenant, request_id(request))
        return PersonPage(items=items, offset=offset, limit=limit)


@router.post("/people", response_model=Person, status_code=201, dependencies=[Depends(csrf_guard)])
async def create_person(
    body: PersonCreate, request: Request, current: Current, repo: Repository
) -> Person:
    async with repo.transaction(current, write=True) as tx:
        return await tx.create_person(body, request_id(request))


@router.get("/people/{person_id}", response_model=Person)
async def person(person_id: UUID, request: Request, current: Current, repo: Repository) -> Person:
    async with repo.transaction(current) as tx:
        return await tx.read_person(person_id, request_id(request))


@router.patch("/people/{person_id}", response_model=Person, dependencies=[Depends(csrf_guard)])
async def update_person(
    person_id: UUID, body: PersonUpdate, request: Request, current: Current, repo: Repository
) -> Person:
    async with repo.transaction(current, write=True) as tx:
        return await tx.update_person(person_id, body, request_id(request))


@router.delete("/people/{person_id}", status_code=204, dependencies=[Depends(csrf_guard)])
async def archive_person(
    person_id: UUID,
    expected_revision: Revision,
    request: Request,
    current: Current,
    repo: Repository,
) -> Response:
    async with repo.transaction(current, write=True) as tx:
        await tx.archive_person(person_id, expected_revision, request_id(request))
    return Response(status_code=204)


@router.get("/people/{person_id}/support", response_model=Support)
async def support(person_id: UUID, request: Request, current: Current, repo: Repository) -> Support:
    async with repo.transaction(current) as tx:
        return await tx.support(person_id, request_id(request))


@router.put(
    "/people/{person_id}/support", response_model=Support, dependencies=[Depends(csrf_guard)]
)
async def write_support(
    person_id: UUID, body: SupportWrite, request: Request, current: Current, repo: Repository
) -> Support:
    async with repo.transaction(current, write=True) as tx:
        return await tx.write_support(person_id, body, request_id(request))


@router.get("/rosters", response_model=RosterPage)
async def rosters(
    current: Current, repo: Repository, offset: Offset = 0, limit: Limit = 50
) -> RosterPage:
    async with repo.transaction(current) as tx:
        return RosterPage(items=await tx.list_rosters(offset, limit), offset=offset, limit=limit)


@router.post("/rosters", response_model=Roster, status_code=201, dependencies=[Depends(csrf_guard)])
async def create_roster(
    body: RosterCreate, request: Request, current: Current, repo: Repository
) -> Roster:
    async with repo.transaction(current, write=True) as tx:
        return await tx.create_roster(body, request_id(request))


@router.get("/rosters/{roster_id}", response_model=Roster)
async def roster(roster_id: UUID, current: Current, repo: Repository) -> Roster:
    async with repo.transaction(current) as tx:
        return await tx.roster(roster_id)


@router.patch("/rosters/{roster_id}", response_model=Roster, dependencies=[Depends(csrf_guard)])
async def update_roster(
    roster_id: UUID, body: RosterUpdate, request: Request, current: Current, repo: Repository
) -> Roster:
    async with repo.transaction(current, write=True) as tx:
        return await tx.update_roster(roster_id, body, request_id(request))


@router.delete("/rosters/{roster_id}", status_code=204, dependencies=[Depends(csrf_guard)])
async def archive_roster(
    roster_id: UUID,
    expected_revision: Revision,
    request: Request,
    current: Current,
    repo: Repository,
) -> Response:
    async with repo.transaction(current, write=True) as tx:
        await tx.archive_roster(roster_id, expected_revision, request_id(request))
    return Response(status_code=204)


@router.get("/rosters/{roster_id}/members", response_model=MemberPage)
async def members(
    roster_id: UUID, current: Current, repo: Repository, offset: Offset = 0, limit: Limit = 50
) -> MemberPage:
    async with repo.transaction(current) as tx:
        return MemberPage(
            person_ids=await tx.members(roster_id, offset, limit), offset=offset, limit=limit
        )


@router.put(
    "/rosters/{roster_id}/members/{person_id}", status_code=204, dependencies=[Depends(csrf_guard)]
)
async def add_member(
    roster_id: UUID, person_id: UUID, request: Request, current: Current, repo: Repository
) -> Response:
    async with repo.transaction(current, write=True) as tx:
        await tx.member(roster_id, person_id, remove=False, request_id=request_id(request))
    return Response(status_code=204)


@router.delete(
    "/rosters/{roster_id}/members/{person_id}", status_code=204, dependencies=[Depends(csrf_guard)]
)
async def remove_member(
    roster_id: UUID, person_id: UUID, request: Request, current: Current, repo: Repository
) -> Response:
    async with repo.transaction(current, write=True) as tx:
        await tx.member(roster_id, person_id, remove=True, request_id=request_id(request))
    return Response(status_code=204)


@router.post("/imports", response_model=ImportResult, dependencies=[Depends(csrf_guard)])
async def import_people(
    body: ImportRequest, request: Request, current: Current, repo: Repository
) -> ImportResult:
    async with repo.transaction(current, write=True) as tx:
        return await tx.import_people(body, request_id(request))
