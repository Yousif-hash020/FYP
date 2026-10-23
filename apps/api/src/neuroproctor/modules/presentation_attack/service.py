"""Bounded private metadata orchestration; never capture, decode or execute a model."""

import asyncio
import math
import time
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime

from neuroproctor.modules.presentation_attack.contracts import (
    CurrentAuthority,
    ModelAvailability,
    PadRequest,
    PadResult,
    ResultReason,
    TechnicalCode,
    TechnicalObservation,
    TrustedProvenance,
)
from neuroproctor.modules.presentation_attack.ports import (
    ModelPort,
    ProvenancePort,
    ScopePort,
    UnavailableModel,
    UnavailableProvenance,
    UnavailableScope,
)


def now() -> datetime:
    return datetime.now(UTC)


class _Denied(Exception):
    def __init__(self, reason: ResultReason):
        self.reason = reason


class _Clock:
    def __init__(
        self, request: PadRequest, wall: Callable[[], datetime], monotonic: Callable[[], float]
    ):
        self.request = request
        self.wall = wall
        self.monotonic = monotonic
        self.last_wall: datetime | None = None
        self.last_monotonic: float | None = None
        self.started_monotonic: float | None = None
        self.budget = 0.0
        self.check()

    def check(self) -> datetime:
        at = self.wall()
        elapsed = self.monotonic()
        if (
            at.tzinfo is None
            or at.utcoffset() is None
            or not math.isfinite(elapsed)
            or elapsed < 0
            or (self.last_wall is not None and at < self.last_wall)
            or (self.last_monotonic is not None and elapsed < self.last_monotonic)
        ):
            raise _Denied("CLOCK_INVALID")
        at = at.astimezone(UTC)
        if not self.request.scheduled_at <= at < self.request.deadline:
            raise _Denied("REQUEST_EXPIRED")
        if self.started_monotonic is None:
            self.started_monotonic = elapsed
            self.budget = (self.request.deadline - at).total_seconds()
        elif elapsed - self.started_monotonic >= self.budget:
            raise _Denied("REQUEST_EXPIRED")
        self.last_wall = at
        self.last_monotonic = elapsed
        return at


def _admit(
    authority: CurrentAuthority | None, request: PadRequest, at: datetime
) -> CurrentAuthority:
    if authority is None:
        raise _Denied("SCOPE_DENIED")
    bound = request.binding
    policy = authority.policy
    if not (
        authority.binding == bound
        and authority.actor_id == bound.student_id
        and authority.state in {"READY", "ACTIVE"}
        and authority.session_current
        and authority.membership_current
        and authority.student_current
        and authority.lease_current
        and authority.acknowledgement_current
        and authority.valid_until > at
        and policy.version == bound.pad_policy_version
        and policy.notice_version == bound.pad_notice_version
        and policy.notice_sha256 == bound.pad_notice_sha256
    ):
        raise _Denied("SCOPE_DENIED")
    if not (
        policy.enabled
        and policy.processing_basis_approval_sha256 is not None
        and policy.approved_until is not None
        and policy.approved_until > at
        and authority.choice == "ALLOW_PAD"
        and authority.choice_revision == bound.pad_choice_revision
        and authority.choice_recorded_at <= request.scheduled_at
        and authority.choice_recorded_at <= at < authority.choice_valid_until
    ):
        raise _Denied("PROCESSING_NOT_AUTHORIZED")
    return authority


def _model(model: ModelAvailability, at: datetime) -> None:
    if not (
        model.accepted
        and model.model_revision is not None
        and model.approval_sha256 is not None
        and model.valid_until is not None
        and model.valid_until > at
        and (model.approved_until is None or model.approved_until > at)
    ):
        raise _Denied("MODEL_NOT_CONFIGURED")
    if not model.runtime_available:
        raise _Denied("MODEL_RUNTIME_UNAVAILABLE")


def _provenance(
    value: TrustedProvenance | None, authority: CurrentAuthority, request: PadRequest, at: datetime
) -> TrustedProvenance:
    if not (
        value is not None
        and value.binding == request.binding
        and request.scheduled_at <= value.window_start <= value.window_end <= at
        and value.window_end < request.deadline
        and value.valid_until > at
        and len(value.observations) <= authority.policy.max_observations
    ):
        raise _Denied("PROVENANCE_UNAVAILABLE")
    return value


