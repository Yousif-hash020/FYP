# Sprint 07 — WebRTC media gateway

Owner: Media Access. Status: PASS. Dependencies: Sprints 01–06 PASS;
Sprint 06 evidence checkpoint `6e57f9f4fb7b78085bda4a4ed7772af4150b5967`,
verified implementation `672d9d4`. Completed checkpoints remotely verified in
private `Yousif-hash020/FYP`; Actions disabled, mandatory local gates unchanged.

## Accepted full verification

`python scripts/tasks.py verify-sprint --sprint 07` exited 0 at
2026-10-11T14:40:26.627203Z on unchanged implementation
`039aae1a5fd1e7335743f50209b43e5249f62ac1`. Capture ran before changing HEAD:
`docs/progress/evidence/SPRINT_07.json` contains 54 successful command records,
artifact hashes, image IDs and immutable ignored local archives. Historical failed
candidate/diagnostic statements below are superseded, never accepted as evidence.

Passed: format/lint/strict types/API wheel/frontend build; 305 API units, 39 web
units, two native pinned-SDK tests; seven OpenAPI contracts/generated types/source
boundaries; 94 real PostgreSQL integration tests (zero skipped), including actual
API/browser wrappers. Directory/Exams/Attempts browser checks: six each; route/auth
16; independent real Keycloak two; actual two-student SFU browser one. Migration
0001–0008 up/down/up, tenant/RLS/runtime privileges/immutability/audit/CSRF/current
eligibility/lease/source/role negatives passed. Invalid and explicitly old signed
JWTs rejected by actual SFU; original application expiry and independent guard
removal passed without an API watcher. Durable refused-control/restart removal and
active assigned-staff revocation/reconnect denial passed. This is not a physical
API-crash benchmark or production HA validation.

Actual default ICE and forced TURN both selected relay on this Docker/NAT host;
no direct-candidate claim. Four measurements received 516–706 video bytes and three
decoded frames each; viewer connect 2327.4–2445.8 ms, selected-pair RTT 3–15 ms.
Synthetic animated canvases only. SFU snapshots include startup and active media,
peak observed 46.44 MiB / 512 MiB, 53.33% Docker CPU; cumulative network counters,
not an SLO or 30-stream capacity benchmark. `CAPACITY_30_UNVERIFIED` remains.

Docker nginx/API denied eight unauthenticated/foreign-origin media accesses;
independent guard UID 10001, private directory/file modes, zero effective
capabilities and fresh heartbeat passed. All required containers became healthy;
API recreation through the existing proxy recovered. Bounded 50-request/concurrency
five proxy denial measurement: zero failures, P50 58.18/P95 109.67 ms. Audited ASGI
reads with real PostgreSQL, concurrency five/pool two: Attempts 279.19/394.74 ms,
Exams 199.62/341.26, Directory 205.05/260.54, Authorization 80.65/163.80 (P50/P95,
network excluded), zero failures; 50-row atomic import 1448.88 ms.

Bandit/pip/npm/secret gates: zero findings; nine images (including SFU runtime and
builder) and three IaC scans: zero HIGH/CRITICAL findings. Locked license inventory
75 Python/427 JavaScript; institutional legal/redistribution review pending.
Fresh Attempts desktop/mobile, Exams desktop/mobile, Directory mobile and Access
desktop screenshots visually reviewed: retained monochrome glass/chamfer layout,
self-hosted typography, wrapped mobile content. No physical-media screenshots.
Existing two legacy hook lint warnings and build-size/deprecation warnings remain
reported, not suppressed; no mandatory failure ignored.

Implemented: private SFU/TURN source build, isolated Media domain/migration,
current owning-domain ports, typed cookie/CSRF grant API, strict signaling/protobuf
redaction, pinned SDK integration, independent durable removal guard, resource and
failure limits, actual unit/PG/SFU/browser/proxy/security tests and reproducible
Compose/runbook/ADR/evidence. Student physical permission UI belongs to Sprint 08.
Recording, inference and answers are not implemented. Recorder/AI service contracts
remain disabled. All external weights absent; `NOT_ANALYZED`, no accuracy claims.
University network/TLS/privacy/accessibility/model/capacity/independent-security and
production authorization gates remain pending. Next: Sprint 08 after checkpoint.

## Design before implementation

