"""Explicit HTTP fault-injected control units; actual SFU checks are separate."""

import asyncio
import secrets
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.media.control import LiveKitControl
from neuroproctor.modules.media.tokens import LiveKitSigner


@pytest.mark.parametrize("status", [302, 401, 403, 500])
def test_control_error_is_safe_bounded_and_never_redirected(
    status: int, caplog: pytest.LogCaptureFixture
) -> None:
    async def scenario() -> None:
        key = secrets.token_urlsafe(32)
        signer = LiveKitSigner("synthetic", SecretStr(key))
        control = LiveKitControl("http://synthetic.invalid", signer)
        await control.client.aclose()
        seen = 0

        def fault(request: httpx.Request) -> httpx.Response:
            nonlocal seen
            seen += 1
            assert request.headers["authorization"].startswith("Bearer ")
            return httpx.Response(
                status,
                content=(key + "x" * 100000).encode(),
                headers={"Location": "http://other.invalid"},
            )

        control.client = httpx.AsyncClient(
            transport=httpx.MockTransport(fault), follow_redirects=False
        )
        try:
            with pytest.raises(ApiError) as err:
                await control.create(uuid4())
            assert err.value.code == "MEDIA_CONTROL_UNAVAILABLE"
            assert seen == 1 and key not in caplog.text and "other.invalid" not in caplog.text
        finally:
            await control.close()

    asyncio.run(scenario())


def test_removal_of_absent_participant_is_idempotent_and_unknown_operation_denied() -> None:
    async def scenario() -> None:
        control = LiveKitControl(
            "http://synthetic.invalid",
            LiveKitSigner("synthetic", SecretStr(secrets.token_urlsafe(32))),
        )
        await control.client.aclose()
        control.client = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda _: httpx.Response(404))
        )
        try:
            await control.remove(uuid4(), uuid4())
            with pytest.raises(ValueError, match="Unsupported"):
                await control.request("DeleteRoom", uuid4(), {})
        finally:
            await control.close()

    asyncio.run(scenario())
