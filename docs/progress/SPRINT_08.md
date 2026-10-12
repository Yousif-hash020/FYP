# Sprint 08 - Student Camera, Microphone and Screen Capture

Status: SOFTWARE_VERIFIED baseline on `f44c500`; focused core continuation verified on `bcb9ed0` with mixed-revision native evidence. Full acceptance remains false: L05 native deadline is unresolved. The user authorized progression to Sprint09 after focused main-component checks. No human sign-off is required under the later [testing instruction](../specifications/SPRINT_08_AUTOMATION_OVERRIDE.md).

## Original requirements and implementation

Explicit independent camera, microphone and screen controls; camera/screen video previews and silent microphone level preview; camera/microphone device selection; per-source permission/capture and connection state; complete resource cleanup; fresh short-lived grants; bounded network recovery and deadline handling. Preserve the original visual style, server workflow, tenant/RLS, session/CSRF, and private media boundary. No capture request occurs before a source click. Only standard ACTIVE, current-policy, locally held leases are eligible; supervised alternatives retain their workflow.

`apps/web/src/components/StudentCapturePanel.tsx` lives inside the selected owned attempt. The parent passes its existing ephemeral device UUID and lease generation; no hardware fingerprint or browser storage. Device labels may remain hidden until permission. Stop a source before choosing/restarting a different device. Screen choice occurs synchronously inside the native action; screen audio is never requested and incidental extra tracks are discarded. Microphone preview measures bounded RMS locally without connecting audio to speakers.

`apps/web/src/services/studentCapture.ts` owns capture streams and cancellation generations. Native requests may remain pending until a browser choice; Stop/unmount invalidates them and stops late returned tracks. Policy/state/lease changes, deadline, submit and logout/navigation tear down tracks. Ending the browser screen track stops that source without silently requesting a new picker. Intentional microphone mute survives grant rotation.

Publication uses existing cookie/CSRF `issueMediaGrant`/`connectMedia`/`releaseMediaGrant`. Validate attempt/purpose/source/rights/expiry; do not manufacture a publisher or subscription capability. Renew ten seconds before original expiry with a fresh grant, disconnect old room with stopTracks=false and release its grant, then republish only owned tracks. The independent guard's original expiry never changes. Connection attempts are limited to three with500/1500ms backoff, transport-level deadlines remain in the existing adapter, repeated loss is capped at three recoveries per minute, and authorization denial stops all capture. Network loss is uncertainty, not misconduct. No raw media goes through application HTTP/base64; no media is persisted.

Nginx document Permissions-Policy permits only same-origin camera/microphone/display-capture and denies geolocation. CSP adds only local media preview sources; signaling remains same-origin and cookie-only. Existing backend endpoints/tables/migrations and dependencies are unchanged. `Attempt.media_capture=NOT_IMPLEMENTED` remains a legacy server-side capability marker, not an attestation of current browser tracks; actual browser controls report their local state and do not imply backend monitoring/recording/analysis. READY is not identity verification, coverage remains NOT_ANALYZED.

## Source and tests

42 focused controller tests passed: eligibility/source restrictions; native denial/unavailable/cancellation; partial cleanup; late permission/grant/connect cleanup; duplicate acquisition; source stop; mute/renewal; native-track ended; denial and malformed grants; bounded recovery/flapping; policy/generation/terminal-state changes; server-clock deadline; heartbeat preservation. Strict TypeScript passes; lint has only two pre-existing unrelated hook warnings. The actual API/SFU integration and full regression/security verifier now PASS on the committed revision; these automated results do not accept native-human observations.

New `playwright.capture.config.ts` runs desktop/mobile `tests/capture-integration/capture.spec.ts`. Fresh synthetic exam policy and students are provisioned in disposable PostgreSQL. The production attempt UI must acquire its own real lease, acknowledge policy and start the attempt. Only native source acquisition is replaced with blank canvas video/silent oscillator; API, CSRF, cookie signaling, SFU, grant renewal and track publication remain real. The test verifies preview frames, source state, mute preservation, no URL credential, no repeated permission during renewal, browser screen-stop simulation, explicit stop and submit cleanup. Synthetic browser frames are not native-human permission evidence.

