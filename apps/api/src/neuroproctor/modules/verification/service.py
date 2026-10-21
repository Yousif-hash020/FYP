"""Unmounted metadata orchestration; no frame acquisition, decoding or model execution."""

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime

from neuroproctor.modules.verification.contracts import (
    CurrentAuthority,
    ReferenceDescriptor,
    ResultReason,
    VerificationRequest,
    VerificationResult,
)
from neuroproctor.modules.verification.ports import (
    ReferencePort,
    RuntimePort,
    ScopePort,
    UnavailableReference,
    UnavailableRuntime,
    UnavailableScope,
)
from neuroproctor.modules.verification.scheduling import (
    authorized,
    phase_allowed,
    processing_allowed,
    server_time,
)


def now() -> datetime:
    return datetime.now(UTC)


def reference_matches(
    descriptor: ReferenceDescriptor, request: VerificationRequest, at: datetime
) -> bool:
    bound = request.binding
    return (
        descriptor.institution_id == bound.institution_id
        and descriptor.student_id == bound.student_id
        and descriptor.id == bound.reference_id
        and descriptor.version == bound.reference_version
        and descriptor.model_revision == bound.model_revision
        and descriptor.enrollment_policy_version == bound.enrollment_policy_version
        and descriptor.enrollment_revision == bound.enrollment_revision
        and descriptor.expires_at > at
    )


def authority_matches(
    authority: CurrentAuthority, request: VerificationRequest, at: datetime
) -> bool:
    return (
        authority.scope.binding == request.binding
        and authorized(authority, at)
        and phase_allowed(authority, request.trigger)
        and (
            request.trigger.kind != "RECONNECT"
            or request.trigger.reconnect_generation == authority.scope.connection_generation
        )
    )


class VerificationService:
    def __init__(
        self,
        scope: ScopePort | None = None,
        references: ReferencePort | None = None,
        runtime: RuntimePort | None = None,
        *,
        clock: Callable[[], datetime] = now,
    ):
        self.scope = scope if scope is not None else UnavailableScope()
        self.references = references if references is not None else UnavailableReference()
        self.runtime = runtime if runtime is not None else UnavailableRuntime()
        self.clock = clock

    async def execute(self, request: VerificationRequest) -> VerificationResult:
        at = server_time(self.clock())
        if not request.scheduled_at <= at < request.deadline:
            return VerificationResult(request_id=request.request_id, reason="REQUEST_EXPIRED")
        try:
            async with asyncio.timeout(min(60, (request.deadline - at).total_seconds())):
                return await self._execute(request, at)
        except TimeoutError:
            return VerificationResult(request_id=request.request_id, reason="REQUEST_EXPIRED")
        except Exception:
            # No exception text, vectors, operator secrets or private locations escape.
            return VerificationResult(
                request_id=request.request_id, reason="PRIVATE_PORT_UNAVAILABLE"
            )

    async def _execute(
        self, request: VerificationRequest, started_at: datetime
    ) -> VerificationResult:
        def blocked(reason: ResultReason) -> VerificationResult:
            return VerificationResult(request_id=request.request_id, reason=reason)

        authority = await self.scope.current(request)
        at = server_time(self.clock())
        if at < started_at:
            return blocked("CLOCK_INVALID")
        if at >= request.deadline:
            return blocked("REQUEST_EXPIRED")
        if authority is None or not authority_matches(authority, request, at):
            return blocked("SCOPE_DENIED")
        if not processing_allowed(authority, at):
            return blocked("PROCESSING_NOT_AUTHORIZED")
        capability = await self.runtime.current(authority)
        before_reference = server_time(self.clock())
        if before_reference < at:
            return blocked("CLOCK_INVALID")
        if before_reference >= request.deadline:
            return blocked("REQUEST_EXPIRED")
        if capability.model_revision is None:
            return blocked("MODEL_NOT_CONFIGURED")
        if not capability.runtime_available:
            return blocked("MODEL_RUNTIME_UNAVAILABLE")
        if capability.model_revision != request.binding.model_revision:
            return blocked("REFERENCE_UNAVAILABLE")
        if not authority_matches(authority, request, before_reference) or not processing_allowed(
            authority, before_reference
        ):
            return blocked("AUTHORIZATION_CHANGED")
        reference = await self.references.current(authority, request)
        before_process = server_time(self.clock())
        if before_process < before_reference:
            return blocked("CLOCK_INVALID")
        if before_process >= request.deadline:
            return blocked("REQUEST_EXPIRED")
        if not authority_matches(authority, request, before_process) or not processing_allowed(
            authority, before_process
        ):
            return blocked("AUTHORIZATION_CHANGED")
        if reference is None or not reference_matches(reference, request, before_process):
            return blocked("REFERENCE_UNAVAILABLE")
        receipt = await self.runtime.process(request, reference)
        current = await self.scope.current(request)
        after_scope = server_time(self.clock())
        if after_scope < before_process:
            return blocked("CLOCK_INVALID")
        if (
            current is None
            or not authority_matches(current, request, after_scope)
            or not processing_allowed(current, after_scope)
            or current.policy != authority.policy
            or after_scope >= request.deadline
        ):
            return blocked("AUTHORIZATION_CHANGED")
        available = await self.runtime.current(current)
        after_runtime = server_time(self.clock())
        if after_runtime < after_scope:
            return blocked("CLOCK_INVALID")
        if available != capability or after_runtime >= request.deadline:
            return blocked("AUTHORIZATION_CHANGED")
        current_reference = await self.references.current(current, request)
        after_process = server_time(self.clock())
        if after_process < after_runtime:
            return blocked("CLOCK_INVALID")
        if (
            not authority_matches(current, request, after_process)
            or not processing_allowed(current, after_process)
            or current.policy != authority.policy
            or after_process >= request.deadline
            or available != capability
            or current_reference != reference
            or not reference_matches(reference, request, after_process)
            or receipt.request_id != request.request_id
            or receipt.binding != request.binding
            or receipt.reference_id != reference.id
            or receipt.reference_version != reference.version
            or receipt.model_revision != capability.model_revision
        ):
            return blocked("AUTHORIZATION_CHANGED")
        return blocked("VERIFICATION_NOT_IMPLEMENTED")
