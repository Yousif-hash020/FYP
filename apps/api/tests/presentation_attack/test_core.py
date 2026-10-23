"""Synthetic private contract tests; no genuine/attack data or PAD effectiveness claims."""

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from neuroproctor.modules.presentation_attack.contracts import (
    CurrentAuthority,
    ModelAvailability,
    PadPolicy,
    PadRequest,
    PadResult,
    ScopeBinding,
    TrackObservation,
    TrustedProvenance,
)
from neuroproctor.modules.presentation_attack.service import PadMetadataService

AT = datetime(2026, 10, 22, 12, tzinfo=UTC)
READ_AT = AT + timedelta(seconds=4)


def authority() -> CurrentAuthority:
    bound = ScopeBinding(
        institution_id=uuid4(),
        student_id=uuid4(),
        attempt_id=uuid4(),
        exam_id=uuid4(),
        exam_policy_version=1,
        device_id=uuid4(),
        lease_generation=2,
        pad_policy_version=3,
        pad_notice_version=4,
        pad_notice_sha256="a" * 64,
        pad_choice_revision=5,
    )
    return CurrentAuthority(
        binding=bound,
        actor_id=bound.student_id,
        state="ACTIVE",
        session_current=True,
        membership_current=True,
        student_current=True,
        lease_current=True,
        acknowledgement_current=True,
        valid_until=AT + timedelta(minutes=5),
        policy=PadPolicy(
            enabled=True,
            version=3,
            notice_version=4,
            notice_sha256="a" * 64,
            processing_basis_approval_sha256="b" * 64,
            approved_until=AT + timedelta(minutes=5),
        ),
        choice_purpose="presentation_attack_metadata",
        choice="ALLOW_PAD",
        choice_revision=5,
        choice_recorded_at=AT - timedelta(minutes=1),
        choice_valid_until=AT + timedelta(minutes=5),
    )


def request(current: CurrentAuthority) -> PadRequest:
    return PadRequest(
        request_id=uuid4(),
        binding=current.binding,
        scheduled_at=AT,
        deadline=AT + timedelta(seconds=9),
    )


def accepted() -> ModelAvailability:
    return ModelAvailability(
        model_revision=uuid4(),
        accepted=True,
        runtime_available=True,
        approval_sha256="c" * 64,
        approved_until=None,
        valid_until=AT + timedelta(minutes=5),
    )


def provenance(current: CurrentAuthority, *, uncertain: bool = False) -> TrustedProvenance:
    times = (0, 3, 2) if uncertain else (0, 0.25, 0.5)
    return TrustedProvenance(
        binding=current.binding,
        revision=1,
        window_start=AT,
        window_end=AT + timedelta(seconds=3),
        valid_until=AT + timedelta(seconds=9),
        observations=tuple(
            TrackObservation(
                sequence=index,
                observed_at=AT + timedelta(seconds=offset),
                kind="SOURCE_CHANGED" if uncertain and index == 1 else "TIMESTAMP_SAMPLE",
                track_generation=2 if uncertain and index else 1,
                source_generation=2 if uncertain and index else 1,
            )
            for index, offset in enumerate(times)
        ),
    )


class SyntheticScope:
    def __init__(self, value: CurrentAuthority):
        self.value: CurrentAuthority | None = value
        self.calls = 0

    async def current(self, work: PadRequest) -> CurrentAuthority | None:
        del work
        self.calls += 1
        return self.value


class SyntheticModel:
    """Metadata admission stub only: intentionally has no model processing method."""

    def __init__(self, value: ModelAvailability):
        self.value = value
        self.calls = 0
        self.on_read: Callable[[], None] | None = None

    async def current(self, current: CurrentAuthority) -> ModelAvailability:
        del current
        self.calls += 1
        if self.on_read:
            self.on_read()
        return self.value


class SyntheticProvenance:
    def __init__(self, value: TrustedProvenance):
        self.value: TrustedProvenance | None = value
        self.calls = 0
        self.delay = 0.0
        self.on_read: Callable[[], None] | None = None

    async def current(
        self, current: CurrentAuthority, work: PadRequest, model: ModelAvailability
    ) -> TrustedProvenance | None:
        del current, work, model
        self.calls += 1
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.on_read:
            self.on_read()
        return self.value


