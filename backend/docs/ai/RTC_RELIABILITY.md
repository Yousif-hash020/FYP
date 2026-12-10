# Sprint 25 RTC reliability investigation — 2026-10-28

This is local Windows/Docker software evidence. The ten native probes replay existing upstream prerecorded phone-demo frames; the twelve browser lifecycle cases use deterministic canvas video. Neither opens a physical camera or microphone. Models remain disabled. This does not qualify the upstream media's release rights, a detector, a physical camera, a university network, production deployment or the complete academic release.

## Reproduction and root cause

The original failure followed **SFU Docker container recreation**, including a fresh isolated container, room and participant identities on the same ports. It was not an invalid JWT, revoked permission, tenant denial or a crashed/OOM server. Separate browser checks now also exercise participant reconnects, room recreation, SFU restart, Compose recreation and a real API process restart.

With `rtc.node_ip` mapped through Docker NAT and `enable_loopback_candidate: true`, both container loopback and Ethernet sockets advertised the same host endpoint. Signaling reached offer/answer and ICE checking while transport failed. Logs contained duplicate TCP host candidates, UDP-mux packet drops, `sendto: invalid argument` and closed-pipe candidate writes. This made the advertised endpoint ambiguous between a usable Ethernet-backed candidate and an unusable loopback-backed candidate.

Controlled A/B: the same private-interface isolated SFU and native publisher/subscriber failed with loopback gathering enabled and passed with **only `enable_loopback_candidate` changed to false**. Ten subsequent fresh container/room/publisher/camera-worker/disconnect/removal cycles passed on the same ports. The fix does not extend RTC negotiation deadlines. The independent native probe still uses its existing 20-second connection bound.

Evidence: `artifacts/test-results/sprint25-rtc-diagnostic-v1.log`, `-v2.log`, `-v3.log`, and `sprint25-rtc-diagnostic-no-loopback-v1.log`; [ten individual results](../../ml/reports/sprint25-native-ten-cycles-20261028.json). Failed attempts are retained; the successful report does not relabel them as passes.

## Permanent configuration and startup

- `infrastructure/media/livekit/development.yaml` disables duplicate loopback candidate gathering.
- `scripts/prepare_windows_media.py` resolves exactly one private WSL virtual-interface IPv4 address, generates an ignored reviewed configuration and optionally starts cached local dependencies. It fails on ambiguous/non-private addresses. Signaling remains bound to loopback.
- `infrastructure/compose/media-windows.yml` maps ICE and TURN only to loopback and that exact WSL interface. TURN permits that additional IP `/32`; no physical-LAN/public mapping, firewall edit or broad private-network allowlist was added.
- `scripts/serve_local_api.py` privately loads credentials, uses the least-privileged database role and waits for the independent durable media guard to be ready. A surviving guard is reused after API restart. API startup does not migrate or delete data.
- `start_local.bat` uses these helpers and the actual media Compose files. Its hard-coded database credential was removed; credentials remain in the existing ignored environment file. The launcher itself was not used to open unsolicited desktop windows during verification.
- `scripts/authorization_integration.py --preserve` upgrades new synthetic databases only and retains them. The optional native database probe also passes `--preserve`. No database downgrade, drop, restore or volume removal was performed in this increment.

The Windows override is specifically a local host-native RTC configuration. Do not apply its private address to remote clients or an institutional deployment. The original loopback-only configuration remains the generic browser/container fixture.

## Lifecycle and worker corrections

The browser fixture found a separate DOM cleanup defect in **the new test fixture**: the SDK had already detached a video before `TrackUnsubscribed`, so `track.detach()` returned no element and left an empty node. The fixture now owns a track-to-element map and removes elements deterministically. Product UI behavior is checked separately by its existing browser regressions.

A real worker race was reproduced: revocation could commit between the last authority check and the protected SQL write. The write correctly failed closed, but the worker counted expected denial as a processing error. `monitoring.application` now converts only denied 401/403/404 writes with independently confirmed ended authority into a terminal worker signal. The worker drains its queue and closes session state. Runtime/model failures, including 503, still count as errors and fail the job. Two regression cases exercise both outcomes.

