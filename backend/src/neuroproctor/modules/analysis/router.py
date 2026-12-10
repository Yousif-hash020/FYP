"""Cookie-authorized model governance metadata; no artifact upload or inference."""

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.analysis.contracts import Task
from neuroproctor.modules.analysis.registry_contracts import (
    ActiveModel,
    DeploymentCommand,
    EvaluationPolicy,
    GateRecord,
    GovernanceCommand,
    GovernanceRecord,
    ModelRecord,
    RegisterModel,
    SubmitReport,
)
from neuroproctor.modules.analysis.repository import ModelRegistry
from neuroproctor.modules.authorization.router import Current, csrf_guard, request_id

router = APIRouter(prefix="/api/v1/models", tags=["models"])


def registry(request: Request) -> ModelRegistry:
    resolved = request.app.state.model_registry
    if resolved is None:
        raise ApiError("MODEL_REGISTRY_NOT_CONFIGURED", "Model registry is unavailable", 503)
    return cast(ModelRegistry, resolved)


Registry = Annotated[ModelRegistry, Depends(registry)]


@router.post("", response_model=ModelRecord, dependencies=[Depends(csrf_guard)])
async def register(
    body: RegisterModel, request: Request, current: Current, repo: Registry
) -> ModelRecord:
    return await repo.register(current, body, request_id(request))


@router.post("/evaluation-policies", response_model=GateRecord, dependencies=[Depends(csrf_guard)])
async def gate(
    body: EvaluationPolicy, request: Request, current: Current, repo: Registry
) -> GateRecord:
    return await repo.gate(current, body, request_id(request))


@router.post("/reports", response_model=UUID, dependencies=[Depends(csrf_guard)])
async def report(body: SubmitReport, request: Request, current: Current, repo: Registry) -> UUID:
    return await repo.report(current, body, request_id(request))


@router.get("/tasks/{task}/active", response_model=ActiveModel)
async def active(task: Task, request: Request, current: Current, repo: Registry) -> ActiveModel:
    return await repo.active(current, task, request_id(request))


@router.post(
    "/tasks/{task}/promote", response_model=ActiveModel, dependencies=[Depends(csrf_guard)]
)
async def promote(
    task: Task, body: DeploymentCommand, request: Request, current: Current, repo: Registry
) -> ActiveModel:
    return await repo.deploy(current, task, "PROMOTE", body, request_id(request))


@router.post(
    "/tasks/{task}/rollback", response_model=ActiveModel, dependencies=[Depends(csrf_guard)]
)
async def rollback(
    task: Task, body: DeploymentCommand, request: Request, current: Current, repo: Registry
) -> ActiveModel:
    return await repo.deploy(current, task, "ROLLBACK", body, request_id(request))


@router.get("/{model_id}", response_model=ModelRecord)
async def read(model_id: UUID, request: Request, current: Current, repo: Registry) -> ModelRecord:
    return await repo.read(current, model_id, request_id(request))


@router.post(
    "/{model_id}/approve", response_model=GovernanceRecord, dependencies=[Depends(csrf_guard)]
)
async def approve(
    model_id: UUID, body: GovernanceCommand, request: Request, current: Current, repo: Registry
) -> GovernanceRecord:
    return await repo.decide(current, model_id, "APPROVE", body, request_id(request))


@router.post(
    "/{model_id}/revoke", response_model=GovernanceRecord, dependencies=[Depends(csrf_guard)]
)
async def revoke(
    model_id: UUID, body: GovernanceCommand, request: Request, current: Current, repo: Registry
) -> GovernanceRecord:
    return await repo.decide(current, model_id, "REVOKE", body, request_id(request))
