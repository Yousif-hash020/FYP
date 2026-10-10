"""Synthetic Redis contract and bounded HTTP denial-path load; not capacity certification."""

from __future__ import annotations

import asyncio
import hashlib
import json
import secrets
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx
from redis.asyncio import Redis

from neuroproctor.modules.identity.models import OIDCChallenge, UserSession
from neuroproctor.modules.identity.store import RedisIdentityStore

ROOT = Path(__file__).resolve().parents[1]


async def main() -> None:
    fixture = secrets.token_urlsafe(24)
    redis = Redis.from_url(
        "redis://127.0.0.1:6379/0",
        decode_responses=True,
        socket_connect_timeout=3,
        socket_timeout=3,
        max_connections=32,
    )
    store = RedisIdentityStore(redis)
    try:
        challenge = OIDCChallenge(
            state="synthetic",
            nonce="synthetic",
            code_verifier="synthetic",
            return_to="/",
        )
        await store.save_challenge(fixture, challenge, 30)
        consumed = await asyncio.gather(
            *(store.pop_challenge(fixture) for _ in range(20))
        )
        assert sum(item is not None for item in consumed) == 1
        limited = await asyncio.gather(
            *(store.consume_rate_limit(fixture, 10, 1) for _ in range(20))
        )
        assert sum(limited) == 10
        await store.save_challenge(fixture, challenge, 1)
        await asyncio.sleep(1.2)
        assert await store.pop_challenge(fixture) is None
        assert await store.consume_rate_limit(fixture, 10, 1)
        session = UserSession(
            session_id=fixture,
            csrf_token=fixture,
            issuer="https://synthetic.example.invalid",
            subject=fixture,
            display_name="Synthetic fixture",
            email=None,
            authenticated_at=int(time.time()),
            expires_at=int(time.time()) + 30,
        )
        await store.save_session(session, 30)
        assert await store.get_session(fixture) is not None
        await store.delete_subject_sessions(session.issuer, fixture)
        assert await store.get_session(fixture) is None
        await store.save_session(session, 30)
        await store.deactivate_subject(session.issuer, fixture)
        assert await store.get_session(fixture) is None
        assert not await store.subject_is_active(session.issuer, fixture)
        durations: list[float] = []
        semaphore = asyncio.Semaphore(5)
        async with httpx.AsyncClient(
            base_url="http://127.0.0.1:8000", timeout=10
        ) as client:
            deadline = time.monotonic() + 15
            while True:
                proxied = await client.get("http://127.0.0.1:5173/api/v1/auth/session")
                if proxied.status_code == 401:
                    assert proxied.json()["code"] == "AUTHENTICATION_REQUIRED"
                    break
                assert time.monotonic() < deadline, (
                    "nginx did not recover after API recreation"
                )
                await asyncio.sleep(0.5)

            async def denied() -> None:
                async with semaphore:
                    started = time.perf_counter()
                    response = await client.get("/api/v1/auth/session")
                    assert response.status_code == 401
                    assert response.json()["code"] == "AUTHENTICATION_REQUIRED"
                    durations.append((time.perf_counter() - started) * 1000)

            await asyncio.gather(*(denied() for _ in range(50)))
        durations.sort()
        result = {
            "timestamp": datetime.now(UTC).isoformat(),
            "scope": "synthetic Redis contracts and unauthenticated session denial only",
            "requests": 50,
            "concurrency": 5,
            "failures": 0,
            "p50_ms": round(durations[24], 2),
            "p95_ms": round(durations[47], 2),
            "production_capacity_evaluated": False,
            "proxy_recreated_api_recovered": True,
        }
        output = ROOT / "artifacts" / "test-results" / "identity-resilience.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result))
    finally:
        # Remove only this fixture's hashed keys, never flush the shared store.
        for prefix, value in (
            ("disabled", f"https://synthetic.example.invalid\0{fixture}"),
            ("rate", fixture),
        ):
            await redis.delete(
                f"neuroproctor:identity:{prefix}:{hashlib.sha256(value.encode()).hexdigest()}"
            )
        await store.delete_session(fixture)
        await store.pop_challenge(fixture)
        await store.close()


if __name__ == "__main__":
    asyncio.run(main())
