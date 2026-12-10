"""Pub/sub broadcaster and broker abstraction for assigned-invigilator real-time alerts with SSE delivery.

Provides:
1. AlertBroker interface decoupling in-memory pub/sub from distributed multi-worker brokers (e.g. Redis).
2. LocalAlertBroker: thread-safe, bounded-queue in-memory broker with overflow handling.
3. AlertBroadcaster: cooldown tracking, anti-storm dampening, and high-level subscription scopes.
"""

from __future__ import annotations

import asyncio
import logging
import time
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager, suppress
from typing import ClassVar
from uuid import UUID

from neuroproctor.modules.alerts.contracts import InvigilatorAlert

logger = logging.getLogger("neuroproctor.alerts.broadcaster")


class AlertBroker(ABC):
    """Abstract pub/sub message broker interface for horizontal multi-worker scalability."""

    @abstractmethod
    async def publish(self, alert: InvigilatorAlert) -> int:
        """Broadcast alert to active subscribers matching exam, session, or institution scope."""
        raise NotImplementedError

    @abstractmethod
    def subscribe(
        self,
        institution_id: UUID,
        exam_id: UUID,
    ) -> AbstractAsyncContextManager[asyncio.Queue[InvigilatorAlert]]:
        """Subscribe to an exam-level alert feed."""
        raise NotImplementedError

    @abstractmethod
    def subscribe_session(
        self,
        institution_id: UUID,
        group_session_id: UUID,
    ) -> AbstractAsyncContextManager[asyncio.Queue[InvigilatorAlert]]:
        """Subscribe to a specific group session alert feed."""
        raise NotImplementedError

    @abstractmethod
    def subscribe_institution(
        self,
        institution_id: UUID,
    ) -> AbstractAsyncContextManager[asyncio.Queue[InvigilatorAlert]]:
        """Subscribe to an institution-wide administrative alert feed."""
        raise NotImplementedError


class LocalAlertBroker(AlertBroker):
    """In-memory pub/sub broker suitable for local single-worker development and tests."""

    def __init__(self, max_queue_size: int = 100) -> None:
        self.max_queue_size = max_queue_size
        self._exam_subscribers: dict[tuple[UUID, UUID], set[asyncio.Queue[InvigilatorAlert]]] = {}
        self._session_subscribers: dict[tuple[UUID, UUID], set[asyncio.Queue[InvigilatorAlert]]] = {}
        self._inst_subscribers: dict[UUID, set[asyncio.Queue[InvigilatorAlert]]] = {}
        self._lock = asyncio.Lock()

    async def publish(self, alert: InvigilatorAlert) -> int:
        """Broadcast an alert to all active queues matching exam, session, or institution scope."""
        exam_key = (alert.institution_id, alert.exam_id)
        session_key = (
            (alert.institution_id, alert.group_session_id)
            if alert.group_session_id
            else None
        )

        async with self._lock:
            target_queues: set[asyncio.Queue[InvigilatorAlert]] = set()
            if exam_key in self._exam_subscribers:
                target_queues.update(self._exam_subscribers[exam_key])
            if session_key and session_key in self._session_subscribers:
                target_queues.update(self._session_subscribers[session_key])
            if alert.institution_id in self._inst_subscribers:
                target_queues.update(self._inst_subscribers[alert.institution_id])

        if not target_queues:
            return 0

        delivered = 0
        for queue in target_queues:
            try:
                if queue.full():
                    with suppress(asyncio.QueueEmpty):
                        queue.get_nowait()
                        logger.warning("ALERT_BROKER: Queue overflow; dropped oldest unread alert to preserve newest.")
                queue.put_nowait(alert)
                delivered += 1
            except asyncio.QueueFull:
                logger.warning("ALERT_BROKER: QueueFull on subscriber queue; durable history remains preserved in DB.")
                continue
        return delivered

    @asynccontextmanager
    async def subscribe(
        self,
        institution_id: UUID,
        exam_id: UUID,
    ) -> AsyncIterator[asyncio.Queue[InvigilatorAlert]]:
        queue: asyncio.Queue[InvigilatorAlert] = asyncio.Queue(maxsize=self.max_queue_size)
        key = (institution_id, exam_id)
        async with self._lock:
            if key not in self._exam_subscribers:
                self._exam_subscribers[key] = set()
            self._exam_subscribers[key].add(queue)

        try:
            yield queue
        finally:
            async with self._lock:
                if key in self._exam_subscribers:
                    self._exam_subscribers[key].discard(queue)
                    if not self._exam_subscribers[key]:
                        del self._exam_subscribers[key]

    @asynccontextmanager
    async def subscribe_session(
        self,
        institution_id: UUID,
        group_session_id: UUID,
    ) -> AsyncIterator[asyncio.Queue[InvigilatorAlert]]:
        queue: asyncio.Queue[InvigilatorAlert] = asyncio.Queue(maxsize=self.max_queue_size)
        key = (institution_id, group_session_id)
        async with self._lock:
            if key not in self._session_subscribers:
                self._session_subscribers[key] = set()
            self._session_subscribers[key].add(queue)

        try:
            yield queue
        finally:
            async with self._lock:
                if key in self._session_subscribers:
                    self._session_subscribers[key].discard(queue)
                    if not self._session_subscribers[key]:
                        del self._session_subscribers[key]

    @asynccontextmanager
    async def subscribe_institution(
        self,
        institution_id: UUID,
    ) -> AsyncIterator[asyncio.Queue[InvigilatorAlert]]:
        queue: asyncio.Queue[InvigilatorAlert] = asyncio.Queue(maxsize=self.max_queue_size)
        async with self._lock:
            if institution_id not in self._inst_subscribers:
                self._inst_subscribers[institution_id] = set()
            self._inst_subscribers[institution_id].add(queue)

        try:
            yield queue
        finally:
            async with self._lock:
                if institution_id in self._inst_subscribers:
                    self._inst_subscribers[institution_id].discard(queue)
                    if not self._inst_subscribers[institution_id]:
                        del self._inst_subscribers[institution_id]


