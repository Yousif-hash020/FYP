# Historical Sprint 08 native permission observations

The user subsequently instructed autonomous testing without manual input. The [automation override](../specifications/SPRINT_08_AUTOMATION_OVERRIDE.md) and [automated cases](capture-automated-cases.md) now govern local software acceptance. This page preserves the earlier manual method and actual reported observations; its unobserved rows remain historical gaps, not requests for additional user testing. The original manual gate text below is superseded for this task.

The automatic capture tests use canvas video and silent oscillator audio. They verify software/API/SFU behavior but cannot accept native dialogs, pickers or device behavior. C01-C04, M01-M03, S01-S03 and L01 have user-reported PASS observations on2026-10-12. L04 combines the native no-reprompt/device-release observation with already verified actual API/SFU grant-renewal assertions. C02 used a saved browser Block; a fresh prompt denial was not observed. The other7 cases remain pending; sprint acceptance stays BLOCKED until the complete required outcomes are assessed. Completing the interactive runner does not automatically accept it.

The prepared local session uses disposable synthetic institution/student/exam records and a trusted test session against the actual API/PostgreSQL/SFU. Authentication itself was separately tested against real Keycloak. There is no recording or inference. No physical source starts until you click it. Use a camera pointed at a blank test card, silence, and a synthetic window; do not share private desktop content or involve real students. The visible browser has no camera/microphone/screen mocks or automatic permission acceptance.

## Start the prepared session

Run after the full automated verifier has finished, from the repository in PowerShell:

```powershell
docker compose --env-file .env -f infrastructure/compose/compose.yml -f infrastructure/compose/media.yml --profile infra --profile media up -d --wait postgres livekit
.\scripts\start_capture_native_session.ps1
```

This creates a fresh disposable database, rehearses migrations, starts a local fixture API and Vite, then opens native Chromium with the student already checked in under the disclosed synthetic policy. Playwright Inspector pauses the runner while the application stays interactive. The [Windows launcher](../../scripts/start_capture_native_session.ps1) runs the helper in a separate hidden PowerShell worker and returns its PID and session artifact directory; Chromium/Inspector remain visible. Keep Inspector paused while testing. Per-session stdout/stderr and session.json record setup/runner outcome without accepting the matrix. Follow the cases below, then click Inspector **Resume**; the runner stops any remaining visible capture panel and removes only its new synthetic database/session. Navigation/logout already unmounts the panel; Resume does not wait for it to reappear. The default exam is bounded to30minutes; Resume ends that session. The exam deadline starts when the fixture is seeded, before browser startup, so the optional120s case has less than120s remaining at the ready pause point. On any setup error, do not record a PASS; report the error type and visible behavior without credentials. Closing the runner/browser ends the test session. The PostgreSQL/SFU development containers remain until stopped.

For the separate deadline case, start another session with:

```powershell
.\scripts\start_capture_native_session.ps1 -DurationSeconds 120
```

Use browser site permissions to reset decisions between cases, then reload the session page and rejoin if necessary. A reload never silently reacquires media; the browser page's previous device lease may require assigned recovery, so a fresh runner is the reliable way to isolate permission decisions. The helper creates new synthetic fixtures each time. Keep submission/logout cases last; they invalidate the current attempt/session.

The original automated desktop microphone figure rendered two blank labels immediately after scroll. A follow-up synthetic run allowed two paint frames and now shows all three labels; production component/styles are unchanged. Confirm readable controls during the actual M03 case as well. Native JUnit/resource reports use separate capture-native filenames and cannot replace automated evidence.

C01's earlier session did not log its runtime browser version; it used the managed Chromium pin. The current fresh session logs actual Chromium156.0.8078.4. C02 and later results must identify their tested session/version; do not invent missing earlier metadata.

The user subsequently confirmed Allow/camera working in the currently logged Chromium156.0.8078.4 session. This reconfirms C01. The next explicit reply was: “Blocking stops the camera; restarting shows DENIED and indicator stays off.” This records C04 active revocation and C02 denied acquisition using a saved browser Block in session20261011T205706179Z-3ae3711d (launch sourcea7f22b5, production capture unchanged fromf44c500). A fresh permission-prompt denial was not observed. The earlier “camera runs fine” reply referred to Allow and supplies no denial evidence.

The user confirmed the microphone checklist in session20261011T212818201Z-a5cb9c67 (Chromium156.0.8078.4, launch source2b97814): "All checks pass, including no new prompt and microphone indicator off after Stop." This records M01/M03 and L04's native no-reprompt/release portion; L04's actual fresh-grant/resource assertions come from existing source-bound automated evidence. No new production source or full-verifier result is claimed. A separate isolated Chromium app window titled "NeuroProctor Synthetic Screen Test" contains only a local static test card for S01-S03; select that window with audio off.

The user then confirmed S01-S03 in the same logged session: "All checks pass: cancel retains no screen, test card publishes, native Stop sharing stops only screen, and microphone Stop releases it." This covers native picker cancellation, explicit synthetic-window publication with audio off and native Stop sharing without stopping the microphone or reopening the picker. No screen content was recorded or inspected by the agent.

