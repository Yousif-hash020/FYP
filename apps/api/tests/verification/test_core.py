"""Synthetic private metadata checks; no inference, capture or biometric correctness claim."""

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from neuroproctor.modules.verification.contracts import (
    CurrentAuthority,
    MetadataProcessingReceipt,
    ReferenceDescriptor,
    RuntimeAvailability,
    ScopeBinding,
    TriggerKind,
    VerificationPolicy,
    VerificationRequest,
    VerificationResult,
    VerificationScope,
    VerificationTrigger,
)
from neuroproctor.modules.verification.scheduling import MAX_HISTORY, ScheduleState, complete, plan
from neuroproctor.modules.verification.service import VerificationService

AT = datetime(2026, 10, 21, 12, tzinfo=UTC)


def authority() -> CurrentAuthority:
    binding = ScopeBinding(
        institution_id=uuid4(),
        attempt_id=uuid4(),
        exam_id=uuid4(),
        student_id=uuid4(),
        exam_policy_version=1,
        policy_version=2,
        notice_version=3,
        notice_sha256="a" * 64,
        lease_generation=1,
        enrollment_revision=4,
        enrollment_policy_version=5,
        reference_id=uuid4(),
        reference_version=6,
        model_revision=uuid4(),
    )
    return CurrentAuthority(
        scope=VerificationScope(
            binding=binding,
            actor_id=binding.student_id,
            state="ACTIVE",
            acknowledgement_current=True,
            valid_until=AT + timedelta(hours=1),
            connection_generation=2,
        ),
        policy=VerificationPolicy(
            enabled=True,
            version=2,
            notice_version=3,
            notice_sha256="a" * 64,
            processing_basis_approval_sha256="b" * 64,
            approved_until=AT + timedelta(hours=1),
            cadence_seconds=60,
            cooldown_seconds=15,
            max_attempts=2,
        ),
    )


def trigger(at: datetime = AT, kind: TriggerKind = "CADENCE") -> VerificationTrigger:
    return VerificationTrigger(
        id=uuid4(),
        kind=kind,
        created_at=at,
        expires_at=at + timedelta(hours=1),
        staff_request_id=uuid4() if kind == "STAFF_REQUEST" else None,
        reconnect_generation=2 if kind == "RECONNECT" else None,
    )


def request(current: CurrentAuthority) -> VerificationRequest:
    decision = plan(current, ScheduleState(binding=current.scope.binding), trigger(), at=AT)
    assert decision.reason == "READY" and decision.request is not None
    return decision.request


def descriptor(current: CurrentAuthority) -> ReferenceDescriptor:
    bound = current.scope.binding
    assert bound.reference_id is not None and bound.reference_version is not None
    assert bound.model_revision is not None and bound.enrollment_policy_version is not None
    return ReferenceDescriptor(
        institution_id=bound.institution_id,
        student_id=bound.student_id,
        id=bound.reference_id,
        version=bound.reference_version,
        model_revision=bound.model_revision,
        enrollment_policy_version=bound.enrollment_policy_version,
        enrollment_revision=bound.enrollment_revision,
        expires_at=AT + timedelta(minutes=5),
    )


class SyntheticScope:
    def __init__(self, current: CurrentAuthority):
        self.value: CurrentAuthority | None = current
        self.calls = 0

    async def current(self, work: VerificationRequest) -> CurrentAuthority | None:
        del work
        self.calls += 1
        return self.value


class SyntheticReference:
    def __init__(self, value: ReferenceDescriptor):
        self.value = value
        self.calls = 0
        self.on_read: Callable[[], None] | None = None

    async def current(
        self, current: CurrentAuthority, work: VerificationRequest
    ) -> ReferenceDescriptor | None:
        del current, work
        self.calls += 1
        if self.on_read:
            self.on_read()
        return self.value


class SyntheticRuntime:
    """Explicit metadata stub, incapable of returning a real verification outcome."""

    def __init__(self, model: UUID | None, available: bool = False):
        self.value = RuntimeAvailability(model_revision=model, runtime_available=available)
        self.calls = 0
        self.processed = 0
        self.on_current: Callable[[], None] | None = None
        self.on_process: Callable[[], None] | None = None
        self.delay = 0.0

    async def current(self, current: CurrentAuthority) -> RuntimeAvailability:
        del current
        self.calls += 1
        if self.on_current:
            self.on_current()
        return self.value

    async def process(
        self, work: VerificationRequest, reference: ReferenceDescriptor
    ) -> MetadataProcessingReceipt:
        self.processed += 1
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.on_process:
            self.on_process()
        return MetadataProcessingReceipt(
            request_id=work.request_id,
            binding=work.binding,
            reference_id=reference.id,
            reference_version=reference.version,
            model_revision=reference.model_revision,
        )


