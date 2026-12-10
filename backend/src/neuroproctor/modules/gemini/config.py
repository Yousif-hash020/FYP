"""Gemini configuration parser and validator."""

from __future__ import annotations

import os
from pathlib import Path
from pydantic import BaseModel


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
        # Search upwards for backend/.env or root .env
        curr = Path(__file__).resolve().parent
        backend_dir = None
        for _ in range(8):
            if (curr / ".env").is_file():
                backend_dir = curr
                break
            if (curr / "backend" / ".env").is_file():
                backend_dir = curr / "backend"
                break
            curr = curr.parent
        if backend_dir is None:
            backend_dir = Path.cwd() / "backend" if (Path.cwd() / "backend").is_dir() else Path.cwd()

        env_dict = _load_env_file(backend_dir / ".env")
        merged = {**env_dict, **os.environ}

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

        chat_raw = _clean_str(merged.get("GEMINI_CHAT_MODEL"))
        chat_model = normalize_model_identifier(chat_raw) if chat_raw else default_model
        reasoning_raw = _clean_str(merged.get("GEMINI_REASONING_MODEL"))
        reasoning_model = normalize_model_identifier(reasoning_raw) if reasoning_raw else default_model
        escalation_raw = _clean_str(merged.get("GEMINI_ESCALATION_MODEL"))
        escalation_model = (
            normalize_model_identifier(escalation_raw)
            if escalation_raw
            else "models/gemini-3.1-pro-preview"
        )
        router_raw = _clean_str(merged.get("GEMINI_ROUTER_MODEL"))
        router_model = (
            normalize_model_identifier(router_raw)
            if router_raw
            else "models/gemini-3.1-flash-lite"
        )
        embedding_raw = _clean_str(merged.get("GEMINI_EMBEDDING_MODEL"))
        embedding_model = (
            normalize_model_identifier(embedding_raw)
            if embedding_raw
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
