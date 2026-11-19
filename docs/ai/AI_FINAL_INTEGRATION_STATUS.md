# AI integration status — RTC recovered; Sprint 25 active

Latest release validation (2026-10-29 Pakistan time): **the existing real recorder
and protected evidence playback now pass** with automatic dispatch. Four complete,
Stop, session-revocation and fresh reconnect scenarios pass together; a fifth
execution repeats completion/playback after actual SFU container recreation.
Actual private SeaweedFS S3 contains encrypted WebM; the reviewer browser decodes
the expected camera video and the invigilator component displays stored Unknown
observations. The API/frontend/worker regression counts remain 682/113/34 passes.
The Windows symlink skip is retained; the same case passes on cached Linux.
[Current release decision and exact limitations](SPRINT25_RELEASE_VALIDATION.md).

The recorder uses Chromium MediaRecorder over LiveKit, **not LiveKit Egress**;
the latest prompt's Egress criterion is unimplemented/unverified. Phone P/R/F1
remain 38.24%/40.63%/39.39% on reused development data. Person and human directional
accuracy remain unmeasured; 16 synthetic geometry checks do not qualify them.
Models/default dispatch stay disabled. Full qualified-AI E2E, target deployment
and production approval remain blocked. Sprint 25 is ACTIVE.

The October 28 checkpoints below are retained as history; their earlier
mock-recorder limitation is superseded by the real-service results above.

Updated 2026-10-28. **Local RTC recreation is fixed and verified. Sprint 25 is not complete. All unvalidated models remain disabled.**

Duplicate loopback/Ethernet ICE candidates advertised the same Docker NAT endpoint. Disabling loopback gathering passed a controlled A/B comparison and **10/10 fresh native SFU recreation cycles**, without extending RTC negotiation deadlines. Windows host startup now generates private WSL-interface ICE/TURN mappings while retaining loopback signaling and the independent guard. [Root cause, changed files and commands](RTC_RELIABILITY.md).

The real browser run passed **12 lifecycle/pipeline cases**, covering fresh startup, camera/screen decoding, the private camera worker, protected PostgreSQL persistence/retrieval/dashboard delivery, three participants, revocation, student/invigilator reconnect, camera-only stop, room recreation, SFU restart, Compose recreation, backend restart and cleanup. Some cases combine assertions. [Structured results](../../ml/reports/sprint25-browser-lifecycle-20261028.json).

This used **synthetic video with unavailable analysis**. The actual dashboard component displayed stored `NOT_ANALYZED` observations and Unknown labels. It is not phone/person/head/gaze inference. The earlier browser fixture explicitly starts its private worker. A later increment now wires optional automatic dispatch from accepted camera-recording commands and verifies the assembled API/native RTC/PostgreSQL path. Private recorder acceptance is a test double; ordinary host startup keeps the adapter disabled. [Dispatch scope and configuration](OBSERVATION_DISPATCH.md).

| Gate | Verified result |
|---|---|
| PostgreSQL/media | 30 passed, including real native camera-to-database, tenant/role/source/JWT/revocation and immutable worker binding |
| API unit suite | 682 passed, 1 skipped: host lacks permission to create the symlink required by that negative test |
| Worker/monitoring unit suite | 34 passed, including the publication/revocation race; real 503 failures still fail the job |
| Real Keycloak browser | 2 passed: desktop/mobile login, CSRF denial, logout and revocation |
| Focused final hardening | 22 passed: health, capture evidence validation and privacy logging |
| Frontend | 113 unit passes; TypeScript and build pass; lint has zero errors and two existing hook warnings |
| Actual Live Monitoring UI | 1 browser case plus its real PostgreSQL/API wrapper passed |
| Default ICE / forced TURN | Real two-student/two-viewer gate passed, including selected TURN metadata, no-TURN negative control, isolated rooms and active staff revocation; reported `prflx` type remains recorded |
| Capture browser | Full single-run PASS: 8 scenarios / 10 video-only cases, automated permissions and controlled devices; physical hardware/native permission UI not attested |
| Source/dependency security | Bandit zero findings; patched Python/npm audits report no known vulnerabilities; secret scan passes; licenses inventoried, not legally certified |
| Existing database | Revision 0026; baseline counts and original backup hash unchanged; no destructive database operation |
| Static quality | Whole API Ruff/format pass across 358 files; strict Mypy passes 331 source/test files; earlier 420 lint findings and 82 type errors are resolved |

The capture deadline regression found stopped tracks with enabled-looking Start controls. Both now use the controller's server-clock eligibility check, and the deadline callback latches termination before notifying React to handle timer rounding. The native deadline scenario and its focused unit regression pass. Test fixtures select policy consent explicitly and verify successful logout/cookie removal independently of an optional login query parameter. [Sprint 25 evidence](../progress/evidence/SPRINT_25.json) records the final passing matrix and preserves earlier failed runs.