The existing actual-SFU fixture is parameterized into baseline/capture scenarios; all baseline assertions are retained. Existing94PG integrations become95 after adding one capture wrapper, and media browser coverage becomes baseline1 plus capture2 projects. Mandatory full verifier supports08; its automated exit cannot accept the human matrix. No existing historical acceptance JSON is overwritten.

## Human acceptance gate

BLOCKED until a person records native desktop browser allow/deny/dismiss/revoke, camera/microphone device choice/unavailability, screen picker cancellation/browser Stop sharing, independent source stop, navigation/logout/submit, expiration and network recovery. Use only a blank/test-card camera, silence and a synthetic screen/window; no real student or private desktop content. Record browser/version, each action and actual observation, including unsupported cases. Automated mocks cannot pass this gate. Later sprint acceptance remains gated by this prerequisite.

## Evidence and limitations

Current diagnostic logs: artifacts/recovery/sprint08-controller-tests.log, sprint08-actual-sfu.log (failed ImportError), sprint08-integration-import-diagnostic.log (missing uv PATH in diagnostic), sprint08-actual-sfu-retry.log (pending). Failed attempts remain failed; current PASS requires completed output. Screenshots generated by synthetic tests illustrate software only; historical screenshots are preserved separately. Production, institutional privacy/monitoring approval, mobile native-screen support, direct ICE/capacity, recording and AI/model readiness are not established by this sprint.

## Academic use

This record supports requirements/design and test methodology. Results/evaluation must cite the final actual commands, source revision, artifacts, human observation matrix and limitations. No completion date, acceptance or human/model metric is invented.

## Earlier diagnostic snapshots (superseded by the completed checkpoint below)

### Recovery and native-session support update - 2026-10-12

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

## Targeted real-service gate PASS - 2026-10-12

`authorization_integration.py --mode media-browser` completed with2/2 PostgreSQL wrapper cases passed,93 deselected, no failure/error/skip. The baseline SFU browser1/1 and capture desktop/mobile2/2 passed. Capture verifies actual decoded camera frames, all3 source subscriptions, SDK/native mute before/after a fresh grant rotation, one real forwarded signaling interruption followed by a new grant, no native reacquisition, independent browser screen stop, Stop all, restart, submit cleanup, viewer disconnection and terminal409 denial. Raw log: `artifacts/recovery/sprint08-actual-sfu-track-ownership-fixed.log`; elapsed84.32s. Synthetic source/one-shot fault injection remains distinct from native-human observations.

Full regression/security verification subsequently completed PASS on committed implementation `f44c500`; the final checkpoint below supersedes the earlier pending diagnostic snapshots. No sprint acceptance is implied by this targeted result.

## Completed automated checkpoint - 2026-10-12

`python -X utf8 -u scripts/tasks.py verify-sprint --sprint 08` exited0 on `f44c50025a1607c5ead9913ddb14b00912434e1b`, from2026-10-11T20:01:53Z to20:13:08Z (2026-10-12 local). All54 recorded commands exited0. [Source-bound evidence](evidence/SPRINT_08.json). Full log: `artifacts/recovery/sprint08-full-verifier-final.log`. Frozen raw archive: `artifacts/recovery/archives/sprint08-f44/manifest.json`;101 current-run/supporting records and14 preserved fresh visuals, with earlier standalone task summaries explicitly labelled prior-run context. Shared task summary JSONs were not refreshed by the composed verifier: use its command logs and final verify-sprint.json. Historical02-07 ledgers were not rewritten; ten overwritten historical figures were restored to exact prior Git bytes after archiving the new images.

