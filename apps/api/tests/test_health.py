import json
import re
import uuid

import pytest
from fastapi.testclient import TestClient

from neuroproctor.common.config import Settings
from neuroproctor.main import create_app


def client() -> TestClient:
    return TestClient(create_app(Settings(environment="test")), raise_server_exceptions=False)


def test_liveness_has_secure_headers_and_request_id() -> None:
    response = client().get("/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "alive"
    uuid.UUID(response.headers["x-request-id"])
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["cache-control"] == "no-store"


def test_valid_uuid_request_id_is_propagated() -> None:
    request_id = str(uuid.uuid4())
    response = client().get("/api/v1/meta", headers={"X-Request-ID": request_id})
    assert response.status_code == 200
    assert response.headers["x-request-id"] == request_id
    assert "not misconduct findings" in response.json()["ai_disclaimer"]


def test_untrusted_request_id_is_replaced() -> None:
    response = client().get("/health/ready", headers={"X-Request-ID": "log\ninjection"})
    assert response.status_code == 200
    assert response.headers["x-request-id"] != "log\ninjection"
    assert re.fullmatch(r"[0-9a-f-]{36}", response.headers["x-request-id"])


def test_not_found_uses_safe_error_envelope() -> None:
    response = client().get("/does-not-exist")
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"
    assert response.json()["message"] == "Resource not found"
    assert "traceback" not in response.text.lower()
    uuid.UUID(response.json()["request_id"])


def test_openapi_contains_implemented_routes() -> None:
    response = client().get("/openapi.json")
    assert response.status_code == 200
    assert set(response.json()["paths"]) == {
        "/health/live",
        "/health/ready",
        "/api/v1/meta",
        "/api/v1/auth/login",
        "/api/v1/auth/callback",
        "/api/v1/auth/session",
        "/api/v1/auth/csrf",
        "/api/v1/auth/logout",
        "/api/v1/auth/me",
        "/api/v1/authorization/context",
        "/api/v1/authorization/principals/{principal_id}",
        "/api/v1/authorization/principals/{principal_id}/status",
        "/api/v1/authorization/assignments",
        "/api/v1/authorization/assignments/{assignment_id}",
        "/api/v1/authorization/audit",
        "/api/v1/directory/institution",
        "/api/v1/directory/people",
        "/api/v1/directory/people/{person_id}",
        "/api/v1/directory/people/{person_id}/support",
        "/api/v1/directory/rosters",
        "/api/v1/directory/rosters/{roster_id}",
        "/api/v1/directory/rosters/{roster_id}/members",
        "/api/v1/directory/rosters/{roster_id}/members/{person_id}",
        "/api/v1/directory/imports",
        "/api/v1/exams",
        "/api/v1/exams/{exam_id}",
        "/api/v1/exams/{exam_id}/policies",
        "/api/v1/exams/{exam_id}/policy",
        "/api/v1/exams/{exam_id}/enrollments",
        "/api/v1/exams/{exam_id}/enrollments/{principal_id}",
        "/api/v1/exams/{exam_id}/invigilators",
        "/api/v1/exams/{exam_id}/invigilators/{principal_id}",
        "/api/v1/exams/{exam_id}/roster-enrollment",
        "/api/v1/exams/{exam_id}/publish",
        "/api/v1/exams/{exam_id}/close",
        "/api/v1/attempts",
        "/api/v1/attempts/eligible-exams",
        "/api/v1/attempts/exams/{exam_id}/join",
        "/api/v1/attempts/{attempt_id}",
        "/api/v1/attempts/{attempt_id}/history",
        "/api/v1/attempts/{attempt_id}/live-requests",
        "/api/v1/attempts/{attempt_id}/live-requests/{notice_id}/acknowledge",
        "/api/v1/attempts/{attempt_id}/student-actions/{action}",
        "/api/v1/attempts/{attempt_id}/staff-actions/{action}",
        "/api/v1/media/attempts/{attempt_id}/grants",
        "/api/v1/media/grants/{grant_id}",
        "/api/v1/media/grants/{grant_id}/rtc/validate",
        "/api/v1/evidence/attempts/{attempt_id}/recording-status",
        "/api/v1/evidence/attempts/{attempt_id}/recordings",
        "/api/v1/evidence/recordings/{recording_id}",
        "/api/v1/evidence/recordings/{recording_id}/delete",
        "/api/v1/evidence/recordings/{recording_id}/hold",
        "/api/v1/evidence/recordings/{recording_id}/segments",
        "/api/v1/evidence/recordings/{recording_id}/segments/{segment_id}/replay",
        "/api/v1/evidence/recordings/{recording_id}/stop",
        "/api/v1/models",
        "/api/v1/models/evaluation-policies",
        "/api/v1/models/reports",
        "/api/v1/models/tasks/{task}/active",
        "/api/v1/models/tasks/{task}/promote",
        "/api/v1/models/tasks/{task}/rollback",
        "/api/v1/models/{model_id}",
        "/api/v1/models/{model_id}/approve",
        "/api/v1/models/{model_id}/revoke",
        "/api/v1/enrollment/assistance",
        "/api/v1/enrollment/choices",
        "/api/v1/enrollment/me",
        "/api/v1/enrollment/policies",
        "/api/v1/enrollment/policy",
        "/api/v1/enrollment/references/{reference_id}/delete",
        "/api/v1/enrollment/students/{student_id}/assistance",
        "/api/v1/enrollment/withdraw",
        "/api/v1/verification/attempts/{attempt_id}",
        "/api/v1/verification/attempts/{attempt_id}/commands",
        "/api/v1/presentation-attack/attempts/{attempt_id}",
        "/api/v1/presentation-attack/attempts/{attempt_id}/commands",
        "/api/v1/observations/attempts/{attempt_id}",
        "/api/v1/observations/attempts/{attempt_id}/sessions",
        "/api/v1/observations/attempts/{attempt_id}/sessions/{stream_id}/frames",
        "/api/v1/observations/attempts/{attempt_id}/summary",
        "/api/v1/temporal/exams/{exam_id}/policy",
        "/api/v1/temporal/attempts/{attempt_id}/evaluate",
        "/api/v1/temporal/attempts/{attempt_id}/signals",
        "/api/v1/temporal/attempts/{attempt_id}/summary",
        "/api/v1/incidents/attempts/{attempt_id}",
        "/api/v1/incidents/{incident_id}",
        "/api/v1/incidents/{incident_id}/actions",
        "/api/v1/incidents/{incident_id}/chain",
        "/api/v1/alerts",
        "/api/v1/alerts/stats",
        "/api/v1/alerts/manual",
        "/api/v1/alerts/ingest",
        "/api/v1/alerts/stream",
        "/api/v1/alerts/{alert_id}",
        "/api/v1/alerts/{alert_id}/acknowledge",
        "/api/v1/alerts/{alert_id}/review",
        "/api/v1/alerts/{alert_id}/resolve",
        "/api/v1/alerts/{alert_id}/dismiss",
        "/api/v1/alerts/{alert_id}/notes",
        "/api/v1/alerts/{alert_id}/escalate",
        "/api/v1/alerts/{alert_id}/history",
        "/api/v1/alerts/{alert_id}/evidence",
        "/api/v1/alerts/{alert_id}/evidence/{evidence_id}",
        "/api/v1/alerts/{alert_id}/evidence/{evidence_id}/frame",
        "/api/v1/alerts/exams/{exam_id}",
        "/api/v1/alerts/exams/{exam_id}/stream",
        "/api/v1/appeals/incidents/{incident_id}/claim",
        "/api/v1/appeals/incidents/{incident_id}/decisions",
        "/api/v1/appeals/incidents/{incident_id}/counterevidence",
        "/api/v1/appeals/incidents/{incident_id}/appeals",
        "/api/v1/appeals/{appeal_id}/adjudicate",
        "/api/v1/reports/exams/{exam_id}",
        "/api/v1/reports/attempts/{attempt_id}",
        "/api/v1/reports/analytics",
        "/api/v1/reports/exports",
        "/api/v1/reports/exports/{export_id}",
        "/api/v1/reports/exports/{export_id}/download",
        "/api/v1/intelligence/attempts/{attempt_id}/summary",
        "/api/v1/intelligence/attempts/{attempt_id}/qa",
        "/api/v1/integrations/configs",
        "/api/v1/integrations/configs/{config_id}",
        "/api/v1/integrations/configs/{config_id}/sync",
        "/api/v1/integrations/syncs",
        "/api/v1/integrations/syncs/{sync_id}",
        "/api/v1/integrations/grade-passback/preview",
        "/api/v1/privacy/inventory",
        "/api/v1/privacy/policy",
        "/api/v1/privacy/holds",
        "/api/v1/privacy/holds/{hold_id}/release",
        "/api/v1/privacy/dsr",
        "/api/v1/privacy/dsr/{dsr_id}",
        "/api/v1/privacy/dsr/{dsr_id}/process",
        "/api/v1/privacy/destruction-logs",
        "/api/v1/privacy/retention/evaluate",
        "/api/v1/telemetry/metrics",
        "/api/v1/telemetry/alarms",
        "/api/v1/telemetry/health/deep",
        "/api/v1/telemetry/capacity/estimate",
        "/api/v1/telemetry/events",
        "/api/v1/telemetry/snapshots",
        "/api/v1/ai/chat",
        "/api/v1/ai/chat/stream",
        "/api/v1/ai/diagnostics",
        "/api/v1/ai/lms/configs",
        "/api/v1/ai/lms/sync/{config_id}",
        "/api/v1/ai/rag/query",
        "/api/v1/ai/reports/compare",
        "/api/v1/ai/reports/generate",
        "/api/v1/ai/reports/alert-timeline",
        "/api/v1/ai/reports/institution-summary",
        "/api/v1/ai/reports/session-summary",
        "/api/v1/ai/reports/student-activity",
        "/api/v1/ai/reports/suspicious-incidents",
        "/api/v1/ai/tools/catalog",
        "/api/v1/ai/tools/execute",
        "/api/v1/ai/reports/{session_code}/csv",
        "/api/v1/ai/session-qa",
        "/api/v1/demo/reset",
        "/api/v1/demo/stats",
        "/api/v1/invigilators",
        "/api/v1/invigilators/{invigilator_id}",
        "/api/v1/invigilators/{invigilator_id}/reinvite",
        "/api/v1/invigilators/{invigilator_id}/reset-password",
        "/api/v1/invigilators/{invigilator_id}/status",
        "/api/v1/invigilators/{invigilator_id}/sessions",
        "/api/v1/invigilators/invitation/{token}",
        "/api/v1/invigilators/accept-invitation",
        "/api/v1/invigilators/change-password",
        "/api/v1/group-sessions",
        "/api/v1/group-sessions/courses",
        "/api/v1/group-sessions/exams",
        "/api/v1/group-sessions/students",
        "/api/v1/group-sessions/invigilators",
        "/api/v1/group-sessions/check-conflicts",
        "/api/v1/group-sessions/{session_id}",
        "/api/v1/group-sessions/{session_id}/respond",
        "/api/v1/group-sessions/{session_id}/reassign",
        "/api/v1/group-sessions/{session_id}/cancel",
        "/api/v1/group-sessions/{session_id}/start",
        "/api/v1/group-sessions/{session_id}/finish",
        "/api/v1/ai/inference/frame",
        "/api/v1/ai/sessions/{group_session_id}/inference-metrics",
        "/api/v1/ai/sessions/{group_session_id}/gemini-investigate",
        "/api/v1/media/group-sessions/{group_session_id}/mobile-pairing",
        "/api/v1/media/mobile-pairing/verify",
        "/api/v1/media/mobile-pairing/claim",
        "/api/v1/media/mobile-pairing/metrics",
    }


def test_missing_identity_configuration_fails_closed() -> None:
    app = create_app(Settings(_env_file=None, environment="test"))
    response = TestClient(app, raise_server_exceptions=False).get("/api/v1/auth/login")
    assert response.status_code == 503
    assert response.json()["code"] == "OIDC_NOT_CONFIGURED"


def test_request_logging_uses_templates_and_never_raw_secret_paths(
    caplog: pytest.LogCaptureFixture,
) -> None:
    identifier = str(uuid.uuid4())
    with caplog.at_level("INFO", logger="neuroproctor.request"):
        client().get(f"/api/v1/media/grants/{identifier}")
        client().get("/unmatched/synthetic-sensitive-path?token=synthetic-sensitive-query")
    records = [
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name == "neuroproctor.request"
    ]
    assert [record["path"] for record in records] == [
        "/api/v1/media/grants/{grant_id}",
        "/unmatched",
    ]
    serialized = json.dumps(records)
    assert identifier not in serialized and "synthetic-sensitive" not in serialized