Deploy memory-capped self-hosted LiveKit with embedded TURN, isolated from public
signaling access. Media owns an opaque room per attempt and bounded, expiring
participant grants. Attempts exports a typed current-eligibility port (no cross-
owner row imports): published exam, current window and policy acknowledgement,
active workflow, supervised approval and current student session/device generation;
staff must be explicitly assigned invigilator, not merely an exam manager. Student
publish-only (policy-approved sources), invigilator subscribe-only; no metadata/data
publishing or room administration. Recorder/AI permissions remain separately scoped
service capabilities, disabled until their owning services/authentication exist.
No camera permission UX, recordings or AI in this sprint. Synthetic media only.

Control flow: authenticated/CSRF-safe grant creation → isolated same-origin
signaling route → private SFU; camera RTP flows directly through WebRTC/SFU/TURN,
never API REST/WebSocket media messages. No client room/owner/tenant/role/metadata
authority. JWT signing secrets server-only, no logs or browser URL/localStorage
tokens. Cookie plus exact Origin and current grant ownership/rights/lease checks
authorize every signaling connect/reconnect. Short expiry alone is insufficient:
watch current authority, remove SFU participants and deny fresh/replayed joins on
expiry, revocation, disconnect, recovery lease change, submission/deadline or policy
change. Control outage must deny new joins and honestly disclose coverage loss.

Research found standard LiveKit browser signaling transports access_token in its
query; self-hosted RemoveParticipant does not invalidate old/refreshed tokens.
Do not waive master F2 or require paid Cloud. Server supports Authorization Bearer
headers. Evaluate a tightly scoped, reproducible SDK transport integration and
cookie-authorized gateway that adds Bearer only to the private SFU handshake.
Preserve protocol, bounded signaling buffers/timeouts and no arbitrary proxy URLs.
Must demonstrate reconnect/token refresh cannot bypass current server checks.

Proposed API: POST `/api/v1/media/attempts/{attempt_id}/grants`, GET grant status,
DELETE own/authorized grant; WebSocket signaling with opaque grant identifier and
allowlisted protocol parameters only. Strict task/source grant DTOs, rate limits,
bounded lifetime and no user-created service identity. Persist room/grant metadata,
hashed session association and immutable access audit, composite tenant FKs/forced
RLS/least-privilege migration; no JWT/session secrets persisted in media tables.
Owning-domain ports and composition stay typed and boundary-tested.

UI unchanged except necessary coverage/status disclosure and typed service contracts;
student permission/client features belong to Sprint 08, invigilator console to 09.
No unsafe global WebSocket monkeypatch, undocumented auth bypass or URL token shim.

## Threat delta and roles

Cross-student/tenant room joins, institution/exam-scope invigilator without business
assignment, student subscribing, viewer publishing/admin escalation, forged sources,
stolen/replayed grants, old lease and expired policy, stale participant retaining
media after authority change, cookie CSWSH, JWT/URL/log leakage, arbitrary proxy
target/SSRF, unbounded signaling and SFU TURN resources. Deny by default and require
actual SFU enforcement; a decoded JWT is not a room-isolation or revocation test.

## Required verification before PASS

Strict DTO/config/JWT grants/source/TTL units; current eligibility port with real
PG role/status/enrollment/assignment/owner/device/deadline negatives; all mutation
CSRF/Origin, missing configuration fail closed; migration up/down/up, pooled RLS,
least privilege, atomic audit and idempotence/resource limits. Real two-student
isolated SFU rooms with synthetic peers and subscribe-only assigned viewer, denied
cross-room/exam joins and publish escalation; short/invalid JWT; active revoked-user
kick plus reconnect replay denial, expiry and control outage recovery. Forced TURN
fallback smoke locally where network supports it, actual selected relay candidate
evidence. Bounded 2-peer resource/network measurement, CAPACITY_30_UNVERIFIED.
Full format/lint/types/build/regression/contracts/browser/security/dependency/license/
seven existing plus SFU image/IaC scans. No unresolved high/critical vulnerabilities
or actual gate omissions accepted. Record failures/repair then stable-SHA full gate,
capture hashed evidence, checkpoint and push only on PASS.

## External gates

University network/TLS/TURN reachability and real browser/network matrices,
monitoring/privacy/accessibility approval, production capacity/independent security,
permitted real model artifacts and dataset quality remain pending. These do not
authorize real biometric collection, paid services or production deployment.

## Latest candidate diagnostics — acceptance still pending

Implementation includes the isolated media domain/migration 0008, typed owning
eligibility ports, cookie/CSRF public grants and exact-Origin signaling, server-only
private SFU bearer, strict official JSON/protobuf refresh redaction, pinned SDK
query-write removal, durable independent removal guard and local SFU/TURN Compose.
No student capture UI, recording or inference has been added out of sprint order.
No models downloaded or trained. Missing analysis remains `NOT_ANALYZED`.

