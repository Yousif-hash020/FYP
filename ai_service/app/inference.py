"""GPU Inference Engine for NeuroProctor AI Inference Service."""

from __future__ import annotations

import logging
import time
from typing import Any
import torch

from ai_service.app.model_registry import ModelRegistry
from ai_service.app.schemas import (
    CandidateTelemetrySchema,
    DetectedObjectSchema,
    FrameInferenceRequest,
    FrameInferenceResponse,
)
from neuroproctor.modules.ai_orchestrator.inference_service import (
    CentralFaceAIService,
    FrameInferenceRequest as DomainFrameRequest,
)

logger = logging.getLogger("neuroproctor.ai_service.inference")


class GPUInferenceEngine:
    def __init__(self) -> None:
        self.registry = ModelRegistry.get_instance()
        self.face_service = CentralFaceAIService.get_instance()

    async def infer(self, req: FrameInferenceRequest) -> dict[str, Any]:
        """Execute single-pass GPU proctoring inference and return structured telemetry."""
        import base64
        raw_b64 = req.frame_base64
        if "," in raw_b64:
            raw_b64 = raw_b64.split(",", 1)[1]
        image_bytes = base64.b64decode(raw_b64)

        telemetry = await self.face_service.submit_frame(
            group_session_id=req.group_session_id,
            camera_source=req.camera_source,
            image_bytes=image_bytes,
            timestamp_ms=req.timestamp_ms or (time.time() * 1000.0),
            student_id=req.student_id,
            exam_id=req.exam_id,
            institution_id=req.institution_id,
            alert_repo=None,
        )
        return telemetry
