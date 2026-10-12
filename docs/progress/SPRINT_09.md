# Sprint 09 - Invigilator Live Monitoring Console

## Identification

Status: IN PROGRESS; implementation design started 2026-10-12. End: NOT RECORDED. The user's focused-testing continuation instruction governs verification. AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4.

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

One real API/PostgreSQL/SFU monitoring smoke is being prepared, using two synthetic canvas publishers and the actual page. It checks separate private camera/screen feeds, bandwidth control and assignment revocation while students keep publishing. It must pass before real integration is claimed. No new dataset, device capture or recording is involved.

Remaining Sprint09 work: policy-gated communication/reverification request metadata and student retrieval, actual desktop/mobile visual/accessibility checks, and the real monitoring smoke outcome. Acceptance: NOT ACCEPTED. Earlier baseline security/integration checks remain evidence for their original scope; they are not fresh Sprint09 test results.

## Academic notes

Use this approved scope for requirements/design; implementation/results must cite future actual code, exact versions and real test/evaluation evidence. No start/end dates or results are invented.