def test_strict_immutable_metadata_bounds_utc_and_no_success_contract() -> None:
    current = authority()
    raw = current.policy.model_dump()
    for change in (
        {"enabled": "true"},
        {"max_attempts": 4},
        {"cadence_seconds": 29},
        {"approved_until": AT.replace(tzinfo=None)},
        {"approved_until": 123},
        {"embedding": [0.25] * 16},
    ):
        with pytest.raises(ValidationError):
            VerificationPolicy.model_validate({**raw, **change})
    with pytest.raises(ValidationError):
        current.policy.__setattr__("enabled", False)
    with pytest.raises(ValidationError):
        ScopeBinding.model_validate(
            {**current.scope.binding.model_dump(), "reference_version": None}
        )
    local = AT.astimezone(timezone(timedelta(hours=5)))
    utc_trigger = VerificationTrigger.model_validate(
        {**trigger().model_dump(), "created_at": local}
    )
    assert utc_trigger.created_at.tzinfo is UTC
    disabled = VerificationPolicy(version=1, notice_version=1, notice_sha256="a" * 64)
    assert disabled.enabled is False and disabled.processing_basis_approval_sha256 is None
    work = request(current)
    receipt = MetadataProcessingReceipt(
        request_id=work.request_id,
        binding=work.binding,
        reference_id=uuid4(),
        reference_version=1,
        model_revision=uuid4(),
    )
    with pytest.raises(ValidationError):
        MetadataProcessingReceipt.model_validate({**receipt.model_dump(), "status": "MATCH"})
    with pytest.raises(ValidationError):
        VerificationResult.model_validate(
            {"request_id": uuid4(), "reason": "MODEL_NOT_CONFIGURED", "score": 0.99}
        )


def test_scheduler_basis_notice_phase_cadence_and_server_clock() -> None:
    current = authority()
    state = ScheduleState(binding=current.scope.binding)
    due = trigger()
    disabled = current.model_copy(
        update={"policy": current.policy.model_copy(update={"enabled": False})}
    )
    assert plan(disabled, state, due, at=AT).reason == "POLICY_DISABLED"
    no_basis = current.model_copy(
        update={
            "policy": current.policy.model_copy(update={"processing_basis_approval_sha256": None})
        }
    )
    assert plan(no_basis, state, due, at=AT).reason == "PROCESSING_NOT_AUTHORIZED"
    changed_notice = current.model_copy(
        update={"policy": current.policy.model_copy(update={"notice_version": 4})}
    )
    assert plan(changed_notice, state, due, at=AT).reason == "SCOPE_DENIED"
    with pytest.raises(ValueError):
        plan(current, state, due, at=AT.replace(tzinfo=None))
    assert (
        plan(current, state, trigger(AT + timedelta(seconds=1)), at=AT).reason == "TRIGGER_INVALID"
    )
    first = plan(current, state, due, at=AT)
    assert first.request is not None and first.reason == "READY"
    assert plan(current, first.state, due, at=AT).reason == "DUPLICATE"
    state = complete(
        first.state, first.request.request_id, at=AT + timedelta(seconds=10), retryable=False
    )
    assert plan(current, state, trigger(), at=AT + timedelta(seconds=5)).reason == "CLOCK_INVALID"
    assert plan(current, state, trigger(), at=AT + timedelta(seconds=16)).reason == "NOT_DUE"
    assert plan(current, state, trigger(), at=AT + timedelta(seconds=60)).reason == "READY"
    observed = plan(current, state, trigger(), at=AT + timedelta(seconds=20)).state
    with pytest.raises(ValueError):
        complete(observed, first.request.request_id, at=AT + timedelta(seconds=19), retryable=False)
    pre_exam = current.model_copy(
        update={"scope": current.scope.model_copy(update={"state": "READY"})}
    )
    assert (
        plan(pre_exam, ScheduleState(binding=state.binding), trigger(kind="PRE_EXAM"), at=AT).reason
        == "READY"
    )
    assert (
        plan(pre_exam, ScheduleState(binding=state.binding), due, at=AT).reason == "TRIGGER_INVALID"
    )
    ended = current.model_copy(
        update={"scope": current.scope.model_copy(update={"state": "ENDED"})}
    )
    stopped = plan(ended, state, due, at=AT + timedelta(seconds=60))
    assert stopped.reason == "TERMINAL" and stopped.assisted_alternative_available is True
    assert current.scope.state == "ACTIVE"


