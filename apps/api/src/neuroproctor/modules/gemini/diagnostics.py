"""Gemini API connectivity diagnostics and health checks."""

from __future__ import annotations

import time
from typing import Any

from neuroproctor.modules.gemini.client import GeminiClient
from neuroproctor.modules.gemini.config import GeminiConfig


async def run_gemini_diagnostics(client: GeminiClient | None = None) -> dict[str, Any]:
    """Execute live diagnostics against the configured Gemini API."""
    cl = client or GeminiClient()
    cfg = cl.config

    results: dict[str, Any] = {
        "status": "INITIALIZING",
        "api_key_configured": bool(cfg.api_key),
        "api_key_preview": f"{cfg.api_key[:6]}...{cfg.api_key[-4:]}" if cfg.api_key and len(cfg.api_key) > 10 else "None",
        "chat_model": cfg.chat_model,
        "reasoning_model": cfg.reasoning_model,
        "router_model": cfg.router_model,
        "embedding_model": cfg.embedding_model,
        "streaming_enabled": cfg.enable_streaming,
        "model_routing_enabled": cfg.enable_model_routing,
        "tests": {},
    }

    if not cfg.api_key:
        results["status"] = "BLOCKED_NO_API_KEY"
        results["live_verification"] = "BLOCKED"
        results["live_verification_error"] = "BLOCKED: GEMINI_API_KEY is not configured in environment. Live Gemini verification is blocked."
        results["provider"] = "MockGeminiProvider"
        results["message"] = "No GEMINI_API_KEY provided in environment. Operating in grounded mock mode. Live calls are blocked."
        results["metrics"] = cl.metrics.stats()
        return results

    results["provider"] = "GoogleGeminiDeveloperAPI"
    results["live_verification"] = "ACTIVE"

    # 1. Test fast chat model
    start = time.perf_counter()
    try:
        chat_resp = await cl.generate_content(
            prompt="Respond with exact text: NEUROPROCTOR_ONLINE",
            model=cfg.chat_model,
            max_output_tokens=10,
        )
        chat_latency = time.perf_counter() - start
        results["tests"]["chat_generation"] = {
            "status": "PASS" if not chat_resp.get("is_mock") else "MOCK_FALLBACK",
            "latency_ms": round(chat_latency * 1000, 2),
            "response": chat_resp.get("text", "").strip()[:50],
            "model_used": chat_resp.get("model"),
        }
    except Exception as exc:
        results["tests"]["chat_generation"] = {
            "status": "FAIL",
            "error": str(exc),
        }

    # 2. Test embedding model
    start = time.perf_counter()
    try:
        vec = await cl.embed_content("NeuroProctor AI Test")
        emb_latency = time.perf_counter() - start
        results["tests"]["embeddings"] = {
            "status": "PASS",
            "latency_ms": round(emb_latency * 1000, 2),
            "dimensions": len(vec),
            "model_used": cfg.embedding_model,
        }
    except Exception as exc:
        results["tests"]["embeddings"] = {
            "status": "FAIL",
            "error": str(exc),
        }

    # Determine overall status
    test_statuses = [t.get("status") for t in results["tests"].values()]
    if all(s == "PASS" for s in test_statuses):
        results["status"] = "HEALTHY_LIVE_API"
    elif any(s == "PASS" for s in test_statuses):
        results["status"] = "DEGRADED_PARTIAL"
    else:
        results["status"] = "FALLBACK_MOCK"

    results["metrics"] = cl.metrics.stats()
    return results
