# ADR-002: OIDC federation with server-side browser sessions

- Status: Accepted for implementation
- Date: 2026-10-10
- Decision owners: Identity and Security Engineering

## Context

NeuroProctor must federate with a university identity provider without collecting passwords or exposing provider tokens to browser JavaScript. Sessions must be revocable and the development stack must remain self-hosted on a 16 GB laptop.

## Decision

Use OpenID Connect Authorization Code with PKCE. The API is a backend-for-frontend: it creates one-time state, nonce, and PKCE records in Redis, exchanges the code, validates the signed ID token against discovery/JWKS metadata, and issues an opaque browser session cookie. Only hashed opaque identifiers are Redis keys. Provider tokens are neither returned to the browser nor retained.

Browser cookies are HttpOnly and SameSite=Lax; deployed TLS environments require Secure cookies, an HTTPS issuer and redirect URI, and a confidential client secret. Mutating requests require both an exact trusted Origin and a session-bound CSRF token. Identity establishes no application role; authorization and institutional scope begin in Sprint 03.

Local Keycloak publishes browser endpoints at `localhost:8081`. A development-only, configuration-controlled backchannel rewrite lets the API container reach those same endpoint paths at `keycloak:8080`. This rewrite is rejected in staging and production.

Use patched Alpine-based non-root API/web/IdP runtimes to keep the critical/high image gate clear on the laptop. The IdP preserves Keycloak's distribution except for a checksum-pinned, unmodified Microsoft JDBC dependency upgrade; its classpath filename is retained. The custom IdP image explicitly binds inside its container to `0.0.0.0`; Compose exposes it only on host loopback. Use Bash explicitly for the management health probe. Cap Keycloak at 768 MiB and 2 CPU cores, and allow initialization time without declaring a successful browser flow until it is measured.

## Consequences

Sessions can be revoked individually or by issuer/subject without waiting for an ID token to expire. Redis loss signs users out safely. Key rotation is handled by one forced JWKS refresh when an unknown `kid` appears. The application depends on IdP and Redis availability for new logins; established sessions continue only while their Redis records exist. Production federation metadata, client registration, TLS, deactivation-event wiring, and university acceptance remain deployment gates.

