"""Required private ports; there are no production adapters or permissive defaults."""

from typing import Protocol

from neuroproctor.modules.presentation_attack.contracts import (
    CurrentAuthority,
    ModelAvailability,
    PadRequest,
    TrustedProvenance,
)


class ScopePort(Protocol):
    async def current(self, request: PadRequest) -> CurrentAuthority | None:
        """Recheck real principal, tenant, attempt, exam, lease and separate PAD choice/basis."""
        ...


class ModelPort(Protocol):
    async def current(self, authority: CurrentAuthority) -> ModelAvailability:
        """Recheck current accepted PAD gates/runtime; metadata only, never execute a model."""
        ...


class ProvenancePort(Protocol):
    async def current(
        self, authority: CurrentAuthority, request: PadRequest, model: ModelAvailability
    ) -> TrustedProvenance | None:
        """Return bounded trusted metadata, never decode/capture media.

        An owning adapter must atomically recheck the supplied scope, distinct PAD
        choice/basis and accepted model before private access. It must reject stale
        authority, withdrawn provenance, or browser-supplied observations. Service
        snapshots alone are not an authorization transaction across owners.
        """
        ...


class UnavailableScope:
    async def current(self, request: PadRequest) -> CurrentAuthority | None:
        del request
        return None


class UnavailableModel:
    async def current(self, authority: CurrentAuthority) -> ModelAvailability:
        del authority
        return ModelAvailability()


class UnavailableProvenance:
    async def current(
        self, authority: CurrentAuthority, request: PadRequest, model: ModelAvailability
    ) -> TrustedProvenance | None:
        del authority, request, model
        return None
