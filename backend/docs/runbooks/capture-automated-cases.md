# Sprint 08 automated positive and negative capture cases

The user's [later automated-testing instruction](../specifications/SPRINT_08_AUTOMATION_OVERRIDE.md) replaces manual sign-off for local software acceptance. The existing canvas/oscillator API/SFU tests remain regression coverage. A separate controlled-device Chromium suite tests the real media APIs; it does not fabricate streams, permission outcomes, native error objects or device enumeration.

Run the disposable real-service wrapper from PowerShell with the pinned environment:

```powershell
$env:PATH = (Join-Path $env:APPDATA 'Python\Python314\Scripts') + ';' + $env:PATH
.\apps\api\.venv\Scripts\python.exe -X utf8 -u scripts/authorization_integration.py --mode capture-native-auto
```

The complete wrapper rehearses migrations up/down/up, provisions independent synthetic attempts and starts the actual local API/SFU gateway. Independent attempts avoid reusing leases after navigation, submit or logout. A fixture-only endpoint arms the selected synthetic exam's real 120-second server deadline after browser loading and before its capture UI opens; the browser clock is not accelerated. The endpoint exists only in this disposable test application and requires its synthetic session cookie and exact test Origin. Only the captured synthetic tab is selected. Screenshots, video and traces remain off; no physical student camera, microphone or private desktop content is acquired.

Focused diagnostics may set `NP_NATIVE_SCENARIOS` to one scenario name. They create a fresh database and upgrade it once, test only that scenario and never produce complete-matrix acceptance. The full verifier rejects this diagnostic selection and requires all cases plus complete migration/security/regression checks.

The test browser disables GPU acceleration and warms the pinned SDK before workflow setup. Observers delegate original SDK connection and native peer-construction calls and record only state/error categories. On the loaded Windows host, a bounded local helper temporarily prioritizes only the disposable test process tree and restores surviving processes. These functional checks do not attest cold-start timing, ordinary scheduling latency or capacity.

Pending camera/microphone cases use the default native prompt, without an ASK permission override. A Windows UI Automation adapter invokes the native Allow button only in the disposable Chromium window whose title contains this run's unique ID. The actual Stop handler is dispatched without clicking outside and dismissing that prompt; the subsequent native stream must end immediately. The matrix requires both native Allow outcomes in its evidence. This adapter is scoped to the local Windows host; other hosts need their own native-prompt adapter before claiming this matrix.

| Case | Positive behavior or negative trigger | Required software assertion |
| --- | --- | --- |
| C01 | Native camera permission granted | PUBLISHING and decoded local video dimensions |
| C02 | Native browser camera permission denied | DENIED; no acquired stream |
| C03 | Stop while native permission is pending, then grant it | Late native result ends immediately; source remains OFF |
| C04 | Revoke browser camera permission and explicitly restart | Denied reacquisition; no silent restart |
| C05 | Explicitly select two Chromium test-driver cameras | Exact selected device ID; previous tracks ended |
| C06 | Select a disconnected/stale camera ID | Native constraint failure becomes UNAVAILABLE; no track retained |
| M01 | Native microphone permission granted | Independent publication and visible local meter |
| M02 | Stop pending microphone, then grant; explicitly deny retry | Late track ends; DENIED retry; camera remains publishing |
| M03 | Intentional microphone mute/unmute | Native track enabled state matches intent |
| M04 | Switch microphone IDs; stale ID; revoke/restart | Exact device choice, UNAVAILABLE, then DENIED safely |
| S01 | Chromium test switch rejects native picker | Native NotAllowedError; no retained screen; camera unaffected |
| S02 | Native picker selects only synthetic test tab | PUBLISHING; browser display surface; zero audio tracks |
| S03 | Close only the captured test tab | Native ended event stops screen; camera/mic persist; no new request |
| L01 | Stop camera, then Stop all | Independent microphone publication, then every track ended |
| L02 | Navigate to Dashboard, then return to Attempts | All active camera/mic tracks ended; no automatic acquisition |
| L03 | Lose a real committed grant response; temporary and sustained signaling loss | Same-command response recovery; new grant after transport loss; at most three issued recovery grants; bounded stop; no reacquisition |
| L04 | Wait for actual server grant rotation while muted | New grant; intentional mute retained; same acquired tracks |
| L05 | Reach actual 120-second server deadline | Tracks ended and source controls disabled |
| L06 | Submit and logout in independent attempts | Tracks ended; terminal grant denied; session cookie removed |

Case metadata is written only after each completed assertion step. A failed test or incomplete case set cannot pass the matrix. Files: `artifacts/test-results/capture-native-auto.xml`, `api-capture-native-auto.xml`, and `capture-native-auto-cases/*.json`. Full acceptance also requires the source-bound full verifier; this runbook is a plan until actual results are recorded.

Chromium provides [controlled device configuration](https://chromium.googlesource.com/chromium/src/+/refs/heads/main/media/capture/video/fake_video_capture_device_factory.cc) and [test-only capture selection/rejection switches](https://chromium.googlesource.com/chromium/src/+/refs/heads/main/chrome/common/chrome_switches.h). Permissions are set through the [Chrome DevTools protocol](https://chromedevtools.github.io/devtools-protocol/tot/Browser/#method-setPermission).

The suite proves the listed software behavior with controlled browser devices. Physical device unplug/busy behavior and OS indicators remain unattested. Closing a captured tab exercises native source termination; browser-toolbar Stop sharing has the earlier recorded human S03 observation, not a fabricated new automated UI result. Viewport emulation is not physical mobile support. Direct ICE, 30-stream capacity, recording, AI and deployment approval remain outside this evidence.