| Gate | Actual completed result | Scope |
| --- | --- | --- |
| API units |309 passed;0 failure/error/skip| Existing API plus scanner completeness regressions |
| Frontend units / SDK pin |82 /2 passed| Includes42 capture controller cases |
| Actual PostgreSQL |95 passed;0 failure/error/skip| Forced RLS/runtime privileges, concurrency, complete migrations up/down/up; browser wrappers included |
| Browser route/auth |16 passed| Mock HTTP contract/route checks, desktop/mobile |
| Actual service/browser |Keycloak2; Directory/Exams/Attempts6each; baseline SFU1; capture2 passed| Real services; capture sources and one signaling fault are synthetic |
| Contracts/types/build/style |7 API contracts, generated types, mypy91files, strict TS, builds, formatting/lint PASS| Two existing hook warnings and existing large bundle advisory remain |
| Source/dependency security |Bandit5713LOC,0errors/0findings; pip/npm0known vulnerabilities; secret scan PASS| License inventory75Python/427JS, not legal approval |
| Image/IaC security |9 image reports and3 IaC reports, nonempty targets,0HIGH/CRITICAL| Five Dockerfiles covered; hash-verified current scanner DBs |
| Proxy/guard/restart |8 negative probes, private nonroot guard readiness, API recreation behind nginx PASS| Actual local gateway; same-origin native-capture policy header separately checked |
| Synthetic request measurement |50requests, concurrency5,0failures; p50=18.05ms/p95=70.83ms| Redis/unauthenticated proxy contracts; not production capacity |

Browser cases nested in PG wrappers overlap those counts. Default and forced-relay paths both selected TURN; direct ICE and30-stream capacity remain UNVERIFIED. No media was recorded, no AI result/model/data/training exists. Readiness is not identity verification.

Post-verifier helper revision `48240d3` changes only the interactive test title and manual Resume cleanup when navigation/logout has already removed the panel. Prettier and strict TypeScript pass; the actual headful helper reached its ready/pause point with no capture mocks. Production application/service/SDK/configuration/dependency source and automated assertions remain unchanged from the fully verified revision. No full-verifier PASS is claimed for this later helper revision. The session is awaiting actual human observations; reaching the pause point is setup evidence only. Do not label its eventual runner completion as sprint acceptance.

Synthetic desktop/mobile figures: [desktop capture](../visual-current/sprint-08-capture-desktop.png), [desktop microphone](../visual-current/sprint-08-capture-desktop-microphone.png), [mobile disclosure](../visual-current/sprint-08-capture-mobile.png), [mobile microphone](../visual-current/sprint-08-capture-mobile-microphone.png). These show synthetic software states, not native permission dialogs or real mobile hardware. The archived originalf44 desktop microphone figure had two blank labels; current published figures are from the follow-up16a7c5d render check, with all labels readable after paint settling. Original figures remain in the immutablef44 archive; native rendering still belongs to human acceptance.

Twelve native matrix cases now have passing evidence; the other7 cases remain pending until recorded in the [human matrix](../runbooks/capture-permissions.md). Parts3/12 and Part13 rule14 require satisfying that gate before Sprint08 acceptance or Sprint09 progression. No future sprint completion is claimed.

## Native-session and visual follow-up - 2026-10-12

The user first reported not tested, then explicitly confirmed C01: camera preview, PUBLISHING state and device indicator after Allow. That earlier browser runtime version was not logged; its expected managed pin is156.0.8078.4. Two later background runners completed with exit0 and removed their own disposable databases; their completion does not accept unobserved native cases. Current launchera7f22b5 logs actual Chromium156.0.8078.4, source revision and launcher hash; fixture ports are checked directly and a running fixture was correctly refused. Native reports have distinct capture-native names, trace/video/screenshots remain off. The original ended fixture's orphan database was removed only after confirming its exact generated name, synthetic exam/timestamps and zero connections; no application or preexisting database was removed.

Targeted `authorization_integration.py --mode media-browser` passed on16a7c5d:2 PG wrappers,93 deselected, baseline SFU1 and capture desktop/mobile2,0failure/error/skip,89.04s. The renderer records visible white Start/Unmute/Stop styles, disabled Start opacity0.4, and waits two paint frames after scroll; the refreshed synthetic figures visibly include all labels. This is consistent with paint timing, not proof of a browser root cause. No production capture component/style/dependency changed. Frozen13-file follow-up manifest: `artifacts/recovery/archives/sprint08-render-16a7c5d/manifest.json`. Full-verifier PASS remains bound tof44c500; later checks are explicitly targeted QA, not a new full-verifier result. At that checkpoint C02 and the remaining cases awaited actual observations; the camera update below records later results.

