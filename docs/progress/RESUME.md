# Resume state

## Current verified baseline - 2026-10-11

The Part3A local health gate is PASS on recovery code revision `fbc64eb9204be1c8a4acf90510fa78c58780085a`. Original 01-07 software is VERIFIED COMPLETE for its documented local scope. API309/309 (305 existing +4 scanner regressions), web40/40 (39 existing +1 legacy transport regression), SDK2/2, route/auth browser16/16, PostgreSQL94/94 (zero failures/errors/skips), actual Directory/Exams/Attempts browser6each, real Keycloak2/2 and actual synthetic SFU browser1pass. Seven contracts/generated types, formatting/lint/types/build, dependency/secret/license gates pass. ESLint retains two historical warnings; no passing module was redesigned.

`python scripts/tasks.py smoke` and `python scripts/tasks.py test-images` both exited0. Nine image reports have nonempty scanned targets and zeroHIGH/CRITICAL; three IaC invocations cover five Dockerfiles with zeroHIGH/CRITICAL. Official vulnerability and Java OCI databases are SHA256 verified and dated2026-10-11. Failed earlier database transfers and incompatible Bandit results remain recorded as failed/invalid attempts. Real cookie signaling, source/room/role denials, original expiry, independent guard/restart and revocation passed. Proxy denied eight unauthorized/foreign-origin probes; private nonroot guard readiness passed; recreated API recovered behind running nginx. Synthetic50-request Redis/proxy measurement: zero failures, p50=14.06ms/p95=34.42ms; this is not production capacity.

Default ICE and forced-relay measurements both selected TURN relay; direct ICE and 30-stream capacity remain UNVERIFIED and do not become PASS. Human native camera/mic/screen permission matrix remains BLOCKED for Sprint08, institution/privacy/real-data approvals remain external, and no models/data/training exist. These limitations were already outside accepted baseline media scope. Sprint08 may now be reconstructed under existing local authorization, then independently verified; later sprints remain NOT STARTED.

Raw logs: artifacts/recovery/api-python312-unit.log/xml, web-repaired-tests.log, browser-baseline-tests.log, compatible-core-gates.log, actual-stack-smoke.log and image-security-complete.log; actual reports under artifacts/test-results. Fresh overwritten screenshot bytes were copied to artifacts/recovery/visuals, then ONLY test-overwritten historical PNGs restored to exact HEAD bytes. Historical sprint acceptance ledgers are preserved. [Recovery evidence](evidence/RECOVERY_HEALTH.json) records hashes and separate outcomes. GitHub Actions remains disabled; no remote write/deployment occurred.

Earlier sections below are chronological audit snapshots, superseded by this current checkpoint.

Current branch: codex/recovery-health-audit. Continue Sprint08 reconstruction; no old push instruction grants a remote write under the new authority.


## Historical authoritative checkpoint — Sprint 07 PASS

Full verifier exited 0 at 2026-10-11T14:40:26.627203Z on unchanged
`039aae1a5fd1e7335743f50209b43e5249f62ac1`. Captured matching evidence BEFORE
HEAD changes: `docs/progress/evidence/SPRINT_07.json`, 54 successful commands with
hashes/image IDs/immutable ignored archives. API 305, web 39, native SDK two, PG
94 (zero skipped), seven contracts, route/auth 16, real Keycloak two and actual
Directory/Exams/Attempts browser six each plus actual SFU browser one passed.
0001–0008 up/down/up; nine images/three IaC zero HIGH/CRITICAL; security/license
gates passed. Fresh affected desktop/mobile visuals reviewed. Physical capture UI,
recording, inference and answers absent; all weights absent, NOT_ANALYZED.

Next: checkpoint accepted docs/evidence/visuals, non-force push to private FYP main
and codex/sprint-07-media, verify exact remote SHA; then design/start Sprint 08.
Actions remain disabled. No source edits or scope expansion authorize real data,
cloud spend or production. Manual native browser permission matrix will need human
observations using only blank/test-card camera, silence and synthetic screen.

## Historical resume notes (superseded by the checkpoint above)

Sprints 01–06 PASS. Sprint 06 full verifier exited 0 at
2026-10-10T17:52:19.989375Z on unchanged implementation revision
`672d9d42136a3add47bcb00cd62695eba46884f2`. Evidence captured before HEAD changes:
`docs/progress/evidence/SPRINT_06.json`, 48 successful commands/hashes/image IDs,
immutable ignored local archives. API units 221, web 29, PG 69, actual
Attempts/Directory/Exams browser 6 each, route/auth 16 and real Keycloak 2 passed.
Migration 0001–0007 up/down/up; seven images/three IaC scans zero critical/high.
Desktop/mobile visuals reviewed. Earlier diagnostic failures retained in sprint
record, not accepted as PASS. No media, recording, inference or answer persistence yet.

