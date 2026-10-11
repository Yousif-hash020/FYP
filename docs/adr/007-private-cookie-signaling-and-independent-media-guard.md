# ADR 007: private SFU bearer signaling and independent cleanup guard

Status: accepted Sprint 07 engineering decision. Full verifier PASS at
`039aae1`; hashed evidence in `docs/progress/evidence/SPRINT_07.json`.
University deployment/privacy/network/capacity acceptance remains pending.

## Context

The preserved React application must not put access tokens in URLs/localStorage.
LiveKit's standard browser SDK writes a signaling bearer into its query string.
Self-hosted participant removal does not invalidate previously refreshed tokens;
initial JWT expiry also does not terminate an active RTC session. Paid Cloud
revocation is outside the zero-budget authorization. Camera permissions/UI belong
to Sprint 08, not this media-backend increment.

## Decision

Use one opaque room per attempt. Browser grants contain only an opaque grant ID,
same-origin signaling path, bounded expiration and publish/subscribe/source flags.
No JWT, signing key, PII, tenant, room name or session identifier is returned.
Exact current cookie/Origin/ownership/session fingerprint/device generation and
owning-domain eligibility checks authorize every connection. Students publish only
policy-approved sources; explicitly assigned invigilators subscribe only. Exam/
university managers do not inherit live-view permission. Recorder/AI capabilities
are isolated, disabled contracts until their service-auth owning sprints.

The gateway supplies a short HS256 bearer solely in the private SFU Authorization
header. All SFU control/signaling ports remain private (host loopback mappings
solely for local fixtures). Camera RTP uses WebRTC directly with SFU/TURN, not the
API. Signal buffers are capped at 64 KiB, queues at four, connections at 64. Targets
are fixed operator origins, never browser URLs. Source/room/metadata/admin authority
cannot be supplied in public grant DTOs. Current authority is checked every two
seconds; loss ends access without changing exam outcomes.

The exact Apache-2.0 livekit-client 2.22.4 module is loaded/verified by SHA-256 before
Vite transforms and only its two bearer-query writes are removed. The browser
passes a non-credential protocol marker. Hash/rewrite mismatch fails the build.
This is a reviewed pinned build adaptation, not a global WebSocket override.
Both bounded JSON and official generated protobuf responses strip refresh tokens;
room moves and alternative signaling destinations are rejected. Unknown binary
fields are discarded and unknown-only messages fail closed. A terminal protocol
Leave prevents unauthorized SDK reconnect loops; fresh grants recheck all rights.

An independent non-root media guard shares a private SQLite cleanup outbox with
the API, but has no PostgreSQL/identity credentials or public listener. Only opaque
room/grant UUIDs and cleanup timestamps are stored, never bearer/cookie/frames.
Atomic durable admission precedes SFU connect, requires a fresh guard heartbeat,
caps pending entries globally at 64 and all metadata at 20,000, and denies reuse
of terminal connection IDs. Original application grants expire in at most 30 s.
Disconnect persists cleanup before private RemoveParticipant; failed control is
retried idempotently. The guard independently removes expired/requested entries,
reconciles pending entries on restart before reporting ready, caches bounded
deadlines during journal outage and limits control concurrency to four with a
five-second batch deadline. API polling fails closed on stale guard health.

The domain grant/audit transaction remains in tenant-RLS PostgreSQL. The private
journal is a retry-safe cleanup side effect before connect; grant revocation remains
durable in PostgreSQL and is seen by active watchers, while original deadlines
bound guard cleanup even if the post-commit journal request fails. No cross-domain
row access or broad maintenance database role is introduced. Atomic cross-store
transactions are not claimed. Never lose/reset the cleanup journal to repair a
running SFU; stop/drain SFU first. Production storage, monitoring and independent
security acceptance are external gates.

## Supply chain and consequences

Upstream SFU v1.13.9 failed scanning with four HIGH findings. Rebuild checksum-
verified Apache-2.0 source with digest-pinned Go 1.26.9 and x/net v0.60.0, preserving
SumDB and generated go.mod/go.sum plus upstream LICENSE/NOTICE. No CVE exceptions.
Both runtime and builder must pass scans. Container limits are 512 MiB/2 CPU SFU
and 128 MiB/0.5 CPU guard. SQLite is a bounded development single-host journal, not
an approved university evidence store or distributed lease system. The supported
local API runs one worker; scaling needs separate measured operational acceptance.

Upstream protocol JWT verification permits one-minute clock skew. Our application
expiry and independent actual participant removal are strict and must not rely on
that leeway, token refresh or mere signaling closure. Simultaneous loss of API,
guard, storage and control cannot promise instantaneous removal; protect internal
network/SFU, alert, and stop media on failure. No media server-blind E2EE, camera
authenticity, model quality, production availability or 30-stream capacity claim.

## Evidence requirements and primary references

Mandatory: DTO/token/query/protocol/journal tests; real PG RLS, replay/current-state
negatives; actual two-room synthetic WebRTC video, forced relay candidate statistics,
staff revocation, invalid/old SFU credentials, and real refused-control/reconciliation
checks. Full regression/build/security/image/IaC gates and hashed captures remain
required; targeted diagnostic passes are not sprint acceptance.

- https://docs.livekit.io/frontends/reference/tokens-grants/
- https://docs.livekit.io/transport/self-hosting/ports-firewall/
- https://github.com/livekit/livekit/blob/v1.13.9/pkg/service/auth.go
- https://github.com/livekit/livekit/blob/v1.13.9/pkg/service/wsprotocol.go
- https://github.com/livekit/protocol/blob/a935cd67c29a/auth/verifier.go
- https://pypi.org/project/livekit-protocol/1.1.27/
- Locked SDK source and digest: `apps/web/build/media-sdk-plugin.mjs`.
