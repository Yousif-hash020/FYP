"""Intelligent model router for Gemini AI tasks."""

from __future__ import annotations

import re
from typing import Literal

from neuroproctor.modules.gemini.config import GeminiConfig

TaskTier = Literal["chat", "reasoning", "escalation", "router", "embedding"]


class ModelRouter:
    """Routes queries to optimal Gemini model tiers to optimize latency and cost."""

    def __init__(self, config: GeminiConfig | None = None) -> None:
        self.config = config or GeminiConfig.load_from_environment()

    def select_model(self, prompt: str, requested_tier: TaskTier | None = None) -> tuple[str, str]:
        """Selects the best model and provides a routing reason."""
        if not self.config.enable_model_routing and not requested_tier:
            return self.config.chat_model, "Model routing disabled; default chat model chosen"

        if requested_tier == "router":
            return self.config.router_model, "Explicit lightweight router tier requested"
        if requested_tier == "reasoning":
            return self.config.reasoning_model, "Explicit advanced reasoning tier requested"
        if requested_tier == "escalation":
            return self.config.escalation_model, "Explicit maximum reasoning escalation tier requested"
        if requested_tier == "embedding":
            return self.config.embedding_model, "Embedding model requested"
        if requested_tier == "chat":
            return self.config.chat_model, "Explicit chat tier requested"

        prompt_len = len(prompt.split())
        prompt_lower = prompt.lower()

        # Heuristic intent classification for routing
        complex_keywords = [
            "cross-session", "investigate", "compare", "forensic", "correlation",
            "detailed analysis", "contradiction", "generate full report", "multi-step"
        ]
        simple_keywords = [
            "classify", "intent", "route", "extract id", "yes or no", "format date"
        ]

        if any(k in prompt_lower for k in simple_keywords) or prompt_len < 6:
            return self.config.router_model, f"Query classified as lightweight classification/routing (len={prompt_len})"

        if any(k in prompt_lower for k in complex_keywords) or prompt_len > 250:
            return self.config.reasoning_model, f"Query classified as complex cross-session/forensic reasoning (len={prompt_len})"

        return self.config.chat_model, "Standard conversational proctoring query routed to fast flash tier"