def test_strict_frozen_utc_bounded_metadata_rejects_outcome_and_payload_injection() -> None:
    current = authority()
    work = request(current)
    for policy_change in (
        {"enabled": "true"},
        {"max_observations": 33},
        {"timestamp_gap_ms": 99},
        {"approved_until": AT.replace(tzinfo=None)},
        {"approved_until": 123},
        {"purpose": "continuous_face_verification"},
        {"frame_bytes": b"private"},
    ):
        with pytest.raises(ValidationError):
            PadPolicy.model_validate({**current.policy.model_dump(), **policy_change})
    with pytest.raises(ValidationError):
        current.policy.__setattr__("enabled", False)
    local = AT.astimezone(timezone(timedelta(hours=5)))
    assert (
        PadRequest.model_validate({**work.model_dump(), "scheduled_at": local}).scheduled_at.tzinfo
        is UTC
    )
    for request_change in (
        {"deadline": AT},
        {"deadline": AT + timedelta(seconds=10, milliseconds=1)},
        {"scheduled_at": AT.replace(tzinfo=None)},
        {"binding": {**work.binding.model_dump(), "pad_choice_revision": True}},
        {"binding": {**work.binding.model_dump(), "source": "screen_share"}},
        {"binding": {**work.binding.model_dump(), "source": "microphone"}},
    ):
        with pytest.raises(ValidationError):
            PadRequest.model_validate({**work.model_dump(), **request_change})
    values = provenance(current)
    for provenance_change in (
        {"observations": values.observations * 11},
        {"observations": (values.observations[0], values.observations[0])},
        {"window_end": AT + timedelta(seconds=11)},
        {"valid_until": AT + timedelta(seconds=11)},
        {"source_authenticity": "GENUINE"},
    ):
        with pytest.raises(ValidationError):
            TrustedProvenance.model_validate({**values.model_dump(), **provenance_change})
    result = PadResult(request_id=work.request_id, reason="METADATA_ONLY")
    for result_change in (
        {"status": "ATTACK"},
        {"liveness": "LIVE"},
        {"source_authenticity": "GENUINE"},
        {"automatic_action": "FAIL_EXAM"},
        {"score": 0.99},
        {"face_embedding": [0.25] * 16},
        {"capture_available": 0},
        {"assisted_alternative_available": 1},
    ):
        with pytest.raises(ValidationError):
            PadResult.model_validate({**result.model_dump(), **result_change})
    assert PadPolicy(version=1, notice_version=1, notice_sha256="a" * 64).enabled is False
    with pytest.raises(ValidationError):
        ModelAvailability(runtime_available=True)


def test_unavailable_and_missing_accepted_model_or_runtime_never_read_provenance() -> None:
    async def scenario() -> None:
        current = authority()
        work = request(current)
        assert (
            await PadMetadataService(clock=lambda: READ_AT).execute(work)
        ).reason == "SCOPE_DENIED"
        scope = SyntheticScope(current)
        values = SyntheticProvenance(provenance(current))
        model = SyntheticModel(ModelAvailability())
        service = PadMetadataService(scope, model, values, clock=lambda: READ_AT)
        absent = await service.execute(work)
        assert absent.reason == "MODEL_NOT_CONFIGURED" and values.calls == 0
        model.value = accepted().model_copy(update={"runtime_available": False})
        assert (await service.execute(work)).reason == "MODEL_RUNTIME_UNAVAILABLE"
        model.value = accepted().model_copy(update={"approved_until": READ_AT})
        assert (await service.execute(work)).reason == "MODEL_NOT_CONFIGURED"
        model.value = accepted().model_copy(update={"valid_until": READ_AT})
        assert (await service.execute(work)).reason == "MODEL_NOT_CONFIGURED"
        assert values.calls == 0
        assert absent.status == "NOT_ANALYZED" and absent.source_authenticity == "NOT_ATTESTED"
        assert absent.liveness == "NOT_ASSESSED" and absent.automatic_action == "NONE"
        assert absent.assisted_alternative_available and not absent.capture_available
        model.value = accepted()
        no_source = PadMetadataService(scope, model, clock=lambda: READ_AT)
        assert (await no_source.execute(work)).reason == "PROVENANCE_UNAVAILABLE"

    asyncio.run(scenario())


