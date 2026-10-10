import asyncio

from fastapi.testclient import TestClient
from starlette.types import Message, Scope

from neuroproctor.common.body_limit import RequestBodyLimitMiddleware
from neuroproctor.common.config import Settings
from neuroproctor.main import create_app


def test_oversized_api_json_rejected_before_parsing_or_authentication() -> None:
    client = TestClient(create_app(Settings(environment="test", oidc_issuer=None)))
    response = client.post("/api/v1/authorization/assignments", content=b"x" * 65537)
    assert response.status_code == 413
    assert response.json()["code"] == "REQUEST_TOO_LARGE"
    assert response.headers["x-request-id"] == response.json()["request_id"]


def test_chunked_body_bound_and_small_body_passthrough() -> None:
    async def scenario(size: int) -> tuple[bool, list[Message]]:
        invoked = False
        responses: list[Message] = []
        messages: list[Message] = [
            {"type": "http.request", "body": b"a" * size, "more_body": True},
            {"type": "http.request", "body": b"b" * size, "more_body": False},
        ]

        async def receive() -> Message:
            return messages.pop(0)

        async def send(message: Message) -> None:
            responses.append(message)

        async def app(scope: Scope, inner_receive: object, inner_send: object) -> None:
            nonlocal invoked
            invoked = True

        scope: Scope = {
            "type": "http",
            "method": "POST",
            "headers": [],
            "state": {"request_id": "synthetic"},
        }
        await RequestBodyLimitMiddleware(app)(scope, receive, send)
        return invoked, responses

    invoked, messages = asyncio.run(scenario(32769))
    assert not invoked
    assert messages[0]["status"] == 413
    invoked, _ = asyncio.run(scenario(32768))
    assert invoked
