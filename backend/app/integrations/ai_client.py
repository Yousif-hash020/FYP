"""AI Service Integration Client for Backend API."""

from neuroproctor.modules.ai_orchestrator.ai_client import (
    call_ai_service_infer,
    check_ai_service_ready,
    get_ai_http_client,
)

__all__ = ["call_ai_service_infer", "check_ai_service_ready", "get_ai_http_client"]
