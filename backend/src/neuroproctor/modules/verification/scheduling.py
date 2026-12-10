"""Pure, bounded server-clock planning. History is NOT durable or a distributed quota.

No lifecycle mutation or background timer is installed. Future owning persistence must
atomically store dispatch/completion receipts before this can enforce live cadence.
"""

from datetime import UTC, datetime, timedelta
from typing import Literal, Self
from uuid import NAMESPACE_OID, UUID, uuid5

from pydantic import AwareDatetime, Field, model_validator

from neuroproctor.modules.verification.contracts import (
    Contract,
    CurrentAuthority,
    ScopeBinding,
    VerificationRequest,
    VerificationTrigger,
)

MAX_HISTORY = 64
PlanReason = Literal[
    "READY",
    "POLICY_DISABLED",
    "PROCESSING_NOT_AUTHORIZED",
    "SCOPE_DENIED",
    "SCOPE_CHANGED",
    "TERMINAL",
    "TRIGGER_INVALID",
    "DUPLICATE",
    "NOT_DUE",
    "COOLDOWN",
    "REQUEST_IN_FLIGHT",
    "RETRY_LIMIT",
    "HISTORY_LIMIT",
    "CLOCK_INVALID",
]


def server_time(at: datetime) -> datetime:
    if at.tzinfo is None or at.utcoffset() is None:
        raise ValueError("An aware server timestamp is required")
    return at.astimezone(UTC)


def authorized(authority: CurrentAuthority, at: datetime) -> bool:
    scope, policy = authority.scope, authority.policy
    return (
        scope.actor_id == scope.binding.student_id
        and scope.acknowledgement_current
        and scope.valid_until > at
        and scope.binding.policy_version == policy.version
        and scope.binding.notice_version == policy.notice_version
        and scope.binding.notice_sha256 == policy.notice_sha256
    )


def processing_allowed(authority: CurrentAuthority, at: datetime) -> bool:
    policy = authority.policy
    return (
        policy.enabled
        and policy.processing_basis_approval_sha256 is not None
        and policy.approved_until is not None
        and policy.approved_until > at
    )


def phase_allowed(authority: CurrentAuthority, trigger: VerificationTrigger) -> bool:
    state = authority.scope.state
    if trigger.kind == "PRE_EXAM":
        return state in {"CHECK_IN", "READY"}
    return state == "ACTIVE"


class Dispatch(Contract):
    request: VerificationRequest
    completed_at: AwareDatetime | None = None
    retryable: bool = Field(default=False, strict=True)

    @model_validator(mode="after")
    def completion_time(self) -> Self:
        if self.completed_at is not None and self.completed_at < self.request.scheduled_at:
            raise ValueError("Completion cannot precede dispatch")
        if self.completed_at is None and self.retryable:
            raise ValueError("Only completed work can be retried")
        return self


class ScheduleState(Contract):
    binding: ScopeBinding
    history: tuple[Dispatch, ...] = Field(default=(), max_length=MAX_HISTORY)
    observed_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def receipts(self) -> Self:
        seen: set[UUID] = set()
        previous_end: datetime | None = None
        triggers: dict[UUID, tuple[VerificationTrigger, int]] = {}
        for index, item in enumerate(self.history):
            request = item.request
            if request.binding != self.binding or request.request_id in seen:
                raise ValueError("Dispatch receipts must be unique and bound to the current scope")
            if previous_end is not None and request.scheduled_at < previous_end:
                raise ValueError("Dispatch history must follow server completion time")
            if item.completed_at is None and index != len(self.history) - 1:
                raise ValueError("Only the last receipt may be in flight")
            previous_end = item.completed_at or request.scheduled_at
            if self.observed_at is not None and previous_end > self.observed_at:
                raise ValueError("History cannot be newer than the observed server clock")
            prior = triggers.get(request.trigger.id)
            count = 1 if prior is None else prior[1] + 1
            if (
                prior is not None and prior[0] != request.trigger
            ) or request.attempt_index != count:
                raise ValueError("Retry receipts require the same trigger and sequential attempts")
            triggers[request.trigger.id] = request.trigger, count
            seen.add(request.request_id)
        return self


class ScheduleDecision(Contract):
    reason: PlanReason
    state: ScheduleState
    request: VerificationRequest | None = None
    assisted_alternative_available: Literal[True] = True