def test_exact_scope_distinct_pad_purpose_choice_basis_and_pre_access_revocation() -> None:
    async def scenario() -> None:
        current = authority()
        work = request(current)
        scope = SyntheticScope(current)
        values = SyntheticProvenance(provenance(current))
        model = SyntheticModel(accepted())
        service = PadMetadataService(scope, model, values, clock=lambda: READ_AT)
        for field, value in current.binding.model_dump().items():
            if isinstance(value, int):
                changed: object = value + 1
            elif isinstance(value, str):
                changed = "d" * 64
            else:
                changed = uuid4()
            foreign = current.binding.model_copy(update={field: changed})
            scope.value = current.model_copy(update={"binding": foreign})
            assert (await service.execute(work)).reason == "SCOPE_DENIED"
        for scope_change in (
            {"actor_id": uuid4()},
            {"session_current": False},
            {"membership_current": False},
            {"student_current": False},
            {"lease_current": False},
            {"acknowledgement_current": False},
            {"state": "ENDED"},
            {"valid_until": READ_AT},
        ):
            scope.value = current.model_copy(update=scope_change)
            assert (await service.execute(work)).reason == "SCOPE_DENIED"
        for change in (
            {"choice": "ASSISTED"},
            {"choice": "DECLINED"},
            {"choice": "WITHDRAWN"},
            {"choice_revision": 6},
            {"choice_valid_until": READ_AT},
            {"choice_recorded_at": READ_AT},
            {"policy": current.policy.model_copy(update={"enabled": False})},
            {
                "policy": current.policy.model_copy(
                    update={"processing_basis_approval_sha256": None}
                )
            },
            {"policy": current.policy.model_copy(update={"approved_until": READ_AT})},
        ):
            scope.value = current.model_copy(update=change)
            assert (await service.execute(work)).reason == "PROCESSING_NOT_AUTHORIZED"
        assert model.calls == 0 and values.calls == 0
        scope.value = current
        model.on_read = lambda: setattr(scope, "value", None)
        assert (await service.execute(work)).reason == "AUTHORIZATION_CHANGED"
        assert values.calls == 0

    asyncio.run(scenario())


def test_bounded_trusted_synthetic_observations_produce_only_technical_uncertainty() -> None:
    async def scenario() -> None:
        current = authority()
        work = request(current)
        values = SyntheticProvenance(provenance(current, uncertain=True))
        service = PadMetadataService(
            SyntheticScope(current), SyntheticModel(accepted()), values, clock=lambda: READ_AT
        )
        result = await service.execute(work)
        assert result.reason == "METADATA_ONLY"
        assert {item.code for item in result.observations} == {
            "TRACK_CONTINUITY_UNCERTAIN",
            "SOURCE_CONTINUITY_UNCERTAIN",
            "TIMESTAMP_GAP",
            "TIMESTAMP_ORDER_UNCERTAIN",
        }
        assert all(item.uncertainty == "TECHNICAL_CONTEXT_ONLY" for item in result.observations)
        assert values.calls == 2
        assert result.status == "NOT_ANALYZED" and result.liveness == "NOT_ASSESSED"
        assert result.source_authenticity == "NOT_ATTESTED" and result.automatic_action == "NONE"
        values.value = provenance(current)
        continuous = await service.execute(work)
        assert continuous.reason == "METADATA_ONLY" and not continuous.observations
        assert continuous.source_authenticity == "NOT_ATTESTED"
        assert continuous.assisted_alternative_available
        with pytest.raises(ValidationError):
            PadResult.model_validate({**result.model_dump(), "reason": "SCOPE_DENIED"})

    asyncio.run(scenario())