Latest targeted real-PG run: 24 passed/69 deselected (171.66 s), including actual
SFU forbidden viewer publish/student screen source, invalid/old signed JWT,
role/device/current policy/expiry isolation and independent guard expiry without
an API watcher, plus refused-control durable restart reconciliation. Actual browser
passed (17.0 s): two isolated animated canvas streams, default ICE and forced TURN
relay, active scoped-staff revocation and no browser URL credential. Default ICE
also selected relay on this Docker/NAT host; do not claim direct candidate success.
Measurements include actual decoded frames/bytes/connect/RTT and bounded Docker
resource snapshots, not a 30-stream benchmark. Full stable-SHA gates still required.
API diagnostic 281 units passed; later 65 media-only units including new control
fault units passed. Web diagnostic 39 passed; mypy 86 source files passed. These
counts are interim, not final full-regression acceptance.

Intermittent browser failures were traced to SFU HTTP 500 `reached configured
limit for node`: `limit.num_tracks` is GLOBAL incoming plus outgoing, not a per-
student limit. Four was reached by two publishers/two viewers, and statistics can
lag disconnect/rejoin. Corrected to a bounded 32-track development node budget;
512 MiB/2 CPU, 1.5 MB/s, 64 connections and strict source grants remain bounded.
Official pinned source `pkg/routing/selector/utils.go` confirms the node-wide check.
No vulnerability/authorization test waived. SDK connection deadline is eight seconds;
failed-upgrade validation terminates with authenticated HTTP 403 rather than the
generic 404 which the SDK misinterpreted as unsupported-version fallback. Room-create
failures now also queue durable cleanup and close before upgrade. Negative deadline
fixture originally violated the database minimum exam interval; moved both synthetic
start/end into the past to test actual expiry without invalid fixture data.

Runtime SFU rebuilt image scan has zero HIGH/CRITICAL; full nine-image (including
SFU builder), three IaC, dependency/secret, Docker guard health/proxy/IdP regression,
stable source checkpoint, hashes, visual review and evidence capture are pending.
Nothing from Sprint 07 is pushed or marked PASS until those gates succeed.

Pre-checkpoint latest diagnostics: full API 288/288 and mypy 86 files passed;
39 web tests, two native pinned-SDK tests, formatting/lint/types passed. Bandit
5678 lines/zero suppressed/zero findings, pip-audit/npm audit/secret scan passed;
license inventory 75 Python and 427 JavaScript entries. Nine candidate images
(including patched SFU runtime and builder) and three IaC scans exited 0 with no
HIGH/CRITICAL findings; old API/web images are not accepted as current source
evidence until the full verifier rebuilds them. Added real Docker nginx/API
unauthenticated WebSocket/HTTP denial plus private guard UID/mode/capability gate;
not yet executed. Startup settings hide secret inputs on validation failure;
request logs use route templates, never arbitrary raw PII/credential-bearing paths.

Full verifier on source `8fffd09` FAILED at Docker build (2026-10-10T21:32:08Z):
Alpine community APKINDEX returned I/O error; no packages/security update bypassed.
Prior formatting/lint/types/build/288 API/39 web/native/contracts/security/16 browser
gates passed in that run, but the sprint is NOT PASS. Added bounded three-attempt
APK upgrade retry; final failure still exits nonzero, never force missing repos.
Review also found browser stats could include closed peers from the previous phase.
Reset the peer collection on each connect and bind relay proof to the selected
transport of current inbound video, not any nominated candidate. Re-run targeted
media and full stable-SHA gates before capturing/pushing. No fake relay proof accepted.

Guard restart review additionally found that a still-fresh predecessor heartbeat
could advertise readiness during initial reconciliation. Operator-only journal
initialization now invalidates readiness atomically without deleting pending rows;
new admissions deny until actual reconciliation/control health succeed. Added
explicit restart-readiness preservation/denial/recovery unit. No API endpoint can
initialize/reset the private journal. Fresh full regression is mandatory.

The isolated Docker retry completed the mandatory APK upgrade (patched zlib/
tzdata), but its uv-hosted diagnostic wrapper then failed encoding Docker/pip's
Unicode progress into Windows cp1252. No build PASS claimed. Task output streams
now explicitly use UTF-8 when reconfigurable, preserving Unicode output and command
evidence rather than dying mid-command. Retry, rebuild, scan and full gate required.

## Primary source checks

