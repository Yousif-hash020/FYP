"""Atomic repository for assigned-invigilator alert delivery, replay, and acknowledgements."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable, Coroutine
from datetime import datetime
from typing import Any, cast
from uuid import UUID, uuid4

from sqlalchemy import select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.alerts.broadcaster import AlertBroadcaster
from neuroproctor.modules.alerts.contracts import (
    AcknowledgeAlertRequest,
    AlertQuery,
    AlertSeverity,
    AlertStatus,
    AlertType,
    CreateAlertRequest,
    InvigilatorAlert,
)
from neuroproctor.modules.alerts.models import InvigilatorAlertRow, now
from neuroproctor.modules.alerts.ports import (
    AttemptAlertAccessPort,
    ExamAlertAccessPort,
    ExamInvigilatorAdmission,
)
from neuroproctor.modules.authorization.repository import AuthorizationRepository
from neuroproctor.modules.identity.models import UserSession


def row_to_view(row: InvigilatorAlertRow) -> InvigilatorAlert:
    return InvigilatorAlert(
        id=row.id,
        institution_id=row.institution_id,
        exam_id=row.exam_id,
        attempt_id=row.attempt_id,
        student_id=row.student_id,
        severity=cast(AlertSeverity, row.severity),
        alert_type=cast(AlertType, row.alert_type),
        title=row.title,
        message=row.message,
        source_id=row.source_id,
        payload=row.payload,
        status=cast(AlertStatus, row.status),
        requires_action=row.requires_action,
        created_at=row.created_at,
        acknowledged_at=row.acknowledged_at,
        acknowledged_by=row.acknowledged_by,
    )


class AlertRepository:
    """Manages alert persistence, durable recovery queues, acknowledgements, and SSE streaming."""

    def __init__(
        self,
        access: AuthorizationRepository,
        exam_access: ExamAlertAccessPort,
        attempt_access: AttemptAlertAccessPort,
        broadcaster: AlertBroadcaster | None = None,
    ) -> None:
        self.access = access
        self.exam_access = exam_access
        self.attempt_access = attempt_access
        self.broadcaster = broadcaster or AlertBroadcaster()

    async def create_alert(
        self,
        current: UserSession,
        exam_id: UUID,
        request: CreateAlertRequest,
    ) -> InvigilatorAlert:
        """Create a durable alert for an exam and broadcast to assigned invigilators."""
        async with self.access.transaction(current) as tx:
            await self.exam_access.authorize_exam(tx, current, exam_id)
            admission = await self.attempt_access.authorize_attempt(tx, current, request.attempt_id)
            if not admission.is_staff:
                raise ApiError("AUTHORIZATION_DENIED", "Only staff may generate alerts", 403)
            if admission.exam_id != exam_id:
                raise ApiError("INVALID_ARGUMENT", "Attempt does not belong to specified exam", 400)

            # Check for duplicate alert storm suppression
            is_suppressed = self.broadcaster.is_cooldown_active(
                request.attempt_id, request.alert_type
            )

            created_at = now()
            alert_id = uuid4()
            row = InvigilatorAlertRow(
                id=alert_id,
                institution_id=admission.institution_id,
                exam_id=exam_id,
                attempt_id=request.attempt_id,
                student_id=admission.student_id,
                severity=request.severity,
                alert_type=request.alert_type,
                title=request.title,
                message=request.message,
                source_id=request.source_id,
                payload=request.payload,
                status="UNACKNOWLEDGED",
                requires_action=request.requires_action,
                created_at=created_at,
            )
            tx.session.add(row)
            await tx.session.flush()

            view = row_to_view(row)

        # Broadcast if not storm-suppressed
        if not is_suppressed:
            await self.broadcaster.publish(view)

        return view

    async def list_alerts(
        self,
        current: UserSession,
        exam_id: UUID,
        query: AlertQuery,
    ) -> list[InvigilatorAlert]:
        (
            """Query alert history for an exam with optional """
            """status, severity, and catch-up timestamps."""
        )
        async with self.access.transaction(current) as tx:
            await self.exam_access.authorize_exam(tx, current, exam_id)

            stmt = select(InvigilatorAlertRow).where(
                InvigilatorAlertRow.institution_id == tx.principal.institution_id,
                InvigilatorAlertRow.exam_id == exam_id,
            )
            if query.status is not None:
                stmt = stmt.where(InvigilatorAlertRow.status == query.status)
            if query.severity is not None:
                stmt = stmt.where(InvigilatorAlertRow.severity == query.severity)
            if query.alert_type is not None:
                stmt = stmt.where(InvigilatorAlertRow.alert_type == query.alert_type)
            if query.since is not None:
                stmt = stmt.where(InvigilatorAlertRow.created_at > query.since)

            stmt = stmt.order_by(InvigilatorAlertRow.created_at.asc()).limit(query.limit)
            rows = (await tx.session.scalars(stmt)).all()
            return [row_to_view(r) for r in rows]

    async def acknowledge_alert(
        self,
        current: UserSession,
        alert_id: UUID,
        request: AcknowledgeAlertRequest,
    ) -> InvigilatorAlert:
        """Acknowledge or dismiss an alert; records actor identity and audit timestamp."""
        async with self.access.transaction(current) as tx:
            row = await tx.session.get(InvigilatorAlertRow, alert_id)
            if row is None or row.institution_id != tx.principal.institution_id:
                raise ApiError("RESOURCE_NOT_FOUND", "Alert not found", 404)

            # Ensure actor is assigned invigilator on the exam
            await self.exam_access.authorize_exam(tx, current, row.exam_id)

            action_time = now()
            row.status = "DISMISSED" if request.dismiss else "ACKNOWLEDGED"
            row.acknowledged_at = action_time
            row.acknowledged_by = tx.principal.id

            await tx.session.flush()
            return row_to_view(row)

    async def authorize_exam_access(
        self,
        current: UserSession,
        exam_id: UUID,
    ) -> ExamInvigilatorAdmission:
        """Verify actor has assigned invigilator or administrative access to the exam."""
        async with self.access.transaction(current) as tx:
            return await self.exam_access.authorize_exam(tx, current, exam_id)

    async def stream_alerts(
        self,
        current: UserSession,
        exam_id: UUID,
        since: datetime | None = None,
        is_disconnected: Callable[[], Coroutine[Any, Any, bool]] | None = None,
    ) -> AsyncIterator[str]:
        """Yield Server-Sent Events (SSE) for assigned invigilators with reconnect catch-up."""
        # 1. Authorize exam access
        async with self.access.transaction(current) as tx:
            admission = await self.exam_access.authorize_exam(tx, current, exam_id)
            institution_id = admission.institution_id

            # 2. Replay catch-up alerts if since is provided
            catch_up_alerts: list[InvigilatorAlert] = []
            if since is not None:
                stmt = (
                    select(InvigilatorAlertRow)
                    .where(
                        InvigilatorAlertRow.institution_id == institution_id,
                        InvigilatorAlertRow.exam_id == exam_id,
                        InvigilatorAlertRow.created_at > since,
                    )
                    .order_by(InvigilatorAlertRow.created_at.asc())
                    .limit(50)
                )
                rows = (await tx.session.scalars(stmt)).all()
                catch_up_alerts = [row_to_view(r) for r in rows]

        for alert in catch_up_alerts:
            data = alert.model_dump_json()
            yield f"id: {alert.id}\nevent: alert\ndata: {data}\n\n"

        # 3. Stream live broadcasts with graceful disconnection detection
        async with self.broadcaster.subscribe(institution_id, exam_id) as queue:
            last_keepalive = asyncio.get_running_loop().time()
            while True:
                if is_disconnected is not None and await is_disconnected():
                    break
                try:
                    alert = await asyncio.wait_for(queue.get(), timeout=1.0)
                    data = alert.model_dump_json()
                    yield f"id: {alert.id}\nevent: alert\ndata: {data}\n\n"
                except TimeoutError:
                    if is_disconnected is not None and await is_disconnected():
                        break
                    now_ts = asyncio.get_running_loop().time()
                    if now_ts - last_keepalive >= 15.0:
                        last_keepalive = now_ts
                        yield ": keepalive\n\n"
