# Sprint 08 - Student Camera, Microphone and Screen Capture

## Identification

Status: NOT STARTED; planning record only. Start/end: NOT RECORDED. Depends on accepted prior software prerequisites. AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part3.

## Original requirements and acceptance

Explicit camera/microphone/screen controls; previews; device selection; capture status; resource cleanup; short-lived grant renewal; bounded network recovery/expiration. Full regression/security, actual synthetic SFU integration and human native-browser permission evidence are required. Historical local implementation was not recovered.

## Features and architecture

No implementation accepted for this scope in this checkout. Preserve the existing UI, modular API, forced tenant RLS, server session/CSRF and private SFU boundaries. Source/endpoints/tables/migrations for this stage: NOT IMPLEMENTED. Prior source is in [reconciliation](SPRINT_RECONCILIATION_MATRIX.md).

## Technologies and implementation details

No sprint-specific package installed or version chosen. Future components and version/access questions: [dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md). Pin and justify actual selections when implemented. No model/data acquisition or metric is recorded.

## Tests, challenges and outcome

Sprint-specific tests: NONE. Acceptance: NOT ACCEPTED. Current prerequisite verification is recorded separately in [health audit](COMPLETED_SPRINTS_HEALTH_AUDIT.md). Dependency, native human or institution checks cannot be passed by mocks. This planning record does not complete a sprint.

## Academic notes

Use this approved scope for requirements/design; implementation/results must cite future actual code, exact versions and real test/evaluation evidence. No start/end dates or results are invented.

## Implementation plan after baseline verification

Preserve `AttemptManagement.tsx` and its existing appearance. Add a student-only capture panel within the selected attempt detail. Pass the existing ephemeral device UUID and current lease generation from the parent; do not create a second owner identity. Local permission/preview must be explicitly user initiated; only ACTIVE, acknowledged, owned attempts can publish through current server media eligibility. Supervised alternatives and undisclosed/disabled sources remain available without forced capture.

Use a testable bounded capture controller for source acquisition, selected device constraints, stream previews and track stop. Serialize control operations, reject late acquisitions after stop/unmount, clean partial acquisition failures, and preserve intentional microphone muting. Screen selection stays a native user action; stopping its browser track updates the UI and prevents silent restart. No real media persistence or backend base64 transport.

Publication uses existing `issueMediaGrant` / `connectMedia` / `releaseMediaGrant` and actual allowed sources. Fetch a new grant before the original expires, switch the room within deadline limits, and release old resources. Treat grant denial, revoked ownership, deadline, logout and terminal attempt as stop/cleanup. Allow only bounded reconnect with visible uncertain state; never infinite retries or silent capture restarts. Do not weaken the independent guard's original expiry.

Narrow document Permissions-Policy to same-origin camera/microphone and local preview media CSP; retain denied geolocation, tenant isolation and cookie-only signaling. Add focused lifecycle/security tests plus desktop/mobile synthetic browser checks and real API/SFU integration. Human native allow/deny/dismiss/revoke/share-picker/device-unavailable tests remain BLOCKED until actual evidence is supplied. No later console, recording, inference or automated allegations belong to this sprint.