[Read-only preservation evidence](../../ml/reports/sprint25-database-preservation-20261028.json) verifies 0026 and the original backup. No restore rehearsal occurred. New synthetic verification databases were upgraded and retained with `--preserve`. Failed RTC/browser runs remain archived separately.

Remaining release blockers: independent detector rights/leakage/accuracy qualification; actual recorder and monitored-runtime deployment acceptance; qualified temporal/recorded-evidence/human-review acceptance; final institutional privacy/security/network/capacity and academic delivery review. Phone development F1 remains 39.39%, below fresh independent F1 ≥0.80 experimental acceptance and the desired ≥0.90 final precision/recall/F1. Original sealed test-image pixels remain unopened. No production release is authorized.

The historical checkpoint below is superseded for RTC and newly verified software checks.

Measured health continuation: SFU HTTP readiness and Redis PING replace placeholder results, using configured endpoints and two-second deadlines. Four real health cases and two assembled automatic-dispatch cases pass. Neither probe claims media negotiation, cluster capacity or model readiness. [Operational report](../../ml/reports/sprint25-operational-integration-20261028.json).

## Historical checkpoint before RTC recovery

Date: 2026-10-28. Sprint 25 remains active. No detector has met the user's fresh independent F1 >=0.80 experimental gate; desired final precision/recall/F1 remains >=0.90. No model was enabled or trained in this increment.

| Component | Current evidence |
|---|---|
| Imported phone | Prior GPU/CPU functional checks; development F1 39.39%, below gate |
| Existing person | Functional only; independent accuracy and rights review incomplete |
| Head/eye | Unvalidated diagnostics; no alerts |
| Private camera authority | Implemented with the real initiating session, current staff/attempt policy, student/viewer grants, recording permission and durable media connection checks |
| Protected observation writer | Server-owned immutable worker binding; public appends rejected; unavailable results only |
| Dashboard / temporal rules | Query protected camera streams; browser metadata cannot generate temporal AI signals |
| Native RTC | Initial private-interface transport passed (4 unavailable observations); initial RTC-to-PostgreSQL case passed (2 observations). Later container recreation timed out repeatedly; current native revision is NOT verified |
| Local database | Additive migration 0026 applied after a private backup; existing row counts preserved |
| Full application E2E | NOT PASSED; automatic job dispatch and qualified detections/evidence review remain unimplemented/unverified |

Current focused verification: 143 API checks passed before the final durable-source guard addition; 8 targeted media checks passed after it; 32 monitoring checks passed; 3 real PostgreSQL camera-authority scenarios passed (explicit SFU metadata test double); 1 real PostgreSQL temporal case passed, including rejection of browser detections. PostgreSQL migration upgrade/downgrade/upgrade passed. Frontend typecheck and 5 selected panel/monitoring tests passed. Contracts match; scoped Ruff passes. These are overlapping focused suites, not a new whole-project acceptance claim.

The initial native success and later failures are retained separately. Private-interface TCP reachability passed while native peer connection still failed. Loopback STUN send failures were observed, but the remaining Windows/Docker ICE cause is unresolved. No firewall rule, public endpoint or physical-LAN mapping was added. Temporary SFU containers were removed; existing compose services/data were preserved.

Private authority is assembled in application state when media, recording and observation dependencies exist. There is no public endpoint returning worker JWTs or permitting caller-selected worker identities. The monitoring runner can consume a private job, but automatic dispatch from the application is not wired. Its current publisher rejects all analyzed/positive outputs until a qualified model-publication policy is implemented; unavailable status is not proof of a negative finding. The guard evicts issued worker participants independently of JWT expiry.

Remaining work: obtain trustworthy fresh labels/rights and resolve upstream training overlap; qualify a detector; implement its publication admission without lowering the production registry gate; resolve reproducible native connectivity/process isolation; wire bounded job dispatch; verify real authenticated dashboard, temporal events, evidence association and human review. The eight original test-image pixels remain unopened. No production deployment, model promotion or automated misconduct verdict occurred.

Evidence: `ml/reports/integration-evidence-manifest-v2-20261028.json`, `protected-camera-database-v1-20261028.json`, `local-camera-worker-migration-20261028.json`, and the logs referenced in the manifest. [Commands](AI_INTEGRATION_COMMANDS.md).

Final scoped checks also passed: module-boundary test (1 case) and strict Mypy on the four camera authority/scope/control/signing files with silent dependency following. No whole-project typecheck claim is made.