The lifecycle driver uses a 60-second bound for Docker operation completion after correction of its initially too-short engine-operation bound; decoded video and RTC connection deadlines are unchanged. Docker fault injection grants the SFU two seconds to stop. These harness changes are separate from the candidate fix and are not offered as the RTC root cause.

## Actual repeated and end-to-end results

Files touched for this increment (earlier unrelated worktree changes remain intact):

| Area | Files |
|---|---|
| Media configuration/startup | `infrastructure/media/livekit/development.yaml`, `infrastructure/compose/media-windows.yml`, `scripts/prepare_windows_media.py`, `scripts/serve_local_api.py`, `start_local.bat` |
| Reproducible verification | `scripts/local_native_rtc.py`, `scripts/local_database.py`, `scripts/authorization_integration.py`, `scripts/sprint25_browser_fixture.py`, `scripts/sprint25_browser_driver.py`, `apps/api/integration_tests/test_camera_worker_database.py`, `apps/web/tests/sprint25/index.html`, `apps/web/tests/sprint25/main.tsx` |
| Worker revocation race | `ml/monitoring/application.py`, `ml/monitoring/worker.py`, `ml/monitoring_tests/test_camera_worker.py` |
| Capture deadline and fixtures | `apps/web/src/services/studentCapture.ts`, `studentCapture.test.ts` in the same directory, `apps/web/src/components/StudentCapturePanel.tsx`, `apps/web/tests/capture-native-integration/native.spec.ts`, `apps/api/integration_tests/native_capture_evidence.py`, `apps/api/tests/test_native_capture_evidence.py` |
| Source hardening | `apps/api/src/neuroproctor/common/middleware.py`, `apps/api/src/neuroproctor/main.py`, `apps/api/tests/telemetry/test_privacy_logging.py` |
| Reviewed dependency pins | `apps/api/uv.lock`, `apps/web/package-lock.json` |
| Default/forced TURN verification | `apps/web/tests/media-integration/media.spec.ts`: selected-current-stream transport metadata, effective ICE policy and a real negative control with TURN endpoints removed |
| Documentation/evidence | `README.md`, this investigation and retained user prompt, AI status/results/commands, media runbook, Sprint 25 progress/evidence, resume/status ledger and final project reference; artifact/source digests in `ml/reports/sprint25-evidence-manifest-v2-20261028.json` |

| Scenario | Result |
|---|---|
| Fresh isolated SFU, room, publisher, camera-only worker, disconnect and container removal | 10/10 passed; each cycle has a separate log, approximately 5.1–5.3 seconds |
| Fresh real API/Redis/PostgreSQL/SFU + browser student and invigilator | Passed; both camera and screen decoded at 320×205 |
| Private camera worker → protected PostgreSQL storage → authenticated event retrieval → actual dashboard component | Passed with `NOT_ANALYZED` observations and Unknown labels, not detector outputs |
| Three authorized participants; active worker revocation; cleanup | Passed; three distinct participants while active, zero after cleanup |
| Student reconnect; invigilator reconnect; camera stop preserves screen | Passed; no stale video elements |
| Delete/recreate room; restart SFU; force-recreate SFU container | Passed; fresh grants and two distinct participants after recovery |
| Real backend process restart with Redis sessions retained | Passed; fresh capabilities, decoded camera and screen, zero participants after cleanup |
| Original revoked worker after all restarts | Remained unauthorized |

Full structured browser evidence: [12 cases](../../ml/reports/sprint25-browser-lifecycle-20261028.json). Retained `v1` through `v8` failed reports distinguish fixture cleanup, operation credentials, the worker race, startup readiness, Docker operation limits and a test-time Vite formatting reload. The passing `v9` run was performed without source mutation during browser execution. The screenshot `artifacts/test-results/sprint25-browser-fixture/stored-observation.png` was visually inspected: two synthetic videos and the real stored-observation panel display Unknown/unavailable results.

