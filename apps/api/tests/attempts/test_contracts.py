from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from neuroproctor.common.config import Settings
from neuroproctor.common.errors import ApiError
from neuroproctor.main import create_app
from neuroproctor.modules.attempts.lifecycle import effective, transition, window
from neuroproctor.modules.attempts.models import JoinRequest, State, StudentCommand


def payload() -> dict[str, object]:
    return {
        "command_id": str(uuid4()),
        "expected_revision": 1,
        "device_id": str(uuid4()),
        "lease_generation": 1,
    }


@pytest.mark.parametrize(
    "field,value",
    [
        ("expected_revision", True),
        ("expected_revision", "1"),
        ("expected_revision", 0),
        ("lease_generation", 0),
        ("lease_generation", True),
        ("device_id", "bad"),
        ("command_id", "bad"),
        ("policy_version", True),
        ("policy_version", "1"),
        ("path", "identity_verified"),
        ("state", "ACTIVE"),
        ("student_id", str(uuid4())),
        ("institution_id", str(uuid4())),
        ("server_time", "2030-01-01T00:00:00Z"),
        ("alternative_approved", True),
        ("started_at", "2030-01-01T00:00:00Z"),
    ],
)
def test_strict_command_rejects_client_authority(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        StudentCommand.model_validate({**payload(), field: value})


def test_join_forbids_owner_and_state_and_command_validates() -> None:
    assert StudentCommand.model_validate(payload()).policy_version is None
    assert JoinRequest.model_validate({}).model_dump() == {}
    for extra in ("owner_id", "institution_id", "student_id", "state", "exam_id"):
        with pytest.raises(ValidationError):
            JoinRequest.model_validate({extra: str(uuid4())})


@pytest.mark.parametrize(
    "seconds,expected",
    [
        (0, State.ACTIVE),
        (59, State.ACTIVE),
        (60, State.DISCONNECTED),
        (299, State.DISCONNECTED),
        (300, State.INTERRUPTED),
    ],
)
def test_network_silence_not_misconduct(seconds: int, expected: State) -> None:
    at = datetime.now(UTC)
    assert (
        effective(State.ACTIVE, at - timedelta(seconds=seconds), at, at + timedelta(hours=1))
        == expected
    )


def test_deadline_and_final_are_server_controlled() -> None:
    at = datetime.now(UTC)
    assert effective(State.ACTIVE, at, at, at) == State.ENDED
    for final in (State.ENDED, State.SUBMITTED):
        assert effective(final, at, at, at) == final
        with pytest.raises(ApiError):
            transition(final, "start", State.ACTIVE)


def test_server_check_in_start_window() -> None:
    start = datetime(2030, 1, 1, tzinfo=UTC)
    end = start + timedelta(hours=1)
    window(start - timedelta(minutes=30), start, end)
    window(start, start, end, starting=True)
    for at, starting in (
        (start - timedelta(minutes=31), False),
        (start - timedelta(seconds=1), True),
        (end, False),
    ):
        with pytest.raises(ApiError) as exc:
            window(at, start, end, starting=starting)
        assert exc.value.code == "EXAM_WINDOW_CLOSED"


def test_full_workflow_duplicate_start_and_rejoin() -> None:
    state = State.CREATED
    for action, expected in (
        ("check_in", State.CHECK_IN),
        ("ready", State.READY),
        ("start", State.ACTIVE),
        ("start", State.ACTIVE),
        ("disconnect", State.DISCONNECTED),
        ("rejoin", State.ACTIVE),
        ("submit", State.SUBMITTED),
    ):
        state = transition(state, action, State.ACTIVE)
        assert state == expected
    with pytest.raises(ApiError):
        transition(State.INTERRUPTED, "rejoin", State.ACTIVE)
    with pytest.raises(ApiError):
        transition(State.CREATED, "start", State.ACTIVE)


def test_openapi_contract_attempt_actions_and_no_fabricated_analysis() -> None:
    schema = create_app(Settings(environment="test")).openapi()
    paths = {
        p: v
        for p, v in schema["paths"].items()
        if p.startswith("/api/v1/attempts") and "/live-requests" not in p
    }
    assert len(paths) == 7 and sum(len(v) for v in paths.values()) == 7
    for name in ("JoinRequest", "Command", "StudentCommand", "Attempt"):
        assert schema["components"]["schemas"][name]["additionalProperties"] is False
    props = schema["components"]["schemas"]["Attempt"]["properties"]
    assert props["coverage"]["const"] == "NOT_ANALYZED"
    assert props["identity_verification"]["const"] == "NOT_IMPLEMENTED"


def test_all_attempt_routes_require_session() -> None:
    app = create_app(Settings(environment="test", oidc_issuer="https://synthetic.invalid"))
    client = TestClient(app, raise_server_exceptions=False)
    for path, methods in app.openapi()["paths"].items():
        if not path.startswith("/api/v1/attempts"):
            continue
        for method in methods:
            target = path.replace("{exam_id}", str(uuid4())).replace("{attempt_id}", str(uuid4()))
            target = target.replace("{action}", "start" if "student-actions" in path else "end")
            response = client.request(method, target, json=payload())
            assert response.status_code == 401
            assert response.json()["code"] == "AUTHENTICATION_REQUIRED"
