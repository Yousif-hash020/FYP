"""In-memory pub/sub broadcaster for assigned-invigilator real-time alerts with SSE delivery."""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from typing import ClassVar
from uuid import UUID

from neuroproctor.modules.alerts.contracts import InvigilatorAlert


class AlertBroadcaster:
    """Manages real-time alert subscriptions, queue bounds, backpressure, and storm mitigation."""

    DEFAULT_COOLDOWN_SECONDS: ClassVar[float] = 5.0
    MAX_QUEUE_SIZE: ClassVar[int] = 100

    def __init__(
        self,
        cooldown_seconds: float = DEFAULT_COOLDOWN_SECONDS,
        max_queue_size: int = MAX_QUEUE_SIZE,
    ) -> None:
        self.cooldown_seconds = cooldown_seconds
        self.max_queue_size = max_queue_size
        # Mapping: (institution_id, exam_id) -> set of asyncio.Queue[InvigilatorAlert]
        self._exam_subscribers: dict[tuple[UUID, UUID], set[asyncio.Queue[InvigilatorAlert]]] = {}
        # Mapping: (institution_id, group_session_id) -> set of asyncio.Queue[InvigilatorAlert]
        self._session_subscribers: dict[tuple[UUID, UUID], set[asyncio.Queue[InvigilatorAlert]]] = {}
        # Mapping: institution_id -> set of asyncio.Queue[InvigilatorAlert] (admin stream)
        self._inst_subscribers: dict[UUID, set[asyncio.Queue[InvigilatorAlert]]] = {}

        # Backward compatibility alias
        self._subscribers = self._exam_subscribers

        # Mapping: (attempt_id, alert_type) -> float timestamp of last broadcast
        self._last_alert_time: dict[tuple[UUID, str], float] = {}
        self._lock = asyncio.Lock()

    def is_cooldown_active(self, attempt_id: UUID, alert_type: str) -> bool:
        now = time.monotonic()
        key = (attempt_id, alert_type)
        last = self._last_alert_time.get(key, 0.0)
        return (now - last) < self.cooldown_seconds

    def record_alert(self, attempt_id: UUID, alert_type: str) -> None:
        self._last_alert_time[(attempt_id, alert_type)] = time.monotonic()

    async def publish(self, alert: InvigilatorAlert) -> int:
        """Broadcast an alert to all active subscribers for the specific exam, session, or institution."""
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

        # Update storm cooldown tracker
        self.record_alert(alert.attempt_id, alert.alert_type)

        delivered = 0
        for queue in target_queues:
            try:
                # Non-blocking put; if queue full, drop oldest and put new
                if queue.full():
                    with suppress(asyncio.QueueEmpty):
                        queue.get_nowait()
                queue.put_nowait(alert)
                delivered += 1
            except asyncio.QueueFull:
                # Durable history remains available to a saturated subscriber.
                continue
        return delivered

    @asynccontextmanager
    async def subscribe(
        self,
        institution_id: UUID,
        exam_id: UUID,
    ) -> AsyncIterator[asyncio.Queue[InvigilatorAlert]]:
        """Register a subscriber queue for an exam feed with automatic cleanup on exit."""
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
        """Register a subscriber queue for a specific group examination session feed."""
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
        """Register a subscriber queue for institution-wide administrative alert monitoring."""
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
