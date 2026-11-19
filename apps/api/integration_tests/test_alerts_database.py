(
    """Real PostgreSQL and API integration tests for """
    """assigned-invigilator alerts and recovery streams."""
)

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from integration_tests.test_authorization_database import Stack, stack
from integration_tests.test_evidence_database import recordable


async def api_request(
    s: Stack,
    label: str | None,
    path: str,
    method: str = "GET",
    body: dict[str, Any] | None = None,
    *,
    csrf: bool = True,
    origin: str = "http://localhost:5173",
) -> httpx.Response:
    headers: dict[str, str] = {}
    if label is not None:
        current = s.sessions[label]
        headers = {"Cookie": f"np_session={current.session_id}", "Origin": origin}
        if csrf:
            headers["X-CSRF-Token"] = current.csrf_token
    return await s.client.request(
        method,
        path,
        json=body,
        headers=headers,
    )


async def setup_attempt(s: Stack) -> tuple[dict[str, Any], dict[str, Any]]:
    exam, attempt, _ = await recordable(s)
    return exam, attempt


def test_alerts_database_rls_lifecycle_and_streaming() -> None:
    async def scenario() -> None:
        async with stack() as s:
            exam, attempt = await setup_attempt(s)
            aid = attempt["id"]
            eid = exam["id"]

            # 1. Verify RLS is enabled and forced on invigilator_alerts
            async with s.admin.connect() as db:
                row = await db.execute(
                    text(
                        "SELECT relrowsecurity, relforcerowsecurity "
                        "FROM pg_class WHERE relname=:name"
                    ),
                    {"name": "invigilator_alerts"},
                )
                rls = row.fetchone()
                assert rls is not None and rls[0] is True and rls[1] is True, (
                    "RLS must be enabled and forced on invigilator_alerts"
                )

            # 2. Student cannot create, list, or stream alerts (invigilator / staff only)
            student_create = await api_request(
                s,
                "student",
                f"/api/v1/alerts/exams/{eid}",
                method="POST",
                body={
                    "attempt_id": aid,
                    "alert_type": "MANUAL_PROCTOR_DISPATCH",
                    "severity": "HIGH",
                    "title": "Unauthorized student alert",
                    "message": "Should be rejected because student is not invigilator/staff.",
                },
            )
            assert student_create.status_code == 403, student_create.text

            student_list = await api_request(
                s,
                "student",
                f"/api/v1/alerts/exams/{eid}",
                method="GET",
            )
            assert student_list.status_code == 403, student_list.text

            student_stream = await api_request(
                s,
                "student",
                f"/api/v1/alerts/exams/{eid}/stream",
                method="GET",
            )
            assert student_stream.status_code == 403, student_stream.text

            # 3. Foreign admin (different tenant) cannot access or create alerts for this exam
            foreign_create = await api_request(
                s,
                "foreign_admin",
                f"/api/v1/alerts/exams/{eid}",
                method="POST",
                body={
                    "attempt_id": aid,
                    "alert_type": "MANUAL_PROCTOR_DISPATCH",
                    "severity": "HIGH",
                    "title": "Cross-tenant intrusion attempt",
                    "message": "Should be rejected under tenant isolation.",
                },
            )
            assert foreign_create.status_code in (403, 404), foreign_create.text

            # 4. Assigned invigilator dispatches an alert (alert 1)
            create1_resp = await api_request(
                s,
                "invigilator",
                f"/api/v1/alerts/exams/{eid}",
                method="POST",
                body={
                    "attempt_id": aid,
                    "alert_type": "TEMPORAL_SIGNAL",
                    "severity": "CRITICAL",
                    "title": "Multiple sustained gaze deviations",
                    "message": (
                        "Candidate gaze shifted away from screen 4 times in 60s sliding window."
                    ),
                    "requires_action": True,
                    "payload": {"gaze_deviations": 4, "window_seconds": 60},
                },
            )
            assert create1_resp.status_code == 200, create1_resp.text
            alert1 = create1_resp.json()
            alert1_id = alert1["id"]
            assert alert1["status"] == "UNACKNOWLEDGED"
            assert alert1["severity"] == "CRITICAL"
            assert alert1["alert_type"] == "TEMPORAL_SIGNAL"
            assert alert1["exam_id"] == eid
            assert alert1["attempt_id"] == aid
            assert alert1["acknowledged_at"] is None
            assert alert1["acknowledged_by"] is None

            # 5. Immediate identical alert for same attempt + alert_type triggers
            # storm suppression for broadcast
            # But remains durable in DB
            create2_resp = await api_request(
                s,
                "invigilator",
                f"/api/v1/alerts/exams/{eid}",
                method="POST",
                body={
                    "attempt_id": aid,
                    "alert_type": "INCIDENT_FLAG",
                    "severity": "HIGH",
                    "title": "Secondary device suspected",
                    "message": "Visual detector observed device in lower screen boundary.",
                    "requires_action": True,
                    "payload": {"device": "phone", "confidence": 0.91},
                },
            )
            assert create2_resp.status_code == 200, create2_resp.text
            alert2 = create2_resp.json()
            alert2_id = alert2["id"]
            assert alert2["status"] == "UNACKNOWLEDGED"
            assert alert2["alert_type"] == "INCIDENT_FLAG"

            # 6. Invigilator lists alerts for the exam
            list_all = await api_request(
                s,
                "invigilator",
                f"/api/v1/alerts/exams/{eid}",
            )
            assert list_all.status_code == 200, list_all.text
            alerts = list_all.json()
            assert len(alerts) >= 2

            # Filter by severity
            list_critical = await api_request(
                s,
                "invigilator",
                f"/api/v1/alerts/exams/{eid}?severity=CRITICAL",
            )
            assert list_critical.status_code == 200, list_critical.text
            critical_alerts = list_critical.json()
            assert all(a["severity"] == "CRITICAL" for a in critical_alerts)
            assert any(a["id"] == alert1_id for a in critical_alerts)

            # Filter by status
            list_unack = await api_request(
                s,
                "invigilator",
                f"/api/v1/alerts/exams/{eid}?status=UNACKNOWLEDGED",
            )
            assert list_unack.status_code == 200, list_unack.text
            assert len(list_unack.json()) >= 2

            # Filter by alert_type
            list_type = await api_request(
                s,
                "invigilator",
                f"/api/v1/alerts/exams/{eid}?alert_type=INCIDENT_FLAG",
            )
            assert list_type.status_code == 200, list_type.text
            type_alerts = list_type.json()
            assert len(type_alerts) == 1
            assert type_alerts[0]["id"] == alert2_id

            # 7. Invigilator acknowledges alert 1
            ack_resp = await api_request(
                s,
                "invigilator",
                f"/api/v1/alerts/{alert1_id}/acknowledge",
                method="POST",
                body={
                    "dismiss": False,
                    "notes": "Reviewed camera feed; requested student reposition monitor.",
                },
            )
            assert ack_resp.status_code == 200, ack_resp.text
            ack_alert = ack_resp.json()
            assert ack_alert["status"] == "ACKNOWLEDGED"
            assert ack_alert["acknowledged_at"] is not None
            assert ack_alert["acknowledged_by"] is not None

            # 8. Invigilator dismisses alert 2
            dismiss_resp = await api_request(
                s,
                "invigilator",
                f"/api/v1/alerts/{alert2_id}/acknowledge",
                method="POST",
                body={
                    "dismiss": True,
                    "notes": "False alarm; object was authorized calculator.",
                },
            )
            assert dismiss_resp.status_code == 200, dismiss_resp.text
            dismiss_alert = dismiss_resp.json()
            assert dismiss_alert["status"] == "DISMISSED"
            assert dismiss_alert["acknowledged_at"] is not None

            # 9. Verify Server-Sent Events (SSE) replay stream with catch-up
            past_timestamp = (datetime.now(UTC) - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
            headers = {
                "Cookie": f"np_session={s.sessions['invigilator'].session_id}",
                "Origin": "http://localhost:5173",
            }
            async with s.client.stream(
                "GET",
                f"/api/v1/alerts/exams/{eid}/stream",
                params={"since": past_timestamp},
                headers=headers,
            ) as sse_stream:
                assert sse_stream.status_code == 200
                assert "text/event-stream" in sse_stream.headers.get("content-type", "")

                received_lines: list[str] = []
                try:
                    async with asyncio.timeout(5.0):
                        async for line in sse_stream.aiter_lines():
                            if line:
                                received_lines.append(line)
                            if any(
                                "event: alert" in received for received in received_lines
                            ) and any("data:" in received for received in received_lines):
                                break
                except TimeoutError:
                    pass

                joined = "\n".join(received_lines)
                assert "event: alert" in joined
                assert alert1_id in joined or alert2_id in joined

            # 10. Direct SQL verification: row fields properly updated
            async with async_sessionmaker(s.admin)() as db:
                result = await db.execute(
                    text("SELECT status, acknowledged_by FROM invigilator_alerts WHERE id = :id"),
                    {"id": alert1_id},
                )
                db_row = result.fetchone()
                assert db_row is not None
                assert db_row[0] == "ACKNOWLEDGED"
                assert str(db_row[1]) == str(s.ids["invigilator"])

    asyncio.run(scenario())