class AlertBroadcaster:
    """Manages real-time alert subscriptions, queue bounds, backpressure, and storm mitigation."""

    DEFAULT_COOLDOWN_SECONDS: ClassVar[float] = 5.0
    MAX_QUEUE_SIZE: ClassVar[int] = 100

    def __init__(
        self,
        cooldown_seconds: float = DEFAULT_COOLDOWN_SECONDS,
        max_queue_size: int = MAX_QUEUE_SIZE,
        broker: AlertBroker | None = None,
    ) -> None:
        self.cooldown_seconds = cooldown_seconds
        self.max_queue_size = max_queue_size
        self.broker = broker or LocalAlertBroker(max_queue_size=max_queue_size)

        # Mapping: (attempt_id, alert_type) -> float timestamp of last broadcast
        self._last_alert_time: dict[tuple[UUID, str], float] = {}
        self._lock = asyncio.Lock()

    @property
    def _exam_subscribers(self) -> dict[tuple[UUID, UUID], set[asyncio.Queue[InvigilatorAlert]]]:
        if isinstance(self.broker, LocalAlertBroker):
            return self.broker._exam_subscribers
        return {}

    @property
    def _session_subscribers(self) -> dict[tuple[UUID, UUID], set[asyncio.Queue[InvigilatorAlert]]]:
        if isinstance(self.broker, LocalAlertBroker):
            return self.broker._session_subscribers
        return {}

    @property
    def _inst_subscribers(self) -> dict[UUID, set[asyncio.Queue[InvigilatorAlert]]]:
        if isinstance(self.broker, LocalAlertBroker):
            return self.broker._inst_subscribers
        return {}

    @property
    def _subscribers(self) -> dict[tuple[UUID, UUID], set[asyncio.Queue[InvigilatorAlert]]]:
        return self._exam_subscribers

    def is_cooldown_active(self, attempt_id: UUID, alert_type: str) -> bool:
        now_ts = time.monotonic()
        key = (attempt_id, alert_type)
        last = self._last_alert_time.get(key, 0.0)
        return (now_ts - last) < self.cooldown_seconds

    def record_alert(self, attempt_id: UUID, alert_type: str) -> None:
        self._last_alert_time[(attempt_id, alert_type)] = time.monotonic()

    async def publish(self, alert: InvigilatorAlert) -> int:
        """Broadcast an alert via broker after recording storm mitigation cooldown."""
        self.record_alert(alert.attempt_id, alert.alert_type)
        return await self.broker.publish(alert)

    def subscribe(
        self,
        institution_id: UUID,
        exam_id: UUID,
    ) -> AbstractAsyncContextManager[asyncio.Queue[InvigilatorAlert]]:
        """Register a subscriber queue for an exam feed."""
        return self.broker.subscribe(institution_id, exam_id)

    def subscribe_session(
        self,
        institution_id: UUID,
        group_session_id: UUID,
    ) -> AbstractAsyncContextManager[asyncio.Queue[InvigilatorAlert]]:
        """Register a subscriber queue for a specific group examination session feed."""
        return self.broker.subscribe_session(institution_id, group_session_id)

    def subscribe_institution(
        self,
        institution_id: UUID,
    ) -> AbstractAsyncContextManager[asyncio.Queue[InvigilatorAlert]]:
        """Register a subscriber queue for institution-wide administrative alert monitoring."""
        return self.broker.subscribe_institution(institution_id)
