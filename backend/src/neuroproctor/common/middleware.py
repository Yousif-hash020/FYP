import json
import logging
import re
import time
import uuid

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("neuroproctor.request")


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers_dict = dict(scope.get("headers", []))
        request_id = self._safe_request_id(headers_dict.get(b"x-request-id"))
        trace_id = self._safe_trace_id(
            headers_dict.get(b"x-trace-id") or headers_dict.get(b"traceparent"), request_id
        )
        scope.setdefault("state", {})["request_id"] = request_id
        scope["state"]["trace_id"] = trace_id
        started = time.perf_counter()
        status_code = 500

        async def send_with_headers(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                headers = list(message.get("headers", []))
                headers.extend(
                    [
                        (b"x-request-id", request_id.encode("ascii")),
                        (b"x-trace-id", trace_id.encode("ascii")),
                        (b"x-content-type-options", b"nosniff"),
                        (b"x-frame-options", b"DENY"),
                        (b"referrer-policy", b"no-referrer"),
                        (b"cache-control", b"no-store"),
                        (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
                    ]
                )
                message["headers"] = headers
            await send(message)

        try:
            await self.app(scope, receive, send_with_headers)
        finally:
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            matched_path = getattr(scope.get("route"), "path", "/unmatched")
            record = {
                "event": "http_request",
                "request_id": request_id,
                "trace_id": trace_id,
                "method": scope.get("method"),
                # The raw untrusted path can contain PII or an injected credential.
                # Matched route templates preserve diagnostics without identifiers.
                "path": matched_path,
                "status_code": status_code,
                "duration_ms": duration_ms,
            }
            logger.info(json.dumps(record, separators=(",", ":")))

            # Record telemetry metric if engine is mounted
            app = scope.get("app")
            telemetry_engine = getattr(getattr(app, "state", None), "telemetry_engine", None)
            if telemetry_engine is not None:
                telemetry_engine.record_api_call(
                    endpoint=matched_path,
                    method=str(scope.get("method") or "GET"),
                    duration_ms=duration_ms,
                    is_error=status_code >= 400,
                )

    @staticmethod
    def _safe_request_id(raw: bytes | None) -> str:
        if raw is not None:
            try:
                candidate = raw.decode("ascii")
                parsed = uuid.UUID(candidate)
                return str(parsed)
            except (UnicodeDecodeError, ValueError):
                pass
        return str(uuid.uuid4())

    @staticmethod
    def _safe_trace_id(raw: bytes | None, default_id: str) -> str:
        if raw is not None:
            # Latin-1 decodes every byte; these bounded string operations have
            # no recoverable parsing exception to suppress.
            candidate = raw.decode("latin-1").strip()
            if candidate.startswith("00-") and len(candidate.split("-")) == 4:
                parts = candidate.split("-")
                if len(parts[1]) == 32:
                    return parts[1]
            cleaned = re.sub(r"[^a-zA-Z0-9-]", "", candidate)[:64]
            if cleaned:
                return cleaned
        return default_id