def test_scheduler_retry_staff_reconnect_dedup_and_capacity_fail_closed() -> None:
    current = authority()
    staff = trigger(kind="STAFF_REQUEST")
    first = plan(current, ScheduleState(binding=current.scope.binding), staff, at=AT)
    assert first.request is not None
    state = complete(first.state, first.request.request_id, at=AT, retryable=True)
    assert plan(current, state, staff, at=AT + timedelta(seconds=1)).reason == "COOLDOWN"
    retry = plan(current, state, staff, at=AT + timedelta(seconds=15))
    assert retry.request is not None and retry.request.attempt_index == 2
    state = complete(
        retry.state, retry.request.request_id, at=AT + timedelta(seconds=15), retryable=True
    )
    assert plan(current, state, staff, at=AT + timedelta(seconds=30)).reason == "RETRY_LIMIT"
    alias = staff.model_copy(update={"id": uuid4()})
    assert plan(current, state, alias, at=AT + timedelta(seconds=30)).reason == "DUPLICATE"
    reconnect = trigger(kind="RECONNECT")
    resumed = plan(current, state, reconnect, at=AT + timedelta(seconds=30))
    assert resumed.request is not None
    state = complete(
        resumed.state, resumed.request.request_id, at=AT + timedelta(seconds=30), retryable=False
    )
    assert (
        plan(
            current,
            state,
            reconnect.model_copy(update={"id": uuid4()}),
            at=AT + timedelta(seconds=45),
        ).reason
        == "DUPLICATE"
    )
    assert (
        plan(
            current,
            state,
            reconnect.model_copy(update={"id": uuid4(), "reconnect_generation": 3}),
            at=AT + timedelta(seconds=45),
        ).reason
        == "TRIGGER_INVALID"
    )

    # No eviction: capacity requires an owning reset, so retained old IDs cannot replay.
    full = ScheduleState(binding=current.scope.binding)
    oldest = trigger(kind="STAFF_REQUEST")
    for index in range(MAX_HISTORY):
        at = AT + timedelta(seconds=index * 20)
        pending = plan(current, full, oldest if index == 0 else trigger(at, "STAFF_REQUEST"), at=at)
        assert pending.request is not None
        full = complete(pending.state, pending.request.request_id, at=at, retryable=False)
    at = AT + timedelta(seconds=MAX_HISTORY * 20)
    bounded = plan(current, full, trigger(at, "STAFF_REQUEST"), at=at)
    assert bounded.reason == "HISTORY_LIMIT" and bounded.request is None
    assert len(bounded.state.history) == MAX_HISTORY
    assert plan(current, bounded.state, oldest, at=at).reason == "DUPLICATE"
    with pytest.raises(ValueError):
        complete(
            full, full.history[-1].request.request_id, at=at - timedelta(hours=1), retryable=False
        )


def test_service_denies_before_reference_work_and_missing_models_are_honest() -> None:
    async def scenario() -> None:
        current = authority()
        work = request(current)
        assert (await VerificationService(clock=lambda: AT).execute(work)).reason == "SCOPE_DENIED"
        scope = SyntheticScope(current)
        references = SyntheticReference(descriptor(current))
        runtime = SyntheticRuntime(None)
        service = VerificationService(scope, references, runtime, clock=lambda: AT)
        missing = await service.execute(work)
        assert missing.reason == "MODEL_NOT_CONFIGURED" and references.calls == 0
        assert missing.status == "NOT_ANALYZED" and missing.capture_available is False
        assert missing.assisted_alternative_available is True and missing.automatic_action == "NONE"
        runtime.value = RuntimeAvailability(model_revision=work.binding.model_revision)
        assert (await service.execute(work)).reason == "MODEL_RUNTIME_UNAVAILABLE"
        assert references.calls == 0 and runtime.processed == 0
        runtime.value = RuntimeAvailability(model_revision=uuid4(), runtime_available=True)
        assert (await service.execute(work)).reason == "REFERENCE_UNAVAILABLE"
        assert references.calls == 0
        calls = runtime.calls
        foreign = current.scope.binding.model_copy(
            update={"institution_id": uuid4(), "student_id": uuid4()}
        )
        scope.value = current.model_copy(
            update={"scope": current.scope.model_copy(update={"binding": foreign})}
        )
        assert (await service.execute(work)).reason == "SCOPE_DENIED"
        assert runtime.calls == calls and references.calls == 0
        assert runtime.processed == 0

    asyncio.run(scenario())


