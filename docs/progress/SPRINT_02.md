# Sprint 02 — Identity and Session Authentication

- Owner: Identity
- Status: IN_PROGRESS
- Started: 2026-10-10T02:22:56+05:00
- Dependencies: Sprint 01 PASS; OIDC provider; Redis session store; browser cookies

## Goal and boundaries

Implement OIDC Authorization Code with PKCE against local Keycloak/configurable university IdP, with server-side revocable browser sessions. This sprint authenticates identities but does not provision application roles, authorize tenant resources, or create university directory records; those controls begin in Sprints 03–04.

## UI and API changes

- Preserve `/login` styling while replacing password collection with university SSO initiation.
- Keep `/register` only as an informational route; no insecure self-registration.
- Add `GET /api/v1/auth/login`, `GET /api/v1/auth/callback`, `GET /api/v1/auth/session`, `GET /api/v1/auth/csrf`, and CSRF-protected `POST /api/v1/auth/logout`.
- Use secure HttpOnly session and OIDC-transaction cookies; no bearer tokens in URLs or browser storage.

## Persistence, events, and privacy flow

OIDC transactions and sessions are short-lived server-side records in Redis, keyed by hashes of opaque random cookie identifiers. Store only issuer, subject, display/email claims, authentication time, CSRF secret, and expiry. ID/access tokens are not returned to the browser and are not logged. No database tables, migrations, durable events, biometrics, or media are introduced.

## Threat-model delta

- Callback replay/state/nonce substitution, authorization-code interception, issuer/audience/signature/time validation, JWKS rotation, malicious redirects, fixation, CSRF, origin spoofing, cookie downgrade, log leakage, and revoked/deactivated identities.
- Discovery/JWKS URLs are configuration-controlled; runtime never accepts arbitrary user URLs.
- Production configuration fails closed when HTTPS/cookie/secret requirements are unmet.

## Role/resource matrix

All authenticated subjects receive an identity session only. No application role is inferred from browser input or arbitrary token roles. Health/meta/login/callback remain public as required; session/CSRF require an active session; logout requires the session, trusted origin, and CSRF token.

## Planned tests and exit gates

- Positive PKCE login/callback/session/logout and frontend redirect/expired-session UX.
- Invalid/replayed state, nonce, issuer, audience, signature, `kid`, expiration/time-window, missing code/cookie, revoked session, and unsafe `return_to` denial.
- Cookie flags in development versus TLS environments; session rotation and server-side invalidation.
- CSRF missing/mismatch and untrusted Origin denial.
- JWKS cache refresh/rotation and bounded HTTP timeout/error handling.
- Keycloak discovery smoke using synthetic local configuration; no committed credentials.
- Format, lint, strict types, builds, unit/contract/security/E2E, Compose smoke, dependency/license/secret scans.

## Evidence

Pending implementation and measured gate results.

