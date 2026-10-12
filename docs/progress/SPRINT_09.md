# Sprint 09 - Invigilator Live Monitoring Console

## Identification

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED, 2026-10-12. Implementation started and focused checkpoint completed on2026-10-12. The user's focused-testing continuation instruction governs verification; no fresh full-regression PASS is claimed. AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4, and later [testing instruction](../specifications/SPRINT_08_AUTOMATION_OVERRIDE.md).

## Original requirements and acceptance

**Objective:** Secure live monitoring for only assigned invigilators.

**Implement:** Authorized multi-stream live grid, responsive existing-style UI, student/session search and filtering, full-screen viewer, participant/camera/screen-share state, connection/media QoS, bandwidth-aware subscription, disconnected/reconnecting badges, session-specific secure communication/reverification request where policies allow, token/session expiry behavior and forced subscription removal on assignment revocation.

**Security:** Enforce permissions at server-side assignment and LiveKit grant/subscription layers. Never cross-tenant, cross-exam or global stream broadcast; preserve existing WebRTC/SFU architecture.

**Acceptance gate:** Authorized assigned viewer works; unassigned/revoked viewer denied and removed; cross-tenant isolation; low-bandwidth/quality changes; reconnect; UI accessibility and desktop/mobile; real local SFU smoke using synthetic media. Document actual tests, failures, files and screenshots.

## Features and architecture

The existing `/app/live-monitoring` page still calls legacy localhost Socket.IO/AI endpoints and displays invented risk/recording status. Replace that page with the existing glass-panel visual style and the private cookie-authenticated LiveKit transport. No AI result or recording status is inferred from a live stream.

Reuse the existing assigned exam listing, scoped attempt listing, invigilator media grant and server reauthorization watcher. Every tile joins one attempt's private room with a subscribe-only grant. Opening the page never acquires staff camera/microphone or publishes media. A bounded grid permits at most four concurrent tiles; pagination and filtering release hidden subscriptions. Camera and screen previews remain muted. Users can explicitly listen to one microphone at a time.

A viewer controller owns grant renewal, bounded recovery and disposal. It releases known grants, disconnects rooms, detaches remote media and clears timers on removal, navigation, logout and terminal denials. Actual publication mute/subscription state and SDK connection quality drive badges. Low bandwidth selects lower video quality; hidden-page viewers stop. Full-screen controls use the browser API and retain accessible names.

Session-specific communication must use durable, tenant/attempt-bound request metadata with assigned invigilator authorization and owner-only student retrieval. A re-verification request is an invitation for later supervised review, never a successful identity verification. Policy explicitly enables these requests; the default remains disabled. Request bodies are bounded and audited without storing message content in audit logs. Existing server assignment checks and SFU removal remain authoritative even when the UI has stale information.

## Technologies and implementation details

Reuse the installed LiveKit client 2.22.4, React 19 and existing FastAPI/PostgreSQL stack. No new package, model or dataset is required. Future components and version/access questions: [dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md).

## Tests, challenges and outcome

Core implementation: `LiveMonitoring.tsx`, `LiveViewerTile.tsx` and `liveViewer.ts`; the legacy monitor was removed. Eight focused controller tests and two grid/access tests pass. The controller tests cover subscribe-only and cross-attempt capabilities, revocation, bounded failure/flapping, lost-response idempotency, renewal and late completion cleanup. Grid tests cover four-viewer bounds, pagination disposal and an unassigned exam. Strict TypeScript passes for the core implementation. Reports: artifacts/recovery/sprint09-viewer-core-focused.log, sprint09-grid-core.log and sprint09-final-typecheck.log.

The actual two-student monitoring smoke passed on bfaaf7c: isolated private camera/screen previews, bandwidth control and assignment revocation while student publication stayed connected. One browser case and its PostgreSQL wrapper passed;0001-0008 migrations up/down/up passed. It used synthetic canvases, actual API/PostgreSQL/SFU, no physical device capture or recording. Report: artifacts/recovery/sprint09-actual-monitoring.log.

Policy-gated requests and owner receipt acknowledgement are implemented in Attempts, migration0009, generated OpenAPI/TypeScript, exam policy controls and staff/student panels. Six contract cases, two actual PostgreSQL cases and two request-panel cases pass. Positive creation/acknowledgement and negative policy, role, tenant, CSRF, idempotency, revocation, immutable content and post-submit checks passed;0001-0009 migrations up/down/up passed. Mypy and TypeScript pass after correcting test annotations and the new default policy value. The production build passes; the new request service's Bandit scan has zero findings/errors. No package was added.

Two desktop/mobile layout checks pass; exported screenshots were visually reviewed. API responses are mocked for these images, so they establish layout/labels/keyboard focus/overflow only. Full content export expands the viewport height at the original tested width because the application uses a nested scroll container. Original clipped exports and worker-startup/type-check failures remain raw diagnostic history; no failed attempt is called PASS.

The focused local checkpoint covers the main implemented components and reuses prior unchanged server security evidence with explicit revision provenance. Physical microphone playback, native mobile behavior, measured bandwidth savings/capacity and comprehensive WCAG remain unverified. See [evidence](evidence/SPRINT_09.json), [ADR009](../adr/009-assigned-live-grid-and-policy-gated-requests.md) and [runbook](../runbooks/live-monitoring.md). Proceed to Sprint10 under the user's instruction.

## Academic notes

Use this approved scope for requirements/design; implementation/results must cite future actual code, exact versions and real test/evaluation evidence. No start/end dates or results are invented.
