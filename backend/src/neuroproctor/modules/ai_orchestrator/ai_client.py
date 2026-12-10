"""Typed, bounded, resilient client for communicating with NeuroProctor AI Inference Service (Port 8001).
Provides transparent fallback to in-process inference if the dedicated AI daemon is not started.
"""

from __future__ import annotations

import logging
from typing import Any, cast
import httpx

logger = logging.getLogger("neuroproctor.backend.ai_client")

AI_SERVICE_BASE_URL = "http://127.0.0.1:8001"
_client: httpx.AsyncClient | None = None


def get_ai_http_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            base_url=AI_SERVICE_BASE_URL,
            timeout=httpx.Timeout(10.0, connect=2.0),
            limits=httpx.Limits(max_keepalive_connections=10, max_connections=20),
        )
    return _client


async def check_ai_service_ready() -> dict[str, Any] | None:
    """Check readiness of dedicated AI inference service on port 8001."""
    try:
        client = get_ai_http_client()
        resp = await client.get("/internal/v1/ready")
        if resp.status_code == 200:
            return cast(dict[str, Any], resp.json())
    except Exception as ex:
        logger.debug("Dedicated AI service (port 8001) not reachable: %s", ex)
    return None


async def call_ai_service_infer(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Forward inference payload to dedicated AI service on port 8001.
    Returns None if service is unreachable, triggering safe in-process fallback.
    """
    try:
        client = get_ai_http_client()
        resp = await client.post("/internal/v1/infer", json=payload)
        if resp.status_code == 200:
            return cast(dict[str, Any], resp.json())
        logger.warning("AI service returned HTTP %d: %s", resp.status_code, resp.text[:200])
    except httpx.ConnectError:
        logger.debug("AI service connection refused on 127.0.0.1:8001; executing in-process.")
    except Exception as ex:
        logger.warning("Error delegating to AI service: %s; falling back to in-process.", ex)
    return None