def plan(
    authority: CurrentAuthority,
    state: ScheduleState,
    trigger: VerificationTrigger,
    *,
    at: datetime,
) -> ScheduleDecision:
    at = server_time(at)
    policy, scope = authority.policy, authority.scope

    def blocked(reason: PlanReason) -> ScheduleDecision:
        return ScheduleDecision(reason=reason, state=state)

    latest = max(
        (item.completed_at or item.request.scheduled_at for item in state.history), default=None
    )
    if (state.observed_at is not None and at < state.observed_at) or (
        latest is not None and at < latest
    ):
        return blocked("CLOCK_INVALID")
    state = ScheduleState(binding=state.binding, history=state.history, observed_at=at)
    if scope.state in {"SUBMITTED", "ENDED", "INTERRUPTED"}:
        return blocked("TERMINAL")
    if not authorized(authority, at):
        return blocked("SCOPE_DENIED")
    if state.binding != scope.binding:
        return blocked("SCOPE_CHANGED")
    if not policy.enabled:
        return blocked("POLICY_DISABLED")
    if not processing_allowed(authority, at):
        return blocked("PROCESSING_NOT_AUTHORIZED")
    if not phase_allowed(authority, trigger) or not trigger.created_at <= at < trigger.expires_at:
        return blocked("TRIGGER_INVALID")
    if trigger.kind == "RECONNECT" and trigger.reconnect_generation != scope.connection_generation:
        return blocked("TRIGGER_INVALID")
    previous = [item for item in state.history if item.request.trigger.id == trigger.id]
    if previous:
        last = previous[-1]
        if last.request.trigger != trigger:
            return blocked("TRIGGER_INVALID")
        if last.completed_at is None or not last.retryable:
            return blocked("DUPLICATE")
        if len(previous) >= policy.max_attempts:
            return blocked("RETRY_LIMIT")
    else:
        for item in state.history:
            seen = item.request.trigger
            if trigger.kind == "PRE_EXAM" and seen.kind == "PRE_EXAM":
                return blocked("DUPLICATE")
            if (
                trigger.staff_request_id is not None
                and trigger.staff_request_id == seen.staff_request_id
            ):
                return blocked("DUPLICATE")
            if (
                trigger.reconnect_generation is not None
                and seen.reconnect_generation is not None
                and trigger.reconnect_generation <= seen.reconnect_generation
            ):
                return blocked("DUPLICATE")
    if len(state.history) >= MAX_HISTORY:
        return blocked("HISTORY_LIMIT")
    if any(item.completed_at is None for item in state.history):
        return blocked("REQUEST_IN_FLIGHT")
    if state.history:
        last_dispatch = state.history[-1].request.scheduled_at
        if at < last_dispatch + timedelta(seconds=policy.cooldown_seconds):
            return blocked("COOLDOWN")
        if (
            not previous
            and trigger.kind == "CADENCE"
            and at < last_dispatch + timedelta(seconds=policy.cadence_seconds)
        ):
            return blocked("NOT_DUE")
    deadline = min(
        scope.valid_until,
        trigger.expires_at,
        policy.approved_until or at,
        at + timedelta(seconds=policy.request_ttl_seconds),
    )
    request = VerificationRequest(
        request_id=uuid5(
            NAMESPACE_OID, scope.binding.model_dump_json() + str(trigger.id) + str(len(previous))
        ),
        binding=scope.binding,
        trigger=trigger,
        attempt_index=len(previous) + 1,
        scheduled_at=at,
        deadline=deadline,
    )
    updated = ScheduleState(
        binding=state.binding, history=(*state.history, Dispatch(request=request)), observed_at=at
    )
    return ScheduleDecision(reason="READY", state=updated, request=request)


def complete(
    state: ScheduleState, request_id: UUID, *, at: datetime, retryable: bool
) -> ScheduleState:
    at = server_time(at)
    if type(retryable) is not bool:
        raise ValueError("An explicit private retry decision is required")
    if state.observed_at is not None and at < state.observed_at:
        raise ValueError("Completion cannot precede an observed server clock")
    updated: list[Dispatch] = []
    found = False
    for item in state.history:
        if item.request.request_id != request_id:
            updated.append(item)
            continue
        if item.completed_at is not None or at < item.request.scheduled_at:
            raise ValueError("A dispatch can complete once, after it was scheduled")
        updated.append(Dispatch(request=item.request, completed_at=at, retryable=retryable))
        found = True
    if not found:
        raise ValueError("A current dispatch receipt is required")
    return ScheduleState(binding=state.binding, history=tuple(updated), observed_at=at)
