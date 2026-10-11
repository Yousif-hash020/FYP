# Sprint 08 - Student Camera, Microphone and Screen Capture

Status: SOFTWARE_IMPLEMENTED; verification IN_PROGRESS; acceptance BLOCKED pending human native-browser observations. Start:2026-10-11. End/acceptance:NOT RECORDED. Baseline01-07 local health gate passed before reconstruction; no historical local capture source was recovered. Authority: [consolidated user prompt](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part3/3A/12.

## Original requirements and implementation

Explicit independent camera, microphone and screen controls; camera/screen video previews and silent microphone level preview; camera/microphone device selection; per-source permission/capture and connection state; complete resource cleanup; fresh short-lived grants; bounded network recovery and deadline handling. Preserve the original visual style, server workflow, tenant/RLS, session/CSRF, and private media boundary. No capture request occurs before a source click. Only standard ACTIVE, current-policy, locally held leases are eligible; supervised alternatives retain their workflow.

`apps/web/src/components/StudentCapturePanel.tsx` lives inside the selected owned attempt. The parent passes its existing ephemeral device UUID and lease generation; no hardware fingerprint or browser storage. Device labels may remain hidden until permission. Stop a source before choosing/restarting a different device. Screen choice occurs synchronously inside the native action; screen audio is never requested and incidental extra tracks are discarded. Microphone preview measures bounded RMS locally without connecting audio to speakers.

`apps/web/src/services/studentCapture.ts` owns capture streams and cancellation generations. Native requests may remain pending until a browser choice; Stop/unmount invalidates them and stops late returned tracks. Policy/state/lease changes, deadline, submit and logout/navigation tear down tracks. Ending the browser screen track stops that source without silently requesting a new picker. Intentional microphone mute survives grant rotation.

Publication uses existing cookie/CSRF `issueMediaGrant`/`connectMedia`/`releaseMediaGrant`. Validate attempt/purpose/source/rights/expiry; do not manufacture a publisher or subscription capability. Renew ten seconds before original expiry with a fresh grant, disconnect old room with stopTracks=false and release its grant, then republish only owned tracks. The independent guard's original expiry never changes. Connection attempts are limited to three with500/1500ms backoff, transport-level deadlines remain in the existing adapter, repeated loss is capped at three recoveries per minute, and authorization denial stops all capture. Network loss is uncertainty, not misconduct. No raw media goes through application HTTP/base64; no media is persisted.

Nginx document Permissions-Policy permits only same-origin camera/microphone/display-capture and denies geolocation. CSP adds only local media preview sources; signaling remains same-origin and cookie-only. Existing backend endpoints/tables/migrations and dependencies are unchanged. `Attempt.media_capture=NOT_IMPLEMENTED` remains a legacy server-side capability marker, not an attestation of current browser tracks; actual browser controls report their local state and do not imply backend monitoring/recording/analysis. READY is not identity verification, coverage remains NOT_ANALYZED.

## Source and tests

42 focused controller tests passed: eligibility/source restrictions; native denial/unavailable/cancellation; partial cleanup; late permission/grant/connect cleanup; duplicate acquisition; source stop; mute/renewal; native-track ended; denial and malformed grants; bounded recovery/flapping; policy/generation/terminal-state changes; server-clock deadline; heartbeat preservation. Strict TypeScript passes; lint has only two pre-existing unrelated hook warnings. Focused actual API/SFU integration and full regression/security verification remain IN_PROGRESS, so these are not acceptance results.

New `playwright.capture.config.ts` runs desktop/mobile `tests/capture-integration/capture.spec.ts`. Fresh synthetic exam policy and students are provisioned in disposable PostgreSQL. The production attempt UI must acquire its own real lease, acknowledge policy and start the attempt. Only native source acquisition is replaced with blank canvas video/silent oscillator; API, CSRF, cookie signaling, SFU, grant renewal and track publication remain real. The test verifies preview frames, source state, mute preservation, no URL credential, no repeated permission during renewal, browser screen-stop simulation, explicit stop and submit cleanup. Synthetic browser frames are not native-human permission evidence.

The existing actual-SFU fixture is parameterized into baseline/capture scenarios; all baseline assertions are retained. Existing94PG integrations become95 after adding one capture wrapper, and media browser coverage becomes baseline1 plus capture2 projects. Mandatory full verifier supports08; its automated exit cannot accept the human matrix. No existing historical acceptance JSON is overwritten.

## Human acceptance gate

BLOCKED until a person records native desktop browser allow/deny/dismiss/revoke, camera/microphone device choice/unavailability, screen picker cancellation/browser Stop sharing, independent source stop, navigation/logout/submit, expiration and network recovery. Use only a blank/test-card camera, silence and a synthetic screen/window; no real student or private desktop content. Record browser/version, each action and actual observation, including unsupported cases. Automated mocks cannot pass this gate. Later sprint acceptance remains gated by this prerequisite.

## Evidence and limitations

Current diagnostic logs: artifacts/recovery/sprint08-controller-tests.log, sprint08-actual-sfu.log (failed ImportError), sprint08-integration-import-diagnostic.log (missing uv PATH in diagnostic), sprint08-actual-sfu-retry.log (pending). Failed attempts remain failed; current PASS requires completed output. Screenshots generated by synthetic tests illustrate software only; historical screenshots are preserved separately. Production, institutional privacy/monitoring approval, mobile native-screen support, direct ICE/capacity, recording and AI/model readiness are not established by this sprint.

## Academic use

This record supports requirements/design and test methodology. Results/evaluation must cite the final actual commands, source revision, artifacts, human observation matrix and limitations. No completion date, acceptance or human/model metric is invented.

## Recovery and native-session support update - 2026-10-12

The first actual-SFU diagnostic failed before browser execution because both baseline/capture guard fixtures exceeded the15s startup budget. A fresh isolated import was measured at30.829s under local load. Only test fixture startup was widened to60s; the4s live-heartbeat rule and runtime expiry/revocation are unchanged. The next diagnostic remains pending. No readiness check was removed or skipped.

A separate `authorization_integration.py --mode capture-manual` provisions a bounded30-minute native Chromium session with no capture mocks. [Runbook and observation matrix](../runbooks/capture-permissions.md). Optional120s exam mode exercises actual deadline cleanup. Full automated verification rejects manual-session mode; interactive runner completion is not human acceptance. A new concurrency regression covers stopping one pending source without cancelling another source's independent permission choice, pending execution with the full suite.

```mermaid
stateDiagram-v2
    [*] --> Off
    Off --> Requesting: explicit eligible source click
    Requesting --> Preview: native permission allowed
    Requesting --> Off: deny/cancel/Stop
    Preview --> Publishing: current lease and fresh grant + SFU publish
    Preview --> Off: authorization denial
    Publishing --> Publishing: fresh grant rotation, preserve owned tracks/mute
    Publishing --> Recovering: network uncertainty
    Recovering --> Publishing: bounded new-grant recovery
    Recovering --> Off: denial/retry budget exhausted
    Publishing --> Off: Stop/native ended/deadline/lease or policy change/unmount
```

Measured cold startup profile: guard46.254s, Settings1.672s, HTTP client3.5s. Type annotations imported attempt/database repositories transitively for12.510s; deferring those imports in media/tokens.py reduced guard import to29.239s, without changing signing/authorization logic. Browser fixture lifetime is now separately bounded360s (includes guard, Node/Vite and two capture projects); its runtime HTTP/signaling/grant expiry deadlines remain unchanged. Source publication is verified with a real assigned viewer subscribing to all three source types and decoding video. Prior fixture/proxy failures remain failed evidence, not acceptance.

## Continued verification - 2026-10-12

The bounded actual-SFU diagnostic completed with failures: the baseline browser timed out at90s, desktop capture controls remained ineligible, and mobile capture had not published within the test's5s assertion window. Host CPU load was measured at100% while unrelated game/capture applications were running; this is a timing confounder, not proof of the failure cause. These failed results remain in `artifacts/recovery/sprint08-actual-sfu-bounded-fixture.log`.

The new capture module now defers SDK loading until explicit source acquisition and loads it before issuing the short-lived grant. The capture browser fixture awaits actual workflow command responses and allows publication assertions to observe the existing bounded connection path; no production HTTP, signaling, grant-expiry or guard freshness limit changed. Safe fixed stage messages identify progress without credentials. All40 controller tests passed again; the real service rerun and full regression/security gates remain pending. Formatting verification explicitly includes the new panel/config. Native observations remain BLOCKED.

## SDK mute preservation fix - 2026-10-12

The actual desktop and mobile capture cases progressed through real publication, decoded viewer frames and fresh grant renewal, then failed because the native microphone was re-enabled during SDK wrapping/republication. No real audio was used: the fixture remains a silent oscillator. SDK2.22.4 LocalTrack initialization sets native enabled from its own mute state. The previously injected fake room did not expose this behavior.

The capture adapter now constructs a user-provided LocalAudioTrack and applies intentional mute before publishing, carries SDK mute/unmute signals, and preserves controller intent independently of mutable native enabled state. Stop releases devices; mute preserves the owned microphone without implicit SDK device acquisition. A new regression models SDK re-enabling during publication. All41 controller cases and strict TypeScript pass; actual viewer tests now require the remote microphone mute flag and native enabled=false before/after grant rotation.

The full verifier on03afb59 was interrupted deliberately when this new defect was identified, after formatting/lint/types/build had passed. It is INVALID as a full verification result. The real-service rerun and a fresh full source-bound verifier remain pending. User confirmed pausing/closing the unrelated high-load applications; test startup improved without increasing any production limit. Prior failed/interrupted logs are retained.

## Capture track ownership and terminal-command verification - 2026-10-12

The mute-fixed actual run passed baseline default/forced-relay isolation and active staff revocation. Both capture viewports passed publication, remote/native mute preservation through renewal, independent screen stop, Stop all and submission cleanup, then failed because test teardown tried releasing an already terminal attempt grant. The API's409 is correct; the fixture now explicitly requires terminal denial and viewer disconnection rather than an unauthorized successful command. Synthetic screenshots use visible viewport views plus a separate microphone view; clipped overflow-region screenshots are not acceptance figures.

A one-shot test-only WebSocket route forwards unchanged frames to/from the real gateway/SFU, then closes one signaling connection. Native-human mode installs no route or source mocks. This discovered SDK disconnect cleanup stopping native tracks before recovery: capture-specific connect now sets stopLocalTrackOnUnpublish=false and watches SignalReconnecting as well as full reconnect/disconnect. The ordinary media caller retains its prior default. Capture owns explicit native stop, deadline/eligibility cleanup and exhausted recovery; an already ended track is removed rather than claimed as LIVE. The added ended-without-event regression covers native programmatic stop semantics. All42 capture controller tests,10 transport tests and strict TypeScript pass. Final real-service rerun/full source-bound verification remain pending.