Sprint 06 evidence checkpoint `6e57f9f4fb7b78085bda4a4ed7772af4150b5967` pushed;
`git ls-remote` verified that exact SHA on main and codex/sprint-06-attempts in private
`https://github.com/Yousif-hash020/FYP`. Sprint 07 IN_PROGRESS on
`codex/sprint-07-media`; design `docs/progress/SPRINT_07.md` written before code.
Next: finish candidate verification and bind the full Sprint 07 verifier to a
clean committed source checkpoint. User explicitly requested
new repo FYP and completed-sprint pushes. Exact GitHub owner authenticated through
existing GCM; tokens never printed or written. Origin configured. Actions disabled
before first push to avoid hosted CI/cloud consumption; mandatory local gates remain.
No force pushes or uploads of ignored secrets/artifacts/weights/private data.

Sprint 07 implementation candidate exists: patched private LiveKit/SFU/TURN,
media migration 0008 and current-owning-domain eligibility ports; cookie/CSRF
grant API and Origin-checked signaling; server-only private JWT, pinned SDK query
removal, official JSON/protobuf refresh redaction; independent durable removal
guard with original 30-second expiry/restart reconciliation. No physical capture
UI, recording or inference. Recorder/AI service capabilities remain disabled.
Latest targeted PG 24 passed/69 deselected (171.66 s), actual two-student browser
passed (17.0 s) including forced relay, isolation, scoped-role revocation and no
URL bearer; actual SFU rejects viewer publishing/unapproved screen and old/invalid
JWT; guard expiry without API watcher and refused-control recovery passed.
Default ICE ALSO selected relay on this Docker/NAT host; no direct-ICE proof.
Measured actual decoded frames/bytes/RTT/connect time and Docker resource snapshots
in ignored media-measurement/media-resource-measurement JSON, pending hashed capture.
Latest full API 288/288, 39 web, two native SDK, mypy 86 source files and current
format/lint/security gates passed diagnostically. New no-capture-policy PG test
and real Docker nginx/API/guard-permission smoke remain unverified until full run.

Intermittent browser failure resolved by official-source confirmation that SFU
num_tracks is NODE-WIDE incoming + outgoing, not per-participant. Bounded 32-track
dev budget replaces four (already reached by two publishers/two viewers); all
CPU/RAM/network/connection/source limits remain. Failed-upgrade GET probe returns
authenticated 403, preventing SDK's unsupported-version 404 fallback loop. Socket
failures journal cleanup before close, including room creation before upgrade.
Latest full media diagnostic passed before final minor safety/unit/policy additions.
Nine candidate images/three IaC scans passed zero HIGH/CRITICAL; full verifier MUST
rebuild API/web for current source and rescan before acceptance.
No security waiver. Source checkpoint, full stable-SHA regression/Docker guard/
IdP/proxy/security/image gates, evidence hash capture and visuals still pending.
Sprint 07 NOT PASS / NOT PUSHED. Do not begin Sprint 08 before acceptance.

Full attempt `8fffd09b3753690ff701675107457c1e93ac44b5` FAILED at Docker build:
Alpine repository I/O failure. Preserve that failed record, never capture it as
PASS. Bounded mandatory APK retries added (no forced missing repository); isolated
build did upgrade zlib/tzdata, but its uv diagnostic wrapper hit Windows cp1252
Unicode output failure. Tasks now configure parent and child Python UTF-8 output;
explicit arrow-output diagnostic passed. Docker image did finish asynchronously,
but that interrupted wrapper is NOT accepted build evidence; full rebuild required.
Review tightened actual TURN proof: clear old peers each connect and use CURRENT
inbound video transport's selected candidate pair, not any historical candidate.
Latest modified-worktree media diagnostic 25 passed/69 deselected (294.08 s),
including no-capture-policy denial and current decoded-stream forced relay (12.9 s).
Guard operator initialization also resets readiness to zero atomically while
preserving pending journal rows; new restart unit pending full current run.
Next: commit these repairs on a NEW source SHA, run complete verifier 07, repair
any failure and re-run stable-source gates; capture evidence BEFORE changing HEAD;
review fresh desktop/mobile visuals, mark PASS, checkpoint/push main+07 only then.

Full verifier `db26fa1` subsequently FAILED: 93/94 real PG tests passed but the
independent expiry fixture could not clean up Windows SQLite SHM. Review found
pre-yield PRAGMA errors were outside guaranteed handle closure. Initialization now
closes on that failure too, with a passing explicit unit fault regression. Do not
capture db26fa1 as PASS. Next commit the repair, rerun the complete verifier on the
new stable source SHA, and capture only if every required gate passes. No cleanup
error suppression or skip. Docker stack stopped without deleting named volumes.

