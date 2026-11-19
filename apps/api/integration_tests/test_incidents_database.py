(
    """Real PostgreSQL and API integration tests for """
    """incident lifecycle and cryptographic chain of custody."""
)

from __future__ import annotations

import asyncio
from typing import Any
from uuid import UUID

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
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


def test_incidents_database_rls_immutability_and_chain_of_custody() -> None:
    async def scenario() -> None:
        async with stack() as s:
            exam, attempt = await setup_attempt(s)
            aid = attempt["id"]

            # 1. Verify RLS enabled and forced on incidents and incident_actions
            async with s.admin.connect() as db:
                for table in ("incidents", "incident_actions"):
                    row = await db.execute(
                        text(
                            "SELECT relrowsecurity, relforcerowsecurity "
                            "FROM pg_class WHERE relname=:name"
                        ),
                        {"name": table},
                    )
                    rls = row.fetchone()
                    assert rls is not None and rls[0] is True and rls[1] is True, (
                        f"RLS not forced on {table}"
                    )

            # 2. Student cannot create an incident (staff only)
            student_create = await api_request(
                s,
                "student",
                f"/api/v1/incidents/attempts/{aid}",
                method="POST",
                body={
                    "incident_type": "PHONE_DETECTED",
                    "severity": "HIGH",
                    "title": "Unauthorized student self flag",
                    "summary": "Should be rejected because student is not invigilator/staff.",
                },
            )
            assert student_create.status_code == 403, student_create.text

            # 3. Invigilator creates an incident record
            create_resp = await api_request(
                s,
                "invigilator",
                f"/api/v1/incidents/attempts/{aid}",
                method="POST",
                body={
                    "incident_type": "PHONE_DETECTED",
                    "severity": "HIGH",
                    "title": "Suspected unauthorized mobile phone detected",
                    "summary": (
                        "Visual detector observed device in lower "
                        "screen boundary with UNKNOWN_OWNERSHIP."
                    ),
                    "start_pts": 1000,
                    "end_pts": 2500,
                    "evidence_data": {"device_type": "phone", "confidence": 0.88},
                },
            )
            assert create_resp.status_code == 200, create_resp.text
            incident = create_resp.json()
            incident_id = incident["id"]
            assert incident["incident_type"] == "PHONE_DETECTED"
            assert incident["severity"] == "HIGH"
            assert incident["status"] == "DETECTED"
            assert incident["legal_hold"] is False
            assert incident["requires_human_review"] is True
            assert len(incident["actions"]) == 1

            genesis_action = incident["actions"][0]
            assert genesis_action["action_type"] == "CREATE"
            assert genesis_action["prev_hash"] == "0" * 64
            assert len(genesis_action["event_sha256"]) == 64

            # 4. Chain of custody progression: Staff begins review
            action1_resp = await api_request(
                s,
                "invigilator",
                f"/api/v1/incidents/{incident_id}/actions",
                method="POST",
                body={
                    "action_type": "STATUS_CHANGE",
                    "to_status": "UNDER_REVIEW",
                    "notes": "Invigilator began manual inspection of camera feed.",
                },
            )
            assert action1_resp.status_code == 200, action1_resp.text
            updated_incident = action1_resp.json()
            assert updated_incident["status"] == "UNDER_REVIEW"
            assert len(updated_incident["actions"]) == 2
            a1 = updated_incident["actions"][1]
            assert a1["prev_hash"] == genesis_action["event_sha256"]

            # 5. Append note
            action2_resp = await api_request(
                s,
                "invigilator",
                f"/api/v1/incidents/{incident_id}/actions",
                method="POST",
                body={
                    "action_type": "ADD_NOTE",
                    "notes": (
                        "Reviewed audio/video stream segment: device reflection clearly visible."
                    ),
                },
            )
            assert action2_resp.status_code == 200, action2_resp.text
            incident2 = action2_resp.json()
            assert len(incident2["actions"]) == 3
            a2 = incident2["actions"][2]
            assert a2["prev_hash"] == a1["event_sha256"]

            # 6. Escalate / verify anomaly with legal hold
            action3_resp = await api_request(
                s,
                "invigilator",
                f"/api/v1/incidents/{incident_id}/actions",
                method="POST",
                body={
                    "action_type": "STATUS_CHANGE",
                    "to_status": "VERIFIED_ANOMALY",
                    "notes": (
                        "Proctor confirmed unauthorized communication device usage; hold applied."
                    ),
                },
            )
            assert action3_resp.status_code == 200, action3_resp.text
            incident3 = action3_resp.json()
            assert incident3["status"] == "VERIFIED_ANOMALY"
            assert incident3["legal_hold"] is True
            assert len(incident3["actions"]) == 4

            # 7. Release legal hold
            action4_resp = await api_request(
                s,
                "invigilator",
                f"/api/v1/incidents/{incident_id}/actions",
                method="POST",
                body={
                    "action_type": "RELEASE_HOLD",
                    "notes": "Academic misconduct committee resolved inquiry.",
                },
            )
            assert action4_resp.status_code == 200, action4_resp.text
            incident4 = action4_resp.json()
            assert incident4["legal_hold"] is False
            assert len(incident4["actions"]) == 5

            # 8. Cryptographic Chain of Custody Verification API
            verify_resp = await api_request(
                s,
                "invigilator",
                f"/api/v1/incidents/{incident_id}/chain",
            )
            assert verify_resp.status_code == 200, verify_resp.text
            verification = verify_resp.json()
            assert verification["is_valid"] is True
            assert verification["total_actions"] == 5
            assert verification["broken_at_action_id"] is None
            assert "verified successfully" in verification["details"]

            # 9. Verify Action Immutability: direct SQL UPDATE or DELETE on
            # incident_actions is blocked
            async with async_sessionmaker(s.admin)() as db:
                with pytest.raises(DBAPIError, match="Incident.*actions are immutable"):
                    async with db.begin():
                        await db.execute(
                            text("UPDATE incident_actions SET notes = 'Malicious alteration'")
                        )
                with pytest.raises(DBAPIError, match="Incident.*actions are immutable"):
                    async with db.begin():
                        await db.execute(
                            text("DELETE FROM incident_actions WHERE incident_id = :incident_id"),
                            {"incident_id": UUID(str(incident_id))},
                        )

            # 10. List incidents with filters
            list_resp = await api_request(
                s,
                "invigilator",
                f"/api/v1/incidents/attempts/{aid}?incident_type=PHONE_DETECTED",
            )
            assert list_resp.status_code == 200, list_resp.text
            incidents_list = list_resp.json()
            assert len(incidents_list) == 1
            assert incidents_list[0]["id"] == incident_id

            # 11. Student can view their own incident
            student_view = await api_request(
                s,
                "student",
                f"/api/v1/incidents/{incident_id}",
            )
            assert student_view.status_code == 200, student_view.text
            assert student_view.json()["id"] == incident_id

            # Student cannot append action
            student_append = await api_request(
                s,
                "student",
                f"/api/v1/incidents/{incident_id}/actions",
                method="POST",
                body={
                    "action_type": "ADD_NOTE",
                    "notes": "Student trying to modify audit trail",
                },
            )
            assert student_append.status_code == 403, student_append.text

            # 12. Tenant Isolation: foreign tenant cannot access incident
            foreign_resp = await api_request(
                s,
                "foreign_admin",
                f"/api/v1/incidents/{incident_id}",
            )
            assert foreign_resp.status_code in (403, 404)

    asyncio.run(scenario())