def _reduce(value: TrustedProvenance, gap_ms: int) -> tuple[TechnicalObservation, ...]:
    """Technical uncertainty only: even continuous metadata cannot establish authenticity."""
    counts: Counter[TechnicalCode] = Counter()
    previous = None
    for observation in value.observations:
        codes: set[TechnicalCode] = set()
        if observation.kind in {"TRACK_STARTED", "TRACK_ENDED"}:
            codes.add("TRACK_CONTINUITY_UNCERTAIN")
        if observation.kind == "SOURCE_CHANGED":
            codes.add("SOURCE_CONTINUITY_UNCERTAIN")
        if observation.kind == "TIMESTAMP_DISCONTINUITY":
            codes.add("TIMESTAMP_ORDER_UNCERTAIN")
        if previous is not None:
            if observation.track_generation != previous.track_generation:
                codes.add("TRACK_CONTINUITY_UNCERTAIN")
            if observation.source_generation != previous.source_generation:
                codes.add("SOURCE_CONTINUITY_UNCERTAIN")
            delta = (observation.observed_at - previous.observed_at).total_seconds() * 1000
            if delta < 0:
                codes.add("TIMESTAMP_ORDER_UNCERTAIN")
            elif delta > gap_ms:
                codes.add("TIMESTAMP_GAP")
        counts.update(codes)
        previous = observation
    return tuple(TechnicalObservation(code=code, count=counts[code]) for code in sorted(counts))


class PadMetadataService:
    def __init__(
        self,
        scope: ScopePort | None = None,
        models: ModelPort | None = None,
        provenance: ProvenancePort | None = None,
        *,
        clock: Callable[[], datetime] = now,
        monotonic: Callable[[], float] = time.monotonic,
    ):
        self.scope = scope if scope is not None else UnavailableScope()
        self.models = models if models is not None else UnavailableModel()
        self.provenance = provenance if provenance is not None else UnavailableProvenance()
        self.clock = clock
        self.monotonic = monotonic

    async def execute(self, request: PadRequest) -> PadResult:
        try:
            guard = _Clock(request, self.clock, self.monotonic)
            async with asyncio.timeout(guard.budget):
                return await self._execute(request, guard)
        except _Denied as denied:
            return PadResult(request_id=request.request_id, reason=denied.reason)
        except TimeoutError:
            return PadResult(request_id=request.request_id, reason="REQUEST_EXPIRED")
        except Exception:
            # Port exceptions may contain private identifiers; expose no exception text.
            return PadResult(request_id=request.request_id, reason="PRIVATE_PORT_UNAVAILABLE")

    async def _scope(
        self, request: PadRequest, guard: _Clock, expected: CurrentAuthority | None = None
    ) -> CurrentAuthority:
        current = await self.scope.current(request)
        at = guard.check()
        if expected is not None and current != expected:
            raise _Denied("AUTHORIZATION_CHANGED")
        try:
            return _admit(current, request, at)
        except _Denied:
            if expected is not None:
                raise _Denied("AUTHORIZATION_CHANGED") from None
            raise

    async def _model(
        self, authority: CurrentAuthority, guard: _Clock, expected: ModelAvailability | None = None
    ) -> ModelAvailability:
        current = await self.models.current(authority)
        at = guard.check()
        if expected is not None and current != expected:
            raise _Denied("AUTHORIZATION_CHANGED")
        _model(current, at)
        return current

    async def _execute(self, request: PadRequest, guard: _Clock) -> PadResult:
        authority = await self._scope(request, guard)
        model = await self._model(authority, guard)
        # Recheck scope after awaiting the model gate, before private provenance access.
        authority = await self._scope(request, guard, authority)
        at = guard.check()
        _admit(authority, request, at)
        _model(model, at)
        provenance = await self.provenance.current(authority, request, model)
        at = guard.check()
        value = _provenance(provenance, authority, request, at)
        authority = await self._scope(request, guard, authority)
        model = await self._model(authority, guard, model)
        _admit(authority, request, guard.check())
        observations = _reduce(value, authority.policy.timestamp_gap_ms)
        # Revalidate provenance and owning approvals after the local metadata reduction.
        at = guard.check()
        _admit(authority, request, at)
        _model(model, at)
        confirmed = await self.provenance.current(authority, request, model)
        at = guard.check()
        if confirmed != value:
            raise _Denied("AUTHORIZATION_CHANGED")
        _provenance(confirmed, authority, request, at)
        authority = await self._scope(request, guard, authority)
        model = await self._model(authority, guard, model)
        authority = await self._scope(request, guard, authority)
        at = guard.check()
        _admit(authority, request, at)
        _model(model, at)
        _provenance(value, authority, request, at)
        return PadResult(
            request_id=request.request_id, reason="METADATA_ONLY", observations=observations
        )