A first attempted busy-port diagnostic was invalid because the prior session had already finished; it launched another isolated session. Its failed diagnostic log is preserved. A subsequent check while the current fixture was actually listening correctly refused a duplicate launch. This is a launcher check, not native permission acceptance.

Camera observation update: the user clarified that they chose Allow and the camera works in the logged Chromium156.0.8078.4 session, reconfirming C01. They then explicitly reported "Blocking stops the camera; restarting shows DENIED and indicator stays off." C04 active revocation and C02 denied restart using a saved browser Block are recorded PASS in session20261011T205706179Z-3ae3711d. An initial permission-prompt denial was not observed. Three cases now have reported PASS observations;16 remain pending. No production change was needed.

The same native runner subsequently exceeded its1800-second fixture lifetime while Inspector remained paused, exited1 and removed only its disposable synthetic database. This is a failed native runner diagnostic; it neither invalidates the three explicit camera observations nor supplies additional acceptance evidence. Its worker logs, native JUnit reports and metadata are preserved in `artifacts/recovery/archives/sprint08-native-ended/20261011T205706179Z-3ae3711d/manifest.json`. The resource summary predates this launch and is explicitly marked prior-run context. Automated full-verifier and targeted media evidence are unchanged.

A fresh native session reached the ready/pause point on2026-10-12 local, logging Chromium156.0.8078.4, worker24508 and launch source2b97814; session artifacts are in `artifacts/recovery/native-capture/20261011T212818201Z-a5cb9c67`. Production source remains identical to the fully verifiedf44c500 revision. The next requested observations are microphone Allow/publication, readable controls, intentional mute for30seconds without another native prompt, Unmute and Stop/device release. No microphone or later result is accepted before the user reports the actual outcome.

Microphone observation update: the user confirmed the full native checklist in session20261011T212818201Z-a5cb9c67: "All checks pass, including no new prompt and microphone indicator off after Stop." M01 Allow/publication/meter/no echo and M03 readable controls, mute for30seconds, Unmute and Stop/device release are recorded PASS. L04 combines this native no-reprompt/release observation with the existing source-bound f44/16a7 actual API/SFU fresh-grant/resource assertions; the user did not independently inspect grant metadata. Six matrix cases have passing evidence,13 remain pending, and sprint acceptance remains false. The next requested observations are S01 picker cancellation, S02 synthetic-window publication without audio and S03 native Stop sharing with microphone publication preserved. No screen result is accepted before the user reports it.

Screen observation update: the user confirmed S01-S03 in the same logged Chromium156.0.8078.4/session20261011T212818201Z-a5cb9c67: "All checks pass: cancel retains no screen, test card publishes, native Stop sharing stops only screen, and microphone Stop releases it." Native picker cancellation retained no screen, explicit retry selected only the isolated synthetic test-card window with audio off, and native Stop sharing stopped screen while microphone publication continued without reopening the picker. Subsequent explicit microphone Stop released the device. No native screen content was recorded or inspected by the agent. Nine matrix cases have passing evidence,10 remain pending and acceptance remains false. L01 independent camera stop followed by Stop all is now awaiting the user's actual observation.

At the user's request, a fresh session was prepared for L01. The previous session20261011T212818201Z-a5cb9c67 completed its runner with exit0 and removed only its disposable synthetic database; completion adds no unobserved case acceptance. Six diagnostic files are preserved and hash-verified in `artifacts/recovery/archives/sprint08-native-completed/20261011T212818201Z-a5cb9c67/manifest.json`. New session20261011T214450474Z-cab286d8 reached native ready/pause, logging Chromium156.0.8078.4, worker33124 and launch sourcec0ced24. L01 is still awaiting actual camera-Stop/microphone-preservation and Stop-all/device-release observations. Nine cases have passing evidence,10 remain pending and sprint acceptance remains false.

