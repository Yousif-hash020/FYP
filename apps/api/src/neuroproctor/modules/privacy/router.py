from __future__ import annotations

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.router import Current, csrf_guard
from neuroproctor.modules.privacy.models import (
    DSR,
    DSRCreate,
    DSRProcessRequest,
    DataInventoryResponse,
    DestructionLog,
    LegalHold,
    LegalHoldCreate,
    PrivacyPolicy,
    PrivacyPolicyCreate,
    RetentionEvaluationResponse,
)
from neuroproctor.modules.privacy.repository import PrivacyRepository

router = APIRouter(prefix="/api/v1/privacy", tags=["privacy"])


def repository(request: Request) -> PrivacyRepository:
    repo = getattr(request.app.state, "privacy_repository", None)
    if repo is None:
        raise ApiError("PRIVACY_UNAVAILABLE", "Privacy lifecycle service is unavailable", 503)
    return cast(PrivacyRepository, repo)


Repository = Annotated[PrivacyRepository, Depends(repository)]


@router.get("/inventory", response_model=DataInventoryResponse)
async def get_inventory(current: Current, repo: Repository) -> DataInventoryResponse:
    return await repo.get_inventory(current)


@router.get("/policy", response_model=PrivacyPolicy)
async def get_policy(current: Current, repo: Repository) -> PrivacyPolicy:
    return await repo.get_active_policy(current)


@router.post(
    "/policy",
    response_model=PrivacyPolicy,
    status_code=201,
    dependencies=[Depends(csrf_guard)],
)
async def create_policy(
    body: PrivacyPolicyCreate, current: Current, repo: Repository
) -> PrivacyPolicy:
    return await repo.create_policy(current, body)


@router.get("/holds", response_model=list[LegalHold])
async def list_holds(
    current: Current,
    repo: Repository,
    target_type: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
) -> list[LegalHold]:
    return await repo.list_holds(current, target_type=target_type, is_active=is_active)


@router.post(
    "/holds",
    response_model=LegalHold,
    status_code=201,
    dependencies=[Depends(csrf_guard)],
)
async def place_hold(
    body: LegalHoldCreate, current: Current, repo: Repository
) -> LegalHold:
    return await repo.place_hold(current, body)


@router.post(
    "/holds/{hold_id}/release",
    response_model=LegalHold,
    dependencies=[Depends(csrf_guard)],
)
async def release_hold(
    hold_id: UUID, current: Current, repo: Repository
) -> LegalHold:
    return await repo.release_hold(current, hold_id)


@router.get("/dsr", response_model=list[DSR])
async def list_dsr(
    current: Current,
    repo: Repository,
    subject_id: UUID | None = Query(default=None),
    status: str | None = Query(default=None),
) -> list[DSR]:
    return await repo.list_dsrs(current, subject_id=subject_id, status=status)


@router.post(
    "/dsr",
    response_model=DSR,
    status_code=201,
    dependencies=[Depends(csrf_guard)],
)
async def create_dsr(
    body: DSRCreate, current: Current, repo: Repository
) -> DSR:
    return await repo.create_dsr(current, body)


@router.get("/dsr/{dsr_id}", response_model=DSR)
async def get_dsr(
    dsr_id: UUID, current: Current, repo: Repository
) -> DSR:
    return await repo.get_dsr(current, dsr_id)


@router.post(
    "/dsr/{dsr_id}/process",
    response_model=DSR,
    dependencies=[Depends(csrf_guard)],
)
async def process_dsr(
    dsr_id: UUID, body: DSRProcessRequest, current: Current, repo: Repository
) -> DSR:
    return await repo.process_dsr(
        current, dsr_id, action=body.action, rejection_reason=body.rejection_reason
    )


@router.get("/destruction-logs", response_model=list[DestructionLog])
async def list_destruction_logs(
    current: Current,
    repo: Repository,
    entity_type: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
) -> list[DestructionLog]:
    return await repo.list_destruction_logs(current, entity_type=entity_type, limit=limit)


@router.post(
    "/retention/evaluate",
    response_model=RetentionEvaluationResponse,
    dependencies=[Depends(csrf_guard)],
)
async def evaluate_retention(
    current: Current, repo: Repository
) -> RetentionEvaluationResponse:
    return await repo.evaluate_retention(current)