Repair source `0b9effd6761a4e7c23d429b36ec8cb93964634b8` is committed. Full
`python scripts/tasks.py verify-sprint --sprint 07` is now running on that unchanged
revision: 290 API units, 39 web units, two native SDK checks, types/build/contracts,
dependency/secret/license gates and 16 browser regressions passed so far. Docker
started a cold checksum/digest-pinned rebuild; full PG/runtime/image gates still
pending. Do not edit implementation or commit HEAD during this run. Read the
current verifier/command artifacts before accepting, and capture before HEAD changes.

That full run also FAILED after the cold build: 93/94 PG assertions passed, but
another fixture's Windows SHM deletion failed. Added a five-second/50-attempt,
permission-error-only private fixture cleanup retry after confirmed guard exit.
Permanent failure still raises; target path is validated and actual removal is
required. Ten focused guard/cleanup units and mypy 88 files passed. No source 07
revision has a successful full verifier yet; commit this repair and rerun all gates.

Full `e26d535` passed 293 API/39 web and ALL 94 real PG cases, including strict
Windows cleanup, but FAILED at Docker media-guard health. Guard itself had a fresh
heartbeat/private 0700 directory/UID 10001/no OOM/no restart; health history showed
two-second probe timeouts from importing heavy HTTP/ASGI dependencies at 0.5 CPU.
Stdlib-only read-only probe now shares strict four-second finite/numeric freshness
with admission. Actual rebuilt Docker guard became healthy (successful probe
0.54 s). Added 45 s cold-start failure-count grace only, never early readiness.
New unit contracts and full verification of final source still required before PASS.
Nothing 07 pushed; main stays accepted Sprint 06. Commit repairs and rerun all gates.

Latest committed repair `5ec6fbd5998ab8c681e8aa31b3c612c47adbda08`: full
`python scripts/tasks.py verify-sprint --sprint 07` is RUNNING on unchanged source.
Focused media 83/83 and mypy 90 files passed before that run; actual diagnostic
Docker guard was healthy under the unchanged freshness/CPU/RAM limits. Freeze code
and HEAD until the verifier finishes; capture before changing HEAD only on full
PASS. Then update acceptance/visual/security records, checkpoint and push main+07.

Latest full `5ec6fbd` also FAILED: 305 API/39 web and 94 PG passed; Docker guard,
identity and API became healthy, but nginx web did not start. Isolated `nginx -t`
confirmed unquoted regex braces in the exact media location were treated as config
delimiters (`unknown directive 36}/rtc$`). Location is now quoted; web image build
must run `nginx -t`. Rebuild the actual image/proxy and rerun the complete verifier
on a newly committed source SHA. Never capture 5ec6fbd as PASS; no 07 push yet.

Quoted nginx image built successfully with mandatory actual `nginx -t`; source
checkpoint `42441c3`. Actual all-service diagnostic startup was healthy. Proxy
smoke passed eight access denials, then its permission subprocess timed out from
the same heavy guard import. It now uses shared lightweight journal health, keeping
all UID/mode/capability/freshness assertions and the original 15 s deadline. Rerun
actual smoke, commit this final repair and run the full verifier on its stable SHA.

Latest actual diagnostic passed full Docker startup, eight nginx/API media denials,
strict private guard probe, real Keycloak browser 2/2, recreated-API/proxy recovery
and synthetic Redis/proxy 50-request measurement (zero failures). No scan/full-run
acceptance inferred. Commit the smoke repair, run complete verifier 07 on new stable
source, capture only PASS before HEAD changes, review visuals and checkpoint/push.

Current stable source `039aae1a5fd1e7335743f50209b43e5249f62ac1`: full
`python scripts/tasks.py verify-sprint --sprint 07` is RUNNING after all diagnostic
Docker/identity/proxy repairs. Source and HEAD must remain frozen. Previous full
verifier artifacts are failed historical attempts until this run finishes; only
capture matching full PASS, before HEAD changes. No Sprint 08 advancement or 07 push
until all regression/runtime/security/image/evidence/visual gates pass.

```powershell
git status --short --branch
Get-Content docs/progress/sprint-status.json
Get-Content docs/progress/SPRINT_06.md
```

Docker available; local PostgreSQL and synthetic SFU running. Volumes preserved.
Local .env disposable
secrets ignored. Trivy local tool/cache ignored. Laptop 16 GB/no GPU; only synthetic
data authorized. No trained weights downloaded/imported/trained; all models missing.
University IdP/SIS/LMS, privacy/monitoring/accessibility approval, permitted model
licenses/datasets/quality/fairness evaluation, independent security acceptance,
authorized hardware/network/30-stream measurements, encrypted backup acceptance and
explicit production authorization remain absent. Software proceeds within scope;
production NOT_AUTHORIZED, CAPACITY_30_UNVERIFIED. Save exact unfinished gate and
restart commands on interruption; never imply work continues when agent is idle.