The user confirmed L01 in session20261011T214450474Z-cab286d8 (Chromium156.0.8078.4, launch sourcec0ced24): "Both checks pass: camera Stop preserves microphone, then Stop all releases everything." The runner subsequently completed and removed only its synthetic database; runner completion is separate from this human observation.

The user confirmed C03/M02 in session20261011T214650638Z-bc8b8c6a (Chromium156.0.8078.4, launch sourceaacbc28): "All performed checks pass: dismissed sources stay off, microphone Block shows DENIED, camera is unaffected and Stop all releases it." Native dismissal/Stop and microphone initial-prompt denial are observed. No subsequent late camera Allow was reported; do not attribute that native subcase to this reply. Device selection/unavailability and remaining lifecycle outcomes are still pending.

## Record each actual outcome

Record browser/version, Windows version, source, action, visible result, OS device indicator result, and PASS/FAIL/UNSUPPORTED/BLOCKED. A denied permission is an expected safe result, not a failed student or misconduct finding. Do not invent missing observations.

| Case | Action | Expected safe behavior | Actual outcome |
| --- | --- | --- | --- |
| C01 | Start camera; Allow native permission | Preview and LIVE/PUBLISHING; device indicator on only after choice | PASS: user2026-10-12 observed preview, PUBLISHING and indicator |
| C02 | Start camera; Deny permission | DENIED, no stream/publication; useful retry instruction | PASS: user observed DENIED, no preview/indicator after saved browser Block; fresh prompt denial untested |
| C03 | Dismiss camera prompt, then Stop camera/all; later allow if prompt remains | No late stream retained; device indicator turns off | PASS: user confirms dismissed camera stays off after Stop; native late Allow not observed |
| C04 | Revoke camera permission in browser settings while active | Track/status stops or next native action is denied; no silent restart | PASS: user observed blocking stops camera; denied restart and indicator stays off |
| C05 | Stop camera, select another listed camera, restart | Explicit fresh acquisition of selected device; old device released | BLOCKED |
| C06 | Camera absent/busy/unavailable | UNAVAILABLE with recovery instruction; no false misconduct | BLOCKED |
| M01 | Start microphone; Allow permission | Independent microphone state and silent level preview, no speaker echo | PASS: user confirmed PUBLISHING, level meter and no echo |
| M02 | Deny/dismiss microphone permission; Stop while pending | No microphone retained, camera/screen unaffected | PASS: dismissed mic stays off after Stop; initial prompt Block shows DENIED with camera unaffected; Stop all releases it |
| M03 | Mute/unmute, wait through grant renewal, then Stop microphone | Intentional mute preserved; stop releases mic rather than merely muting | PASS: readable controls, mute persists30s/no prompt, Unmute/Stop and indicator off; actual renewal covered by automated assertions |
| M04 | Revoke mic permission, choose another mic, or unavailable device | Safe visible state, explicit restart; no silent replacement | BLOCKED |
| S01 | Share screen, then cancel native picker | No stream/publication; retry requires another explicit click | PASS: user confirms cancellation retains no screen preview/publication |
| S02 | Select synthetic window/screen with no audio | Screen preview/publication; no incidental screen audio retained | PASS: user selected synthetic test-card window with audio off and confirmed preview/PUBLISHING |
| S03 | Use browser's native Stop sharing control | Screen OFF; camera/mic unaffected; no reopened picker | PASS: native Stop sharing stops only screen, microphone stays publishing, no picker reopens; microphone Stop then releases it |
| L01 | Stop one source, then Stop all while other sources are active | Independent stop, then every device/preview released | PASS: camera Stop preserves microphone PUBLISHING; Stop all releases every preview and device indicator |
| L02 | Navigate away from attempt, then inspect OS indicators | All tracks released on unmount; returning does not silently reacquire | BLOCKED |
| L03 | Disconnect network briefly, restore, then repeat/sustain failure | Visible uncertainty, bounded recovery/stop, no repeated native picker | BLOCKED |
| L04 | Wait through >25s normal grant rotation | Fresh connection without new native permission; no leaked old resource | PASS combined evidence: user30s/no new prompt/device release; f44/16a7 real API/SFU renewal/resource assertions. User did not independently inspect grant metadata |
| L05 | Use separate 120s exam; remain until server deadline | All capture stops, controls ineligible; no continued media | BLOCKED |
| L06 | Submit attempt, or log out last | All devices released; capture cannot continue on old authorization | BLOCKED |

Unsupported native mobile screen capture must be recorded honestly. Desktop/mobile automation here uses viewport emulation and does not prove actual Android/iOS camera or screen picker behavior. The legacy server `Attempt.media_capture` field is not a browser-track attestation; use the capture panel's state and actual native indicators. Recording/AI remain unavailable.

Return the completed case outcomes as text. Do not post credentials, camera pictures, private screen content or real student data. Acceptance requires evaluating failures/unsupported cases against the supported-browser requirements and rerunning affected software gates after any fix.
