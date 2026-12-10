from __future__ import annotations

import asyncio
import hashlib
import time
from datetime import UTC, datetime
from typing import Protocol, cast
from uuid import uuid4

from redis.asyncio import Redis
from sqlalchemy import delete, select

from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.identity.admin_models import AuthSessionRow
from neuroproctor.modules.identity.models import OIDCChallenge, UserSession


def _key(prefix: str, opaque_id: str) -> str:
    digest = hashlib.sha256(opaque_id.encode("utf-8")).hexdigest()
    return f"neuroproctor:identity:{prefix}:{digest}"


def _subject_key(issuer: str, subject: str) -> str:
    return _key("subject-sessions", f"{issuer}\0{subject}")


class IdentityStore(Protocol):
    async def save_challenge(
        self, transaction_id: str, challenge: OIDCChallenge, ttl: int
    ) -> None: ...

    async def pop_challenge(self, transaction_id: str) -> OIDCChallenge | None: ...

    async def save_session(self, session: UserSession, ttl: int) -> None: ...

    async def get_session(self, session_id: str) -> UserSession | None: ...

    async def delete_session(self, session_id: str) -> None: ...

    async def delete_subject_sessions(self, issuer: str, subject: str) -> None: ...

    async def deactivate_subject(self, issuer: str, subject: str) -> None: ...

    async def subject_is_active(self, issuer: str, subject: str) -> bool: ...

    async def consume_rate_limit(self, bucket: str, limit: int, window: int) -> bool: ...


class InMemoryIdentityStore:
    """Test-only store. Production application construction uses Redis."""

    def __init__(self) -> None:
        self._challenges: dict[str, OIDCChallenge] = {}
        self._sessions: dict[str, UserSession] = {}
        self._rate_limits: dict[str, tuple[float, int]] = {}
        self._disabled_subjects: set[str] = set()
        self._challenge_expiry: dict[str, float] = {}
        self._lock = asyncio.Lock()

    async def save_challenge(self, transaction_id: str, challenge: OIDCChallenge, ttl: int) -> None:
        async with self._lock:
            key = _key("challenge", transaction_id)
            self._challenges[key] = challenge
            self._challenge_expiry[key] = time.monotonic() + ttl

    async def pop_challenge(self, transaction_id: str) -> OIDCChallenge | None:
        async with self._lock:
            key = _key("challenge", transaction_id)
            challenge = self._challenges.pop(key, None)
            expires_at = self._challenge_expiry.pop(key, 0)
            return challenge if expires_at > time.monotonic() else None

    async def save_session(self, session: UserSession, ttl: int) -> None:
        del ttl
        async with self._lock:
            self._sessions[_key("session", session.session_id)] = session

    async def get_session(self, session_id: str) -> UserSession | None:
        async with self._lock:
            session = self._sessions.get(_key("session", session_id))
            if session and _subject_key(session.issuer, session.subject) in self._disabled_subjects:
                return None
            return session

    async def delete_session(self, session_id: str) -> None:
        async with self._lock:
            self._sessions.pop(_key("session", session_id), None)

    async def delete_subject_sessions(self, issuer: str, subject: str) -> None:
        async with self._lock:
            self._sessions = {
                key: session
                for key, session in self._sessions.items()
                if session.issuer != issuer or session.subject != subject
            }

    async def consume_rate_limit(self, bucket: str, limit: int, window: int) -> bool:
        now = time.monotonic()
        key = _key("rate", bucket)
        async with self._lock:
            expires_at, count = self._rate_limits.get(key, (now + window, 0))
            if expires_at <= now:
                expires_at, count = now + window, 0
            count += 1
            self._rate_limits[key] = (expires_at, count)
            return count <= limit

    async def deactivate_subject(self, issuer: str, subject: str) -> None:
        async with self._lock:
            self._disabled_subjects.add(_subject_key(issuer, subject))
        await self.delete_subject_sessions(issuer, subject)

    async def subject_is_active(self, issuer: str, subject: str) -> bool:
        async with self._lock:
            return _subject_key(issuer, subject) not in self._disabled_subjects


