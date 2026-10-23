from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from neuroproctor.common.config import Settings
from neuroproctor.main import create_app
from neuroproctor.modules.exams.models import (
    ExamCreate,
    MonitoringPolicy,
    RevisionRequest,
    stored_monitoring_policy,
)


def payload() -> dict[str, object]:
    start = datetime.now(UTC) + timedelta(days=1)
    return {
        "title": "Synthetic Exam",
        "course": "SYN101",
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=1)).isoformat(),
        "policy": {"coverage_notice": "No models configured; supervised alternative available."},
    }


def test_schedule_utc_normalization_and_policy_safe_defaults() -> None:
    result = ExamCreate.model_validate(
        {
            **payload(),
            "start_at": "2030-01-01T15:00:00+05:00",
            "end_at": "2030-01-01T16:00:00+05:00",
        }
    )
    assert result.start_at.hour == 10 and result.start_at.tzinfo == UTC
    assert "microphone_required" not in result.policy.model_dump()
    assert result.policy.supervised_alternative
    assert result.policy.allowed_tools == []


@pytest.mark.parametrize(
    "field,value",
    [
        ("start_at", "2030-01-01T12:00:00"),
        ("end_at", 123),
        ("start_at", True),
        ("end_at", "1999-01-01T12:00:00Z"),
        ("title", "x" * 121),
        ("course", "hidden\u202ename"),
        ("title", "\x00value"),
        ("status", "published"),
        ("institution_id", str(uuid4())),
        ("revision", 999),
        ("policy_version", 9),
        ("actor_id", str(uuid4())),
    ],
)
def test_exam_strict_input_rejection(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        ExamCreate.model_validate({**payload(), field: value})


@pytest.mark.parametrize("seconds", [0, -60, 59, 28801])
def test_duration_bounds(seconds: int) -> None:
    body = payload()
    start = datetime.now(UTC)
    body.update(start_at=start, end_at=start + timedelta(seconds=seconds))
    with pytest.raises(ValidationError):
        ExamCreate.model_validate(body)


@pytest.mark.parametrize(
    "bad",
    [
        {"camera_required": "true"},
        {"supervised_alternative": False},
        {"screen_required": 1},
        {"microphone_required": "false"},
        {"microphone_required": False},
        {"microphone_required": True},
        {"approved_by_university": True},
        {"allowed_tools": ["Calculator", "calculator"]},
        {"allowed_tools": ["tool"] * 21},
        {"allowed_tools": ["tool\ncommand"]},
        {"coverage_notice": "x" * 501},
        {"coverage_notice": ""},
    ],
)
def test_policy_validation(bad: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        MonitoringPolicy.model_validate({"coverage_notice": "Synthetic only", **bad})


def test_revision_not_coerced_and_state_not_client_authority() -> None:
    for body in (
        {"expected_revision": True},
        {"expected_revision": "1"},
        {"expected_revision": 1, "status": "published"},
    ):
        with pytest.raises(ValidationError):
            RevisionRequest.model_validate(body)


def test_retired_audio_field_is_normalized_only_at_legacy_policy_read_boundary() -> None:
    legacy = {"coverage_notice": "Synthetic legacy notice", "microphone_required": True}
    assert "microphone_required" not in stored_monitoring_policy(legacy).model_dump()
    assert legacy["microphone_required"] is True
    with pytest.raises(ValidationError):
        MonitoringPolicy.model_validate(legacy)
    with pytest.raises(ValidationError):
        stored_monitoring_policy({**legacy, "unreviewed_field": True})


def test_openapi_contract_has_all_strict_exam_actions() -> None:
    schema = create_app(Settings(environment="test")).openapi()
    paths = {
        path: value for path, value in schema["paths"].items() if path.startswith("/api/v1/exams")
    }
    assert len(paths) == 11
    assert sum(len(methods) for methods in paths.values()) == 15
    for name in (
        "ExamCreate",
        "ExamUpdate",
        "MonitoringPolicy",
        "RevisionRequest",
        "RosterEnrollment",
        "PolicyWrite",
    ):
        assert schema["components"]["schemas"][name]["additionalProperties"] is False
    assert "status" not in schema["components"]["schemas"]["ExamCreate"]["properties"]


def test_all_exam_actions_require_session_before_database() -> None:
    app = create_app(Settings(environment="test", oidc_issuer="https://synthetic.invalid"))
    client = TestClient(app, raise_server_exceptions=False)
    for path, methods in app.openapi()["paths"].items():
        if not path.startswith("/api/v1/exams"):
            continue
        for method in methods:
            target = path.replace("{exam_id}", str(uuid4())).replace("{principal_id}", str(uuid4()))
            response = client.request(method, target, json=payload())
            assert (
                response.status_code == 401 and response.json()["code"] == "AUTHENTICATION_REQUIRED"
            )
