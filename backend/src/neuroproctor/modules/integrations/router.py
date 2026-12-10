"""FastAPI router for SIS/LMS university integrations and grade passback gating."""

from __future__ import annotations

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.router import Current, csrf_guard
from neuroproctor.modules.integrations.contracts import (
    GradePassbackPreviewRequest,
    GradePassbackPreviewResponse,
    IntegrationConfigCreate,
    IntegrationConfigUpdate,
    IntegrationConfigView,
    SyncJobView,
    TriggerSyncRequest,
)
from neuroproctor.modules.integrations.repository import IntegrationRepository

router = APIRouter(prefix="/api/v1/integrations", tags=["integrations"])


def repository(request: Request) -> IntegrationRepository:
    repo = getattr(request.app.state, "integration_repository", None)
    if repo is None:
        raise ApiError("INTEGRATIONS_UNAVAILABLE", "Integrations service is unavailable", 503)
    return cast(IntegrationRepository, repo)


Repository = Annotated[IntegrationRepository, Depends(repository)]


@router.post(
    "/configs",
    response_model=IntegrationConfigView,
    status_code=201,
    dependencies=[Depends(csrf_guard)],
)
async def create_config(
    body: IntegrationConfigCreate,
    current: Current,
    repo: Repository,
) -> IntegrationConfigView:
    return await repo.create_config(current, body)


@router.get("/configs", response_model=list[IntegrationConfigView])
async def list_configs(
    current: Current,
    repo: Repository,
) -> list[IntegrationConfigView]:
    return await repo.list_configs(current)


@router.get("/configs/{config_id}", response_model=IntegrationConfigView)
async def get_config(
    config_id: UUID,
    current: Current,
    repo: Repository,
) -> IntegrationConfigView:
    return await repo.get_config(current, config_id)


@router.put(
    "/configs/{config_id}",
    response_model=IntegrationConfigView,
    dependencies=[Depends(csrf_guard)],
)
async def update_config(
    config_id: UUID,
    body: IntegrationConfigUpdate,
    current: Current,
    repo: Repository,
) -> IntegrationConfigView:
    return await repo.update_config(current, config_id, body)


@router.post(
    "/configs/{config_id}/sync",
    response_model=SyncJobView,
    dependencies=[Depends(csrf_guard)],
)
async def trigger_sync(
    config_id: UUID,
    body: TriggerSyncRequest,
    current: Current,
    repo: Repository,
) -> SyncJobView:
    return await repo.trigger_sync(current, config_id, body)


@router.get("/syncs", response_model=list[SyncJobView])
async def list_syncs(
    current: Current,
    repo: Repository,
) -> list[SyncJobView]:
    return await repo.list_syncs(current)


@router.get("/syncs/{sync_id}", response_model=SyncJobView)
async def get_sync(
    sync_id: UUID,
    current: Current,
    repo: Repository,
) -> SyncJobView:
    return await repo.get_sync(current, sync_id)


@router.post(
    "/grade-passback/preview",
    response_model=GradePassbackPreviewResponse,
    dependencies=[Depends(csrf_guard)],
)
async def preview_grade_passback(
    body: GradePassbackPreviewRequest,
    current: Current,
    repo: Repository,
) -> GradePassbackPreviewResponse:
    return await repo.preview_grade_passback(current, body.exam_id)