class DatabaseIdentityStore:
    """Persistent, multi-worker shared session store backed by the relational database.

    Enforces global session revocation, cross-worker synchronization,
    and restart survival without requiring an external Redis broker.
    """

    def __init__(self, db_manager: DatabaseManager | None = None) -> None:
        self._db = db_manager or DatabaseManager.get_instance()
        self._rate_limits: dict[str, tuple[float, int]] = {}
        self._disabled_subjects: set[str] = set()
        self._challenges: dict[str, tuple[OIDCChallenge, float]] = {}
        self._lock = asyncio.Lock()

    async def save_challenge(self, transaction_id: str, challenge: OIDCChallenge, ttl: int) -> None:
        async with self._lock:
            key = _key("challenge", transaction_id)
            self._challenges[key] = (challenge, time.monotonic() + ttl)

    async def pop_challenge(self, transaction_id: str) -> OIDCChallenge | None:
        async with self._lock:
            key = _key("challenge", transaction_id)
            item = self._challenges.pop(key, None)
            if item is None:
                return None
            challenge, expires_at = item
            return challenge if expires_at > time.monotonic() else None

    async def save_session(self, session: UserSession, ttl: int) -> None:
        del ttl
        sess_hash = hashlib.sha256(session.session_id.encode("utf-8")).hexdigest()
        now = datetime.now(UTC)

        def _persist() -> None:
            with self._db.session_scope() as db_session:
                existing = db_session.scalar(
                    select(AuthSessionRow).where(AuthSessionRow.session_id_hash == sess_hash)
                )
                if existing is not None:
                    existing.session_data = session.model_dump(mode="json")
                    existing.expires_at = session.expires_at
                else:
                    row = AuthSessionRow(
                        id=uuid4(),
                        session_id_hash=sess_hash,
                        session_data=session.model_dump(mode="json"),
                        issuer=session.issuer,
                        subject=session.subject,
                        institution_id=session.institution_id,
                        expires_at=session.expires_at,
                        created_at=now,
                    )
                    db_session.add(row)

        await asyncio.to_thread(_persist)

    async def get_session(self, session_id: str) -> UserSession | None:
        sess_hash = hashlib.sha256(session_id.encode("utf-8")).hexdigest()
        now_ts = int(time.time())

        def _fetch() -> UserSession | None:
            with self._db.session_scope() as db_session:
                row = db_session.scalar(
                    select(AuthSessionRow).where(AuthSessionRow.session_id_hash == sess_hash)
                )
                if row is None:
                    return None
                if row.expires_at <= now_ts:
                    db_session.delete(row)
                    return None
                try:
                    return UserSession.model_validate(row.session_data)
                except Exception:
                    return None

        session = await asyncio.to_thread(_fetch)
        if session and not await self.subject_is_active(session.issuer, session.subject):
            return None
        return session

    async def delete_session(self, session_id: str) -> None:
        sess_hash = hashlib.sha256(session_id.encode("utf-8")).hexdigest()

        def _delete() -> None:
            with self._db.session_scope() as db_session:
                row = db_session.scalar(
                    select(AuthSessionRow).where(AuthSessionRow.session_id_hash == sess_hash)
                )
                if row is not None:
                    db_session.delete(row)

        await asyncio.to_thread(_delete)

    async def delete_subject_sessions(self, issuer: str, subject: str) -> None:
        def _delete_all() -> None:
            with self._db.session_scope() as db_session:
                db_session.execute(
                    delete(AuthSessionRow).where(
                        AuthSessionRow.issuer == issuer,
                        AuthSessionRow.subject == subject,
                    )
                )

        await asyncio.to_thread(_delete_all)

    async def consume_rate_limit(self, bucket: str, limit: int, window: int) -> bool:
        now = time.monotonic()
        key = _key("rate", bucket)
        async with self._lock:
            expires_at, count = self._rate_limits.get(key, (now + window, 0))
            if expires_at <= now:
                expires_at, count = now + window, 0
            count += 1
            self._rate_limits[key] = (expires_at, count)
            return count <= limit

    async def deactivate_subject(self, issuer: str, subject: str) -> None:
        async with self._lock:
            self._disabled_subjects.add(_subject_key(issuer, subject))
        await self.delete_subject_sessions(issuer, subject)

    async def subject_is_active(self, issuer: str, subject: str) -> bool:
        async with self._lock:
            return _subject_key(issuer, subject) not in self._disabled_subjects


