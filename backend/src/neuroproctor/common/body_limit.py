"""Bounded buffering for small JSON APIs, including chunked requests."""

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class RequestBodyLimitMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        max_bytes: int = 65536,
        upload_max_bytes: int = 15 * 1024 * 1024,
    ) -> None:
        self.app = app
        self.max_bytes = max_bytes
        self.upload_max_bytes = upload_max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("method") not in {"POST", "PUT", "PATCH"}:
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        effective_max = (
            self.upload_max_bytes
            if any(p in path for p in ("/face-enrollment", "/media", "/evidence", "/frames", "/enrollment", "/inference/frame", "/dual-camera"))
            else self.max_bytes
        )

        raw_length = dict(scope.get("headers", [])).get(b"content-length")
        try:
            length = int(raw_length) if raw_length is not None else 0
            if length < 0:
                raise ValueError("negative length")
        except ValueError:
            await self._deny(scope, receive, send, 400, "REQUEST_LENGTH_INVALID")
            return
        if length > effective_max:
            await self._deny(scope, receive, send, 413, "REQUEST_TOO_LARGE")
            return
        chunks: list[bytes] = []
        size = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            data = message.get("body", b"")
            size += len(data)
            if size > effective_max:
                await self._deny(scope, receive, send, 413, "REQUEST_TOO_LARGE")
                return
            if data:
                chunks.append(data)
            if not message.get("more_body", False):
                break
        body = b"".join(chunks)
        supplied = False

        async def buffered_receive() -> Message:
            nonlocal supplied
            if not supplied:
                supplied = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, buffered_receive, send)

    @staticmethod
    async def _deny(scope: Scope, receive: Receive, send: Send, status: int, code: str) -> None:
        response = JSONResponse(
            {
                "code": code,
                "message": "Request body was rejected",
                "request_id": scope.get("state", {}).get("request_id", "unavailable"),
            },
            status_code=status,
        )
        await response(scope, receive, send)
