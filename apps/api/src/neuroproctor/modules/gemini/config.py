"""Gemini configuration parser and validator."""

from __future__ import annotations

import os
import re
from pathlib import Path
from pydantic import BaseModel, Field


def _clean_str(val: str | None) -> str | None:
    if val is None:
        return None
    cleaned = val.strip().strip("'\"").strip()
    return cleaned if cleaned else None


def normalize_model_identifier(model: str) -> str:
    """Ensures model identifier has canonical 'models/' prefix."""
    m = model.strip()
    if not m:
        return "models/gemini-2.5-flash"
    if not m.startswith("models/"):
        return f"models/{m}"
    return m


def _load_env_file(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    if not path.is_file():
        return data
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            key, val = line.split("=", 1)
            cleaned_key = key.strip()
            cleaned_val = _clean_str(val)
            if cleaned_key and cleaned_val is not None:
                data[cleaned_key] = cleaned_val
    return data


class GeminiConfig(BaseModel):
    """Configuration for official Google Gemini Developer API."""

    api_key: str | None = None
    gemini_model: str | None = None
    chat_model: str = "models/gemini-2.5-flash"
    reasoning_model: str = "models/gemini-2.5-flash"
    escalation_model: str = "models/gemini-3.1-pro-preview"
    router_model: str = "models/gemini-3.1-flash-lite"
    embedding_model: str = "models/gemini-embedding-001"
    enable_streaming: bool = True
    enable_model_routing: bool = True
    enable_caching: bool = True
    request_timeout_seconds: float = 25.0
    max_retries: int = 3
    base_url: str = "https://generativelanguage.googleapis.com/v1beta"

    @classmethod
    def load_from_environment(cls) -> GeminiConfig:
        # Search upwards for root containing .env
        curr = Path(__file__).resolve().parent
        root_dir = None
        for _ in range(8):
            if (curr / ".env").is_file():
                root_dir = curr
                break
            curr = curr.parent
        if root_dir is None:
            root_dir = Path.cwd()

        env_dict = _load_env_file(root_dir / ".env")
        api_env_dict = _load_env_file(root_dir / "apps" / "api" / ".env")
        merged = {**env_dict, **api_env_dict, **os.environ}

        api_key = _clean_str(
            merged.get("GEMINI_API_KEY")
            or merged.get("NEUROPROCTOR_GEMINI_API_KEY")
            or os.environ.get("GEMINI_API_KEY")
        )

        # Primary model selection via GEMINI_MODEL as standard configuration
        configured_base_model = (
            _clean_str(merged.get("GEMINI_MODEL"))
            or _clean_str(os.environ.get("GEMINI_MODEL"))
        )
        default_model = normalize_model_identifier(configured_base_model) if configured_base_model else "models/gemini-2.5-flash"

        chat_model = (
            normalize_model_identifier(_clean_str(merged.get("GEMINI_CHAT_MODEL")))
            if _clean_str(merged.get("GEMINI_CHAT_MODEL"))
            else default_model
        )
        reasoning_model = (
            normalize_model_identifier(_clean_str(merged.get("GEMINI_REASONING_MODEL")))
            if _clean_str(merged.get("GEMINI_REASONING_MODEL"))
            else default_model
        )
        escalation_model = (
            normalize_model_identifier(_clean_str(merged.get("GEMINI_ESCALATION_MODEL")))
            if _clean_str(merged.get("GEMINI_ESCALATION_MODEL"))
            else "models/gemini-3.1-pro-preview"
        )
        router_model = (
            normalize_model_identifier(_clean_str(merged.get("GEMINI_ROUTER_MODEL")))
            if _clean_str(merged.get("GEMINI_ROUTER_MODEL"))
            else "models/gemini-3.1-flash-lite"
        )
        embedding_model = (
            normalize_model_identifier(_clean_str(merged.get("GEMINI_EMBEDDING_MODEL")))
            if _clean_str(merged.get("GEMINI_EMBEDDING_MODEL"))
            else "models/gemini-embedding-001"
        )

        streaming = merged.get("GEMINI_ENABLE_STREAMING", "true").lower() in ("true", "1", "yes")
        routing = merged.get("GEMINI_ENABLE_MODEL_ROUTING", "true").lower() in ("true", "1", "yes")
        caching = merged.get("GEMINI_ENABLE_CACHING", "true").lower() in ("true", "1", "yes")

        return cls(
            api_key=api_key,
            gemini_model=configured_base_model,
            chat_model=chat_model,
            reasoning_model=reasoning_model,
            escalation_model=escalation_model,
            router_model=router_model,
            embedding_model=embedding_model,
            enable_streaming=streaming,
            enable_model_routing=routing,
            enable_caching=caching,
        )
