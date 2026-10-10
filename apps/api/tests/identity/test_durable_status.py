import asyncio

import pytest

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.identity.service import IdentityService
from neuroproctor.modules.identity.store import InMemoryIdentityStore
from tests.identity.test_service import FakeProvider


def test_durable_status_denies_future_login_and_existing_sessions() -> None:
    async def scenario() -> None:
        active = True

        async def status(current: UserSession) -> bool:
            assert current.issued_at_ms > 0
            return active

        store, provider = InMemoryIdentityStore(), FakeProvider()
        service = IdentityService(
            store, provider, transaction_ttl=300, session_ttl=3600, current_status=status
        )
        started = await service.begin_login("/app/access")
        completed = await service.complete_login(
            started.transaction_id, provider.state, "authorization-code"
        )
        active = False
        with pytest.raises(ApiError) as revoked:
            await service.session(completed.session.session_id)
        assert revoked.value.code == "IDENTITY_DEACTIVATED"
        assert await store.get_session(completed.session.session_id) is None
        started = await service.begin_login("/app/access")
        with pytest.raises(ApiError) as denied:
            await service.complete_login(
                started.transaction_id, provider.state, "authorization-code"
            )
        assert denied.value.code == "IDENTITY_DEACTIVATED"

    asyncio.run(scenario())


def test_durable_status_outage_does_not_allow_login() -> None:
    async def scenario() -> None:
        async def unavailable(current: UserSession) -> bool:
            raise ApiError("AUTHORIZATION_UNAVAILABLE", "Institutional access is unavailable", 503)

        provider = FakeProvider()
        service = IdentityService(
            InMemoryIdentityStore(),
            provider,
            transaction_ttl=300,
            session_ttl=3600,
            current_status=unavailable,
        )
        started = await service.begin_login("/app/access")
        with pytest.raises(ApiError) as denied:
            await service.complete_login(
                started.transaction_id, provider.state, "authorization-code"
            )
        assert denied.value.status_code == 503

    asyncio.run(scenario())


def test_action_rate_budget_is_per_authenticated_identity_and_action() -> None:
    async def scenario() -> None:
        provider = FakeProvider()
        service = IdentityService(
            InMemoryIdentityStore(), provider, transaction_ttl=300, session_ttl=3600
        )
        started = await service.begin_login("/app/access")
        complete = await service.complete_login(
            started.transaction_id, provider.state, "authorization-code"
        )
        current = complete.session
        await service.enforce_action_rate(current, "roles", limit=1)
        with pytest.raises(ApiError) as limited:
            await service.enforce_action_rate(current, "roles", limit=1)
        assert limited.value.status_code == 429
        await service.enforce_action_rate(current, "other", limit=1)
        await service.enforce_action_rate(
            current.model_copy(update={"subject": "other-synthetic"}), "roles", limit=1
        )

    asyncio.run(scenario())


def test_login_binds_server_session_to_durable_generation_not_wall_clock() -> None:
    async def scenario() -> None:
        epoch = 7

        async def issue(issuer: str, subject: str) -> int | None:
            assert issuer == "https://idp.example" and subject == "subject-1"
            return epoch

        async def current_status(current: UserSession) -> bool:
            return current.session_epoch == epoch

        store, provider = InMemoryIdentityStore(), FakeProvider()
        service = IdentityService(
            store,
            provider,
            transaction_ttl=300,
            session_ttl=3600,
            issue_epoch=issue,
            current_status=current_status,
        )
        started = await service.begin_login("/app/access")
        complete = await service.complete_login(
            started.transaction_id, provider.state, "authorization-code"
        )
        assert complete.session.session_epoch == 7
        assert (await service.session(complete.session.session_id)).session_epoch == 7
        epoch = 8
        with pytest.raises(ApiError) as revoked:
            await service.session(complete.session.session_id)
        assert revoked.value.code == "IDENTITY_DEACTIVATED"

    asyncio.run(scenario())