Latest diagnostic after the lightweight smoke repair: actual all-service Docker
startup healthy; nginx/API denied all eight unauthenticated/foreign-origin
HTTP/WS accesses and private guard freshness/UID/mode/capability assertions passed.
Real Keycloak desktop/mobile PKCE/session/CSRF/logout/revocation tests 2/2 passed;
only the newly created synthetic identity fixture was removed. API was recreated
with nginx kept running; synthetic Redis contract/unauthenticated proxy measurement
50 requests at concurrency 5 had zero failures (87.00/195.21 ms P50/P95). These
are diagnostics, not a full stable-SHA verifier, capacity test or acceptance.

After the quoted nginx rebuild, an actual diagnostic all-service Compose startup
passed every health check. Docker proxy smoke passed its eight HTTP/WS denials but
timed out on its own permission probe, which still imported the heavyweight guard
module. Switch only that probe to the shared lightweight journal health function;
retain exact UID 10001, 0600/0700 modes, zero effective capabilities, strict freshness,
15 s bound and all access assertions. Full smoke is not yet PASS; rerun and bind
the final complete verifier to a fresh source revision. No 07 push yet.

Full verifier `5ec6fbd` passed 305 API/39 web, ALL 94 real PG tests, and Docker
guard/Keycloak/API health, but FAILED on web health. An actual isolated image
`nginx -t` identified `unknown directive "36}/rtc$"`: the regex quantifier's braces
were not quoted and were parsed as configuration delimiters. Quote the exact
grant-only signaling location and make nginx syntax validation mandatory during
web image build. No URI/auth/origin restriction removed, startup health bypassed,
or failed revision captured. Rebuild/check real proxy, rerun full stable-source
gates and scans before acceptance. Nothing 07 pushed.

Full verifier `e26d535` passed 293 API units, 39 web units, 94/94 real PG tests
including the strict Windows cleanup and actual SFU browser, then FAILED at Docker
guard readiness. Direct diagnosis: process running, zero restarts/OOM, correct
UID 10001/private 0700 directory and fresh journal heartbeat; Docker health history
shows repeated two-second probe timeouts. The probe imported the full guard/HTTP/
ASGI dependency graph inside a 0.5-CPU container. Replace it with a stdlib-only,
read-only bounded SQLite probe sharing the unchanged four-second heartbeat predicate
with admission. Missing/stale/future/nonfinite/corrupt states still fail closed;
no health timeout/freshness allowance increased. Verify actual Docker health plus
the full stable-source gates again. No Sprint 07 PASS or push yet.

Actual rebuilt Docker guard diagnostic subsequently reached healthy, zero OOM/
restarts, with its successful lightweight probe taking 0.54 s. Add a bounded 45 s
cold-start failure-count grace at 0.5 CPU: this never reports healthy or admits
traffic; API still depends on a successful fresh-heartbeat probe. Shared predicate
also denies null/text/nonfinite heartbeat corruption without unhandled conversion.
Initial probe-unit subprocess lint diagnostics were replaced by direct entrypoint
and source-import contracts; no scanner exemptions added. An isolated build initially
omitted dependent identity/app Compose profiles; rerunning the full profile list
completed the build. Final stable-source full verification remains mandatory.

The next full run on `0b9effd` rebuilt every runtime image, then again finished
93/94 PG tests with a temporary Windows SHM deletion error, this time after all
other-student denial assertions succeeded. The prior connection-finally repair is
retained, but was not sufficient to eliminate this fixture shutdown race. The
remaining SHM permits exclusive access after the test process exits. Add a strictly
bounded five-second retry after the guard's confirmed process exit, only for
PermissionError; require the exact generated private fixture directory to be gone.
Unit faults cover transient success, permanent failure still raising, and refusal
of a non-fixture target. Never ignore cleanup errors, change permissions or rotate
runtime journals. Full stable-SHA gates must run again. The cold SFU build's large
elapsed timestamp spans an observed host-time gap, not a performance measurement.

Full verifier on `db26fa1` FAILED at 2026-10-10T21:59:56Z: 93/94 PostgreSQL
tests passed; the independent expiry assertions succeeded, but its temporary
Windows WAL/SHM cleanup failed with access denied. Connection review found that
SQLite initialization (`PRAGMA synchronous=FULL`) occurred before the handle's
`finally`: a pre-yield SQLite error could leak its connection/file mappings even
though admission correctly failed closed. Moved initialization inside guaranteed
close and added a unit fault proving handle release before yielding. No cleanup
errors ignored, assertions weakened, or existing verifier result accepted. Fresh
stable-source full regression and Docker/security gates remain mandatory.