def test_deadline_clocks_timeouts_and_changes_during_private_metadata_work() -> None:
    async def scenario() -> None:
        current = authority()
        work = request(current)
        scope = SyntheticScope(current)
        values = SyntheticProvenance(provenance(current))
        model = SyntheticModel(accepted())
        wall = [READ_AT]
        ticks = [100.0]
        service = PadMetadataService(
            scope, model, values, clock=lambda: wall[0], monotonic=lambda: ticks[0]
        )
        for at in (AT - timedelta(seconds=1), work.deadline):
            wall[0] = at
            assert (await service.execute(work)).reason == "REQUEST_EXPIRED"
        wall[0] = READ_AT.replace(tzinfo=None)
        assert (await service.execute(work)).reason == "CLOCK_INVALID"
        wall[0] = READ_AT
        model.on_read = lambda: wall.__setitem__(0, AT)
        assert (await service.execute(work)).reason == "CLOCK_INVALID"
        wall[0] = READ_AT
        model.on_read = lambda: ticks.__setitem__(0, 99.0)
        assert (await service.execute(work)).reason == "CLOCK_INVALID"
        ticks[0] = 100.0
        model.on_read = lambda: ticks.__setitem__(0, 106.0)
        assert (await service.execute(work)).reason == "REQUEST_EXPIRED"
        assert values.calls == 0
        model.on_read = None
        ticks[0] = 100.0
        values.on_read = lambda: setattr(scope, "value", None)
        assert (await service.execute(work)).reason == "AUTHORIZATION_CHANGED"
        scope.value = current
        values.on_read = None
        values.value = provenance(current).model_copy(
            update={"binding": current.binding.model_copy(update={"device_id": uuid4()})}
        )
        assert (await service.execute(work)).reason == "PROVENANCE_UNAVAILABLE"
        scope.value = current.model_copy(
            update={"policy": current.policy.model_copy(update={"max_observations": 2})}
        )
        values.value = provenance(current)
        assert (await service.execute(work)).reason == "PROVENANCE_UNAVAILABLE"
        scope.value = current

        # Accepted revision changes during the private read; no partial observations escape.
        values.on_read = lambda: setattr(model, "value", accepted())
        changed = await service.execute(work)
        assert changed.reason == "AUTHORIZATION_CHANGED" and not changed.observations
        values.on_read = None
        model.value = accepted()
        calls = values.calls

        def revoke_provenance_after_reduction() -> None:
            if values.calls == calls + 2:
                values.value = None

        values.on_read = revoke_provenance_after_reduction
        assert (await service.execute(work)).reason == "AUTHORIZATION_CHANGED"
        values.on_read = None
        values.value = provenance(current)
        calls_model = model.calls

        def revoke_scope_after_reduction() -> None:
            if model.calls == calls_model + 3:
                scope.value = current.model_copy(update={"choice": "WITHDRAWN"})

        model.on_read = revoke_scope_after_reduction
        assert (await service.execute(work)).reason == "AUTHORIZATION_CHANGED"
        model.on_read = None
        scope.value = current
        values.delay = 0.1
        short = work.model_copy(update={"deadline": READ_AT + timedelta(milliseconds=10)})
        assert (await service.execute(short)).reason == "REQUEST_EXPIRED"
        values.delay = 0.0

        # Expiry can fall between the final awaited scope admission and result creation.
        expires_at = READ_AT + timedelta(milliseconds=1)

        def expiry_clock(observed_scope: SyntheticScope) -> Callable[[], datetime]:
            final_scope_ticks = 0

            def expires_at_return() -> datetime:
                nonlocal final_scope_ticks
                if observed_scope.calls == 5:
                    final_scope_ticks += 1
                    if final_scope_ticks >= 2:
                        return expires_at
                return READ_AT

            return expires_at_return

        for change in (
            {"valid_until": expires_at},
            {"choice_valid_until": expires_at},
            {"policy": current.policy.model_copy(update={"approved_until": expires_at})},
        ):
            late_scope = SyntheticScope(current.model_copy(update=change))
            late_service = PadMetadataService(
                late_scope,
                SyntheticModel(accepted()),
                SyntheticProvenance(provenance(current)),
                clock=expiry_clock(late_scope),
            )
            expired = await late_service.execute(work)
            assert expired.reason in {"SCOPE_DENIED", "PROCESSING_NOT_AUTHORIZED"}
            assert not expired.observations

        def unavailable() -> None:
            raise RuntimeError("private-location-do-not-disclose")

        values.on_read = unavailable
        failed = await service.execute(work)
        assert failed.reason == "PRIVATE_PORT_UNAVAILABLE"
        assert "private-location" not in failed.model_dump_json()
        assert not failed.observations

    asyncio.run(scenario())
