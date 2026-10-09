from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from neuroproctor.common.config import Settings, get_settings

router = APIRouter()
SettingsDependency = Annotated[Settings, Depends(get_settings)]


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["alive", "ready"]
    service: str
    timestamp: datetime


class MetaResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service: str
    release: str
    environment: str
    api_version: Literal["v1"] = "v1"
    ai_disclaimer: str


@router.get("/health/live", response_model=HealthResponse, tags=["health"])
async def live(settings: SettingsDependency) -> HealthResponse:
    return HealthResponse(
        status="alive", service=settings.service_name, timestamp=datetime.now(UTC)
    )


@router.get("/health/ready", response_model=HealthResponse, tags=["health"])
async def ready(settings: SettingsDependency) -> HealthResponse:
    return HealthResponse(
        status="ready", service=settings.service_name, timestamp=datetime.now(UTC)
    )


@router.get("/api/v1/meta", response_model=MetaResponse, tags=["metadata"])
async def meta(settings: SettingsDependency) -> MetaResponse:
    return MetaResponse(
        service=settings.service_name,
        release=settings.release,
        environment=settings.environment,
        ai_disclaimer=(
            "AI observations require authorized human review and are not misconduct findings."
        ),
    )
