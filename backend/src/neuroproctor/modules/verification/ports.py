"""Required private owning ports. No SQL stand-ins, key access or permissive defaults."""

from typing import Protocol

from neuroproctor.modules.verification.contracts import (
    CurrentAuthority,
    MetadataProcessingReceipt,
    ReferenceDescriptor,
    RuntimeAvailability,
    VerificationRequest,
)


class ScopePort(Protocol):
    async def current(self, request: VerificationRequest) -> CurrentAuthority | None:
        """Recheck real actor, tenant, roster, attempt, lease, policy and enrollment authority."""
        ...


class ReferencePort(Protocol):
    async def current(
        self, authority: CurrentAuthority, request: VerificationRequest
    ) -> ReferenceDescriptor | None:
        """Resolve audited current metadata inside enrollment ownership; never return bytes."""
        ...


class RuntimePort(Protocol):
    async def current(self, authority: CurrentAuthority) -> RuntimeAvailability:
        """Recheck exact accepted model and runtime availability, without fabricated frames."""
        ...

    async def process(
        self, request: VerificationRequest, reference: ReferenceDescriptor
    ) -> MetadataProcessingReceipt:
        """Metadata-only foundation hook, incapable of a match, score or quality result."""
        ...


class UnavailableScope:
    async def current(self, request: VerificationRequest) -> CurrentAuthority | None:
        del request
        return None


class UnavailableReference:
    async def current(
        self, authority: CurrentAuthority, request: VerificationRequest
    ) -> ReferenceDescriptor | None:
        del authority, request
        return None


class UnavailableRuntime:
    async def current(self, authority: CurrentAuthority) -> RuntimeAvailability:
        del authority
        return RuntimeAvailability()

    async def process(
        self, request: VerificationRequest, reference: ReferenceDescriptor
    ) -> MetadataProcessingReceipt:
        del request, reference
        raise RuntimeError("Private verification is unavailable")