- LiveKit ports: https://docs.livekit.io/transport/self-hosting/ports-firewall/
- Grants/revocation caveat: https://docs.livekit.io/frontends/reference/tokens-grants/
- SFU Bearer authentication: https://github.com/livekit/livekit/blob/master/pkg/service/auth.go
- SDK signaling: https://github.com/livekit/client-sdk-js/blob/main/src/api/SignalClient.ts
- Current SFU release observed v1.13.9; pin digest/license and scan before selection:
  https://github.com/livekit/livekit/releases/latest

No Sprint 07 tests or functionality are claimed passed at design stage.

## Interim diagnostics (not sprint PASS)

The patched SFU source build completed and its Trivy scan reports zero HIGH/
CRITICAL findings. Diagnostic suites: 270 API units and 80 real PostgreSQL
integration tests passed; a fresh 81-case regression now includes the actual
SFU browser gate (not yet accepted). Initial schema-name collision and exact
route-list/type failures were repaired, not suppressed. SDK 2.22.4 transport
adaptation is SHA-256 pinned and has two passing native build-contract tests.

Recovery design addendum before implementation: an independently running media
guard owns a private, durable SQLite connection-cleanup journal shared only with
the API. It contains opaque room/grant UUIDs and bounded timestamps, never tokens,
session IDs, student identifiers or media. Admission is atomic, capped globally
at 64 pending connections, and requires a fresh guard heartbeat. Register before
any SFU connection; terminal disconnect queues removal before attempting control.
The guard independently kicks expired/closed entries, retries control failures,
and reconciles every pending entry on guard restart before reporting ready. API
authority polling also requires guard readiness. Thus failure of either API or
guard does not depend solely on LiveKit's refreshed-token expiration. Original
grants last at most 30 seconds and cannot reuse a journaled terminal connection;
recovery needs a fresh grant/current authorization. No distributed API deployment
or production storage/network acceptance is claimed. This is a bounded cleanup
outbox, not a replacement for domain PostgreSQL/audit or later job workers.

Actual browser diagnostics failed (1 failed/80 passed full PG regression) because
Vite had transformed the SDK before checksum validation. Repaired by loading and
verifying the original locked SDK file before any Vite transform; hash checks
remain mandatory. Next actual-SFU diagnostic reached the signaling connection but
closed safely: source review confirms LiveKit initially emits binary protobuf,
and `use_json` query is not a supported initial-format override. Implement bounded
redaction using the official Apache-2.0 `livekit-protocol` 1.1.27 generated schemas,
not an ad-hoc binary parser or a forwarding bypass. No media success claimed yet.

Later targeted actual-browser test passed isolated synthetic video, both forced-
TURN selected relay candidates and active staff-role revocation/reconnect denial.
Canvas animation/visible test video repaired adaptive-stream fixture pauses;
terminal protocol Leave now prevents stale SDK reconnect loops after a kick.
Vitest native node:test discovery/worker startup failure repaired by separate
mandatory native-SDK gate and bounded two-worker Vitest execution; 38 web units
passed. 56 media API units, mypy, Bandit and pip-audit passed diagnostically.

One actual-SFU expiry diagnostic returned 404, not authentication failure: the
empty room did not exist and upstream protocol JWT verification allows one minute
clock skew. This must not be reported as an expiry PASS. Corrected tests separately
require strict original 30-second application expiry and actual SFU rejection of
a validly signed, explicitly old test token against an existing room. Independent
guard expiry/active removal, not SFU token expiry/refresh alone, enforces our current
access window. Source: LiveKit protocol `auth/verifier.go` (WithLeeway).
Actual network-control outage/durable journal reconciliation diagnostic passed.
Full regression/security/image/measurement gates still pending; nothing 07 pushed.

Candidate upstream LiveKit v1.13.9 image failed Trivy with four HIGH findings:
x/net v0.59.0 CVE-2026-78669 and Go 1.26.7 CVE-2026-78667/78669/97031.
Preparing a checksum-verified source build with pinned Go 1.26.9/x/net v0.60.0;
no exceptions/ignored findings. Re-scan, runtime and all full gates still pending.
Current-eligibility owning port, strict student/viewer/service contracts and
server-only JWT grant signer are initial implementation slices. Diagnostic 28
contract/boundary tests passed; no actual media/isolation/revocation/TURN evidence
yet. Initial formatting command had wrong project path from API directory; rerun
from root corrected it, no lint failures silenced. Nothing from Sprint 07 pushed.