def test_private_metadata_processing_binding_revalidation_expiry_and_timeout() -> None:
    async def scenario() -> None:
        current = authority()
        work = request(current)
        # Runtime admission can outlive current scope/basis even inside the request deadline.
        expires_at = AT + timedelta(seconds=5)
        admission_clock = [AT]
        for expiring_authority in (
            current.model_copy(
                update={"scope": current.scope.model_copy(update={"valid_until": expires_at})}
            ),
            current.model_copy(
                update={"policy": current.policy.model_copy(update={"approved_until": expires_at})}
            ),
        ):
            admission_clock[0] = AT
            unused_references = SyntheticReference(descriptor(current))
            slow_runtime = SyntheticRuntime(work.binding.model_revision, True)
            slow_runtime.on_current = lambda: admission_clock.__setitem__(
                0, AT + timedelta(seconds=6)
            )
            expiring_service = VerificationService(
                SyntheticScope(expiring_authority),
                unused_references,
                slow_runtime,
                clock=lambda: admission_clock[0],
            )
            assert (await expiring_service.execute(work)).reason == "AUTHORIZATION_CHANGED"
            assert unused_references.calls == 0 and slow_runtime.processed == 0
        scope = SyntheticScope(current)
        references = SyntheticReference(descriptor(current))
        runtime = SyntheticRuntime(work.binding.model_revision, True)
        clock = [AT]
        service = VerificationService(scope, references, runtime, clock=lambda: clock[0])
        result = await service.execute(work)
        assert result.reason == "VERIFICATION_NOT_IMPLEMENTED" and result.status == "NOT_ANALYZED"
        assert runtime.processed == 1 and references.calls == 2
        assert result.capture_available is False and result.automatic_action == "NONE"

        references.value = references.value.model_copy(
            update={"version": references.value.version + 1}
        )
        assert (await service.execute(work)).reason == "REFERENCE_UNAVAILABLE"
        assert runtime.processed == 1
        references.value = descriptor(current)

        def withdraw_during_processing() -> None:
            changed = current.scope.binding.model_copy(update={"enrollment_revision": 5})
            scope.value = current.model_copy(
                update={"scope": current.scope.model_copy(update={"binding": changed})}
            )

        runtime.on_process = withdraw_during_processing
        reads = references.calls
        assert (await service.execute(work)).reason == "AUTHORIZATION_CHANGED"
        assert references.calls == reads + 1
        scope.value = current
        runtime.on_process = lambda: setattr(
            references, "value", references.value.model_copy(update={"model_revision": uuid4()})
        )
        assert (await service.execute(work)).reason == "AUTHORIZATION_CHANGED"
        runtime.on_process = None
        references.value = descriptor(current)

        # A slow metadata port may consume the deadline or outlive reference validity.
        references.on_read = lambda: clock.__setitem__(0, AT + timedelta(seconds=31))
        processed = runtime.processed
        assert (await service.execute(work)).reason == "REQUEST_EXPIRED"
        assert runtime.processed == processed
        clock[0] = AT
        references.value = descriptor(current).model_copy(
            update={"expires_at": AT + timedelta(seconds=5)}
        )
        references.on_read = lambda: clock.__setitem__(0, AT + timedelta(seconds=6))
        assert (await service.execute(work)).reason == "REFERENCE_UNAVAILABLE"
        assert runtime.processed == processed

        clock[0] = AT
        references.value = descriptor(current)
        references.on_read = lambda: clock.__setitem__(0, AT - timedelta(seconds=1))
        assert (await service.execute(work)).reason == "CLOCK_INVALID"
        references.on_read = None
        clock[0] = AT
        runtime.delay = 1
        short = work.model_copy(update={"deadline": AT + timedelta(milliseconds=10)})
        assert (await service.execute(short)).reason == "REQUEST_EXPIRED"
        assert current.scope.state == "ACTIVE"

    asyncio.run(scenario())