The native PostgreSQL gate passed 30 scenarios covering current authorization, real SFU role/source restrictions, invalid/expired JWTs, tenant isolation, public append denial, immutable worker binding, late publication, revocation, observation and temporal rules. [Protected native camera receipt](../../ml/reports/sprint25-protected-native-camera-database-20261028.json). Each report states its own limits; their counts overlap and must not be summed into an invented unique total.

## Reproduction commands

The separate two-student/two-viewer default ICE and forced-TURN gate now passes, including room isolation, active staff revocation and no browser URL bearer. Its selected local candidate retains the actual reported type `prflx`; it is not relabeled `relay`. Both forced streams report effective policy `relay`, a TURN URL and UDP `relayProtocol` on the selected transport carrying decoded video. A valid authorized connection with relay-only policy and TURN endpoints removed fails, excluding silent direct fallback. [Measured receipt](../../ml/reports/sprint25-default-and-turn-20261028.json). The Docker hairpin/NAT explanation for the reflexive alias is an inference; no packet trace was collected. The [WebRTC statistics specification](https://w3c.github.io/webrtc-stats/#dom-rtcicecandidatestats-relayprotocol) defines the selected-candidate TURN metadata used by this check. The earlier literal-type-only failures are retained.

Additional final regressions: 113 frontend unit tests, TypeScript/build, actual Live Monitoring UI and configured source/dependency security gates pass. The latest full native capture matrix now passes all 8 scenarios and 10 video-only cases in a single run. Earlier failed headful and headless runs remain archived; no mixed-run acceptance was used. [Current capture result and history](../../ml/reports/sprint25-capture-browser-v2-20261028.json).

The capture deadline fix also latches terminal state before notifying React, because timer rounding can precede the wall-clock tick. The native deadline case and a unit case holding the clock one millisecond before deadline pass. Dependency remediation installed certifi 2026.10.19 and filelock 4.2.1 from official publisher hashes, and follow-redirects 1.16.2, undici 7.30.1 and zod 4.6.7 through the reviewed npm lock update. Python/npm audits subsequently report no known vulnerabilities. A cached standalone uv tool was recovered outside the synchronized API environment after frozen sync removed its previously untracked installation; no new framework was installed.

Run from the repository root with the existing cached environments. These commands do not require new model/framework downloads.

```powershell
apps/api/.venv/Scripts/python.exe scripts/prepare_windows_media.py --start
apps/api/.venv/Scripts/python.exe scripts/serve_local_api.py
# In another terminal; each invocation creates and removes only its own SFU:
.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe scripts/local_native_rtc.py
.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe scripts/authorization_integration.py --mode sprint25 --preserve
apps/api/.venv/Scripts/python.exe scripts/authorization_integration.py --mode capture-native-auto --preserve
apps/api/.venv/Scripts/python.exe scripts/authorization_integration.py --mode monitoring --preserve
```

The browser lifecycle fixture requires an existing retained synthetic `np_authz_test_…` database at revision 0026. Start `scripts/sprint25_browser_fixture.py --database <synthetic-name>` with the isolated monitoring Python, wait for its READY event, then run `scripts/sprint25_browser_driver.py` with API Python. The fixture owns separate Redis/API/Vite/guard processes. Do not run another fixture on API port 8010 concurrently. Its local command file accepts `quit` for cleanup; it exposes no public test-control endpoint. Cookie state files are ignored and must not be published.

## Data, authorization and acceptance limits

[Read-only preservation check](../../ml/reports/sprint25-database-preservation-20261028.json): existing local schema stays at 0026; the four recorded baseline table counts are unchanged; the original 329,302-byte pre-0026 backup retains SHA-256 `7df5426b4b78377d392d604e199ebe3b721b07d38ce281f123c8492ddb1f8632`. No full restore of this backup was attempted.

Worker JWTs stay private, subscribe-only and short-lived. Current initiating session, staff/tenant/attempt/policy/recording/student-source authority and independent guard checks remain enforced. No qualified inference or automatic job dispatch is claimed. The browser driver explicitly starts an authorized private worker; the application does not yet schedule jobs automatically.

Current Sprint 25 gates, blockers and counts are maintained in [Sprint 25](../progress/SPRINT_25.md), its evidence JSON and [AI integration status](AI_FINAL_INTEGRATION_STATUS.md). Skipped host checks, model qualification and institutional release prerequisites must not be hidden by the successful RTC result; the static continuation below supersedes the earlier lint/type failures.


## Static hardening continuation

The full API quality gates now pass: zero Ruff findings, 354 files formatted,
and no strict Mypy issues in 327 application/test files. The previous 420 lint
findings and 82 type errors remain archived. No rule set or strictness setting
was relaxed. Narrow security suppressions identify synthetic test credential
values; they do not exempt runtime source or real credentials.

The database health probe now receives the asynchronous engine itself rather
than its synchronous `.engine` property. A real PostgreSQL regression checks
that the assembled application reports an actual query latency and continues
to reject unauthenticated and student requests. Temporal rules use typed
capability keys and fail closed for unsupported capabilities. Alert queue
backpressure catches only the expected QueueFull condition; unexpected errors
are allowed to surface. Privacy boolean filters remain SQL expressions using
`is_(True)`. Integration fixtures have correct UUID/JSON/connection types, use
the owning principal ID, and bind the incident immutability SQL parameter.

Verification: 663 API unit passes and the existing single Windows symlink skip;
9 real PostgreSQL checks pass; generated contracts/source boundaries and
frontend typing pass; configured security scans/audits pass. The initial SQL
attempt failed because Docker was stopped; its log is retained separately from
the passing v2 run. Cached services were started without downloads or migrations.
The database remains at 0026 with unchanged baseline counts and backup hash.
Older migration source edits preserve Python structure and SQL tokens; 0026's
exact source digest is unchanged. [Hardening and preservation report](../../ml/reports/sprint25-static-hardening-20261028.json).


## Windows browser mode and capture harness

The installed headless browser returns `NotSupportedError: Not supported` for
both denied and granted camera requests. A separate direct comparison against
the same local origin confirms headed Chromium returns `NotAllowedError` for
denial and a real live video track for grant. This is a measured property of
this installed Windows browser pair, not a claim about all headless Chromium.
[Four diagnostic outcomes](../../ml/reports/sprint25-browser-mode-diagnostic-20261028.json).
The failed headless full run is archived in
`artifacts/test-results/sprint25-native-full-v6`; its failures are not waived.

The final automation uses headed Chromium with CDP permission choices and
controlled devices/test-card tabs. No manual prompt or physical hardware claim
is made. Rate-limit pacing occurs in the fixture's beforeEach, before creating
a page, so a minute-long pacing wait does not leave a blank capture page idle.
Production request limits, capture assertions and RTC deadlines are unchanged.
The earlier headful navigation termination cause was not isolated. The final
headed run passes all eight scenarios and ten cases in one source-bound run;
its matrix and per-scenario receipts are archived in
`artifacts/test-results/sprint25-native-full-v7`.


## Measured health and optional automatic dispatch

The next continuation replaces SFU/Redis placeholder status with configured, bounded HTTP/PING probes and adds optional private dispatch from accepted camera-recording commands. Real health failures and the assembled API/native RTC/PostgreSQL stop/revocation paths pass. Models remain disabled, recorder acceptance is a transport double, and default host startup keeps dispatch disabled. [Architecture, limits and startup](OBSERVATION_DISPATCH.md), [exact current evidence](../../ml/reports/sprint25-operational-integration-20261028.json). The 0026 schema, baseline table counts and original backup are rechecked unchanged; no migrations or destructive database operations occurred. The current source snapshot is `ml/reports/sprint25-evidence-manifest-v3-20261028.json`; v1/v2 remain historical.