class RedisIdentityStore:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    @classmethod
    def from_url(cls, url: str) -> RedisIdentityStore:
        return cls(
            Redis.from_url(
                url,
                decode_responses=True,
                socket_connect_timeout=3,
                socket_timeout=3,
                max_connections=32,
            )
        )

    async def save_challenge(self, transaction_id: str, challenge: OIDCChallenge, ttl: int) -> None:
        await self._redis.set(
            _key("challenge", transaction_id), challenge.model_dump_json(), ex=ttl
        )

    async def pop_challenge(self, transaction_id: str) -> OIDCChallenge | None:
        raw = await self._getdel(_key("challenge", transaction_id))
        return OIDCChallenge.model_validate_json(raw) if raw else None

    async def save_session(self, session: UserSession, ttl: int) -> None:
        subject_key = _subject_key(session.issuer, session.subject)
        async with self._redis.pipeline(transaction=True) as pipeline:
            pipeline.set(_key("session", session.session_id), session.model_dump_json(), ex=ttl)
            pipeline.sadd(subject_key, session.session_id)
            pipeline.expire(subject_key, ttl)
            await pipeline.execute()

    async def get_session(self, session_id: str) -> UserSession | None:
        raw = await self._redis.get(_key("session", session_id))
        session = UserSession.model_validate_json(raw) if raw else None
        if session is not None and not await self.subject_is_active(
            session.issuer, session.subject
        ):
            return None
        return session

    async def delete_session(self, session_id: str) -> None:
        session = await self.get_session(session_id)
        async with self._redis.pipeline(transaction=True) as pipeline:
            pipeline.delete(_key("session", session_id))
            if session is not None:
                pipeline.srem(_subject_key(session.issuer, session.subject), session_id)
            await pipeline.execute()

    async def delete_subject_sessions(self, issuer: str, subject: str) -> None:
        subject_key = _subject_key(issuer, subject)
        session_ids = await self._redis.smembers(subject_key)
        keys = [_key("session", cast(str, session_id)) for session_id in session_ids]
        async with self._redis.pipeline(transaction=True) as pipeline:
            if keys:
                pipeline.delete(*keys)
            pipeline.delete(subject_key)
            await pipeline.execute()

    async def consume_rate_limit(self, bucket: str, limit: int, window: int) -> bool:
        key = _key("rate", bucket)
        script = (
            "local count = redis.call('INCR', KEYS[1]); "
            "if count == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end; "
            "return count"
        )
        count = await self._redis.eval(script, 1, key, window)
        return int(count) <= limit

    async def deactivate_subject(self, issuer: str, subject: str) -> None:
        await self._redis.set(_key("disabled", f"{issuer}\0{subject}"), "1")
        await self.delete_subject_sessions(issuer, subject)

    async def subject_is_active(self, issuer: str, subject: str) -> bool:
        return not bool(await self._redis.exists(_key("disabled", f"{issuer}\0{subject}")))

    async def close(self) -> None:
        await self._redis.aclose()

    async def _getdel(self, key: str) -> str | None:
        result = await self._redis.getdel(key)
        return cast(str | None, result)