L01 observation update: the user confirmed "Both checks pass: camera Stop preserves microphone, then Stop all releases everything" in native Chromium156.0.8078.4/session20261011T214450474Z-cab286d8, launch sourcec0ced24. L01 is recorded PASS. The runner then completed with exit0 and removed only its disposable synthetic database; its six diagnostic files are archived under `artifacts/recovery/archives/sprint08-native-completed/20261011T214450474Z-cab286d8/manifest.json`. Ten matrix cases have passing evidence,9 remain pending and sprint acceptance is false. A fresh native fixture was started for C03/M02 prompt dismissal, pending-source cleanup and explicit microphone denial; these cases remain unobserved.

C03/M02 observation update: the user confirmed "All performed checks pass: dismissed sources stay off, microphone Block shows DENIED, camera is unaffected and Stop all releases it" in logged Chromium156.0.8078.4/session20261011T214650638Z-bc8b8c6a, launch sourceaacbc28. C03 native camera dismissal/Stop and M02 microphone dismissal/pending-source cleanup, explicit initial-prompt denial and camera independence are recorded PASS. A subsequent late camera Allow was not reported; existing controller tests cover late-result cleanup and are separate evidence. Twelve matrix cases have passing evidence,7 remain pending and acceptance remains false. The requested device inventory informs C05/C06/M04; inventory alone cannot accept those tests.

The subsequent device-inventory reply was "test passed" and supplied no device choices, removable hardware, test actions or observations. No case acceptance changed: C05/C06/M04 remain pending. A choice-based inventory clarification was requested alongside the independent L02 native camera navigation/return check, using the still-running session20261011T214650638Z-bc8b8c6a. Twelve cases retain passing evidence,7 remain pending and sprint acceptance remains false.

## User-directed automated acceptance - 2026-10-12

The user replaced manual testing with autonomous positive and negative cases. [Later acceptance instruction](../specifications/SPRINT_08_AUTOMATION_OVERRIDE.md), [automated matrix/runbook](../runbooks/capture-automated-cases.md). The original handover and12 human observations are preserved; the other7 human cases are not converted to PASS. No further manual input is requested. The new suite exercises Chromium's native media APIs with controlled test-driver devices and protocol permission controls against actual disposable PostgreSQL/API/SFU fixtures. Native observation wrappers delegate unmodified constraints/results; only a synthetic test tab is captured. Physical hardware/OS indicators and actual mobile behavior remain unattested.

The first new fixture attempt failed before browser tests because eight exams exceeded the unchanged30/minute actor mutation budget. The paced retry respects the existing budget; no production limiter, grant lifetime, retry cap or security check was disabled. Nine evidence-validator tests passed, including rejection of missing groups/cases, stale runs/source, failures, browser-version mismatch, wrong scope and expected failures. The nineteen-case browser matrix and fresh full verifier remain pending; acceptance is false until both complete successfully on a stable committed revision.

The first fixed-window pacing attempt still received429. Fixture writes now use at most three actual429 cooldown attempts without disabling the limit. This reached Playwright, which rejected a describe-level launchOptions override before any browser case executed (JUnit0tests; runner exit1). Separate native-media and native-picker-reject projects fix that runner configuration; discovery now lists8 scenarios mapping to19 case IDs, including independent submit/logout steps. These failed diagnostics remain failed. The next run is in progress. Host CPU was measured100%; only the previous task-owned test process tree received temporary AboveNormal priority, recorded in its metadata, with no user application changed. These functional checks are not capacity measurements.

## Focused continuation - 2026-10-12

All85 web tests and strict TypeScript pass after fixing the stale-refresh/Start race; the new regression failed before that fix. Native permissions/devices pass all9 cases on bcb9ed0. Six other native scenarios passed on22eeaf5 and are reused under the user's narrower instruction, with original failure reports preserved. The deadline rerun timed out during setup before any capture case completed; it remains unresolved. This is a focused continuation checkpoint, not a fresh full-verifier or a single-revision complete native matrix. [Evidence](evidence/SPRINT_08.json) records source/run/hash provenance. Sprint09 development proceeds under the explicit later user instruction.
