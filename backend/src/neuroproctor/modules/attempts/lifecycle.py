"""Pure server-clock workflow, independent of biometrics and academic decisions."""

from datetime import datetime, timedelta

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.attempts.models import FINAL, State

DISCONNECT_SECONDS = 60
INTERRUPTION_SECONDS = 300
CHECK_IN_MINUTES = 30


def effective(state: State, last_seen: datetime | None, at: datetime, end: datetime) -> State:
    if state in FINAL:
        return state
    if at >= end:
        return State.ENDED
    if state in {State.CHECK_IN, State.READY, State.ACTIVE, State.DISCONNECTED} and last_seen:
        silence = (at - last_seen).total_seconds()
        if silence >= INTERRUPTION_SECONDS:
            return State.INTERRUPTED
        if silence >= DISCONNECT_SECONDS:
            return State.DISCONNECTED
    return state


def window(at: datetime, start: datetime, end: datetime, *, starting: bool = False) -> None:
    earliest = start if starting else start - timedelta(minutes=CHECK_IN_MINUTES)
    if not earliest <= at < end:
        raise ApiError("EXAM_WINDOW_CLOSED", "Action is outside the server exam window", 409)


def transition(state: State, action: str, resume: State) -> State:
    transitions = {
        (State.CREATED, "check_in"): State.CHECK_IN,
        (State.CHECK_IN, "ready"): State.READY,
        (State.READY, "start"): State.ACTIVE,
        (State.ACTIVE, "submit"): State.SUBMITTED,
        (State.DISCONNECTED, "rejoin"): resume,
    }
    if (
        action in {"check_in", "ready", "start", "submit"}
        and state
        == {
            "check_in": State.CHECK_IN,
            "ready": State.READY,
            "start": State.ACTIVE,
            "submit": State.SUBMITTED,
        }[action]
    ):
        return state
    if action == "disconnect" and state in {
        State.CHECK_IN,
        State.READY,
        State.ACTIVE,
        State.DISCONNECTED,
    }:
        return State.DISCONNECTED
    if action == "rejoin" and state in {State.CHECK_IN, State.READY, State.ACTIVE}:
        return state
    if action == "end" and state not in FINAL:
        return State.ENDED
    if (state, action) not in transitions:
        raise ApiError("ATTEMPT_STATE_CONFLICT", "Action is not valid in this attempt state", 409)
    return transitions[state, action]
