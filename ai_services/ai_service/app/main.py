"""NeuroProctor AI Inference Microservice (FastAPI on Port 8001).
Dedicated GPU inference daemon serving all 8 authoritative computer vision models.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from ai_service.app.inference import GPUInferenceEngine
from ai_service.app.model_registry import ModelRegistry
from ai_service.app.schemas import (
    FrameInferenceRequest,
    ReadinessResponse,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
)
logger = logging.getLogger("neuroproctor.ai_service")

_inference_engine: GPUInferenceEngine | None = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    global _inference_engine
    logger.info("Starting NeuroProctor AI Inference Service on Port 8001...")
    registry = ModelRegistry.get_instance()
    try:
        # Load and warmup all 8 models on GPU
        await asyncio.to_thread(registry.initialize)
        _inference_engine = GPUInferenceEngine()
        logger.info("All 8 AI models warmed and ready on GPU.")
    except Exception as e:
        logger.error("Failed to initialize models during startup: %s", e)

    yield

    logger.info("Shutting down NeuroProctor AI Inference Service...")


app = FastAPI(
    title="NeuroProctor AI Inference Service",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:8000", "http://localhost:8000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/internal/v1/health", tags=["health"])
async def internal_health() -> dict[str, str]:
    """Basic alive check for process monitoring."""
    return {"status": "alive", "service": "neuroproctor-ai-service"}


@app.get("/internal/v1/ready", response_model=ReadinessResponse, tags=["health"])
async def internal_ready() -> ReadinessResponse:
    """Truthful model-by-model readiness check detailing exact execution device and VRAM footprint."""
    registry = ModelRegistry.get_instance()
    readiness = registry.get_readiness()
    return readiness


@app.post("/internal/v1/infer", tags=["inference"])
async def internal_infer(request: FrameInferenceRequest) -> dict[str, Any]:
    """Execute single-pass GPU proctoring inference on frame."""
    global _inference_engine
    if _inference_engine is None:
        registry = ModelRegistry.get_instance()
        if not registry._is_ready:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="AI Models are not ready or still initializing on GPU.",
            )
        _inference_engine = GPUInferenceEngine()

    try:
        result = await _inference_engine.infer(request)
        return result
    except Exception as ex:
        logger.error("Inference failure for session %s: %s", request.group_session_id, ex, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"AI Inference Engine error: {ex}",
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("ai_service.app.main:app", host="127.0.0.1", port=8001, log_level="info")
