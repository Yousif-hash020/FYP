"""Privacy-redacted structured logging and distributed tracing utilities."""

from __future__ import annotations

import json
import logging
import re
import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from neuroproctor.modules.telemetry.models import TraceContext

logger = logging.getLogger("neuroproctor.telemetry")

# Patterns and key names that must NEVER be persisted or exposed in logs
SENSITIVE_KEY_SUBSTRINGS = (
    "password",
    "secret",
    "authorization",
    "cookie",
    "token",
    "embedding",
    "vector",
    "biometric",
    "private_key",
    "ssn",
    "pin",
    "credential",
    "apikey",
)

EMAIL_REGEX = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
BEARER_TOKEN_REGEX = re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)
JWT_REGEX = re.compile(r"eyJ[A-Za-z0-9-_]+\.eyJ[A-Za-z0-9-_]+\.[A-Za-z0-9-_]+")


class PrivacyRedactor:
    """Recursively redacts credentials, biometrics, tokens, and PII from telemetry dictionaries."""

    @classmethod
    def redact_value(cls, key: str | None, value: Any) -> Any:
        if key is not None and any(s in key.lower() for s in SENSITIVE_KEY_SUBSTRINGS):
            return "[REDACTED]"

        if isinstance(value, dict):
            return {str(k): cls.redact_value(str(k), v) for k, v in value.items()}
        if isinstance(value, list):
            return [cls.redact_value(None, item) for item in value]
        if isinstance(value, tuple):
            return tuple(cls.redact_value(None, item) for item in value)
        if isinstance(value, str):
            return cls.redact_string(value)
        return value

    @classmethod
    def redact_string(cls, text: str) -> str:
        text = BEARER_TOKEN_REGEX.sub("Bearer [REDACTED]", text)
        text = JWT_REGEX.sub("[REDACTED_JWT]", text)
        text = EMAIL_REGEX.sub("[REDACTED_EMAIL]", text)
        return text


def extract_trace_context(headers: Mapping[bytes | str, bytes | str]) -> TraceContext:
    """Extracts or mints distributed trace context (W3C traceparent or X-Trace-ID)."""
    norm_headers: dict[str, str] = {}
    for k, v in headers.items():
        k_str = k.decode("latin-1") if isinstance(k, bytes) else str(k)
        v_str = v.decode("latin-1") if isinstance(v, bytes) else str(v)
        norm_headers[k_str.lower()] = v_str

    # 1. Check standard W3C traceparent (version-trace_id-parent_id-flags)
    traceparent = norm_headers.get("traceparent")
    if traceparent:
        parts = traceparent.strip().split("-")
        if len(parts) == 4 and len(parts[1]) == 32 and len(parts[2]) == 16:
            sampled = parts[3] == "01"
            return TraceContext(
                trace_id=parts[1],
                parent_span_id=parts[2],
                span_id=uuid.uuid4().hex[:16],
                sampled=sampled,
            )

    # 2. Check X-Trace-ID
    trace_id = norm_headers.get("x-trace-id")
    if trace_id:
        clean_trace_id = re.sub(r"[^a-zA-Z0-9-]", "", trace_id)[:64]
        if clean_trace_id:
            return TraceContext(
                trace_id=clean_trace_id,
                span_id=uuid.uuid4().hex[:16],
                sampled=True,
            )

    # 3. Check X-Request-ID or mint fresh trace
    req_id = norm_headers.get("x-request-id")
    trace_id = req_id if req_id and len(req_id) <= 64 else uuid.uuid4().hex
    return TraceContext(
        trace_id=trace_id,
        span_id=uuid.uuid4().hex[:16],
        sampled=True,
    )


class StructuredTelemetryLogger:
    """Emits standardized, privacy-redacted JSON log records."""

    def __init__(self, name: str = "neuroproctor.telemetry") -> None:
        self._logger = logging.getLogger(name)

    def format_record(
        self,
        event: str,
        *,
        trace_id: str | None = None,
        request_id: str | None = None,
        tenant_id: str | None = None,
        principal_id: str | None = None,
        duration_ms: float | None = None,
        status_code: int | None = None,
        method: str | None = None,
        path: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> str:
        record: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event": event,
        }
        if trace_id is not None:
            record["trace_id"] = trace_id
        if request_id is not None:
            record["request_id"] = request_id
        if tenant_id is not None:
            record["tenant_id"] = tenant_id
        if principal_id is not None:
            record["principal_id"] = principal_id
        if duration_ms is not None:
            record["duration_ms"] = round(duration_ms, 2)
        if status_code is not None:
            record["status_code"] = status_code
        if method is not None:
            record["method"] = method
        if path is not None:
            record["path"] = path

        if context:
            record["context"] = PrivacyRedactor.redact_value("context", context)

        return json.dumps(record, separators=(",", ":"))

    def log_event(
        self,
        level: int,
        event: str,
        **kwargs: Any,
    ) -> None:
        formatted = self.format_record(event, **kwargs)
        self._logger.log(level, formatted)

    def info(self, event: str, **kwargs: Any) -> None:
        self.log_event(logging.INFO, event, **kwargs)

    def warning(self, event: str, **kwargs: Any) -> None:
        self.log_event(logging.WARNING, event, **kwargs)

    def error(self, event: str, **kwargs: Any) -> None:
        self.log_event(logging.ERROR, event, **kwargs)
