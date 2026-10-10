import json
import logging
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
        request_id = self._safe_request_id(dict(scope.get("headers", [])).get(b"x-request-id"))
        scope.setdefault("state", {})["request_id"] = request_id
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
            record = {
                "event": "http_request",
                "request_id": request_id,
                "method": scope.get("method"),
                # The raw untrusted path can contain PII or an injected credential.
                # Matched route templates preserve diagnostics without identifiers.
                "path": getattr(scope.get("route"), "path", "/unmatched"),
                "status_code": status_code,
                "duration_ms": round((time.perf_counter() - started) * 1000, 2),
            }
            logger.info(json.dumps(record, separators=(",", ":")))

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
