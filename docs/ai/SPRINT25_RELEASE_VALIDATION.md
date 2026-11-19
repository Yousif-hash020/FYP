# Sprint 25 release validation

Updated 2026-10-29 Pakistan time (2026-10-28 UTC evidence suffixes). Authority:
[latest user instruction](SPRINT25_RELEASE_USER_PROMPT.md). **Sprint 25 remains
ACTIVE; production release and model qualification are not accepted.**

The remaining simulated-recorder gap is closed for the repository's existing
architecture: an actual private Chromium MediaRecorder subscribes to LiveKit,
produces WebM, and writes authenticated encrypted evidence to actual private
SeaweedFS S3 storage. The API's genuine HMAC-authenticated private dispatcher is
used. There is no recorder acceptance double in these new acceptance cases.

This architecture does **not** run the separate LiveKit Egress product. No Egress
adapter/service/image is configured or cached in the inspected stack. The latest
instruction's literal Egress execution criterion remains **NOT IMPLEMENTED / NOT
RUN**, rather than being renamed as passed. MinIO is not configured in this
checkout's tested storage path and was not tested. S3 compatibility alone is not
proof of either MinIO or Egress acceptance.

## Real-service results

`artifacts/test-results/sprint25-real-recorder-v7.xml` contains **4/4 passing
scenarios in one run**. Each starts fresh private recorder/browser/storage
resources and seeds a new synthetic tenant/exam/attempt in an existing migrated
test database. The application database is not used for these fixtures.

| Scenario | Actual checks |
|---|---|
| Completion | Authorized start; real camera and excluded screen publications; automatic camera-only worker; protected SQL observations; encrypted WebM; signed manifest and SHA-256; assigned reviewer browser playback and range reads; student/foreign/staff/no-session playback rejection; assignment revocation; both worker participants removed |
| Stop | Authoritative current recording revision; authorized Stop; recorder and camera-worker release; no late segment or observation admitted; terminal FAILED with `STOPPED_BY_AUTHORIZED_STAFF` because the one buffered segment had not committed |
| Session revocation | Delete the original initiating server session; both workers stop; late publication denied; zero evidence segments and terminal FAILED |
| Disconnect and reconnect | Real SFU RemoveParticipant disconnects the camera worker; old recording is stopped; a fresh authorized recording creates different worker/session bindings; the old binding cannot publish; new recording completes and plays in the reviewer browser |

All cases reject unauthorized/foreign-tenant recording commands, verify current
attempt/room/source ownership, avoid duplicate jobs on replay, and use a genuine
refused TCP endpoint followed by successful retry to test recorder availability
recovery. SFU participant absence and durable removal acknowledgement are checked,
not inferred from local task completion. No admission deadline was increased.

`sprint25-real-recorder-v6.xml` adds **one passing completion/replay repeat after
actual SFU container recreation**. Before/after container IDs differ, the cached
image ID is unchanged, and the loopback SFU readiness check passes. Only LiveKit
was targeted with `--no-deps --no-build --pull never --force-recreate`; PostgreSQL,
its volumes and identity services were preserved. The earlier 10/10 native
recreation cycles and 12 browser lifecycle cases retain their own evidence.

The two completion paths in v7 and the recreation repeat in v6 each load the
actual invigilator observation component and reviewer Evidence page through Vite
against the assembled API. The reviewer browser decodes 320x240 video, with
measured red pixel `[254,1,0,255]` and decoded frame count greater than zero; the
screen publication is blue and excluded. The report records the recording,
attempt, exam and tenant association and each file's own hash. Screenshots and
logs are retained with the machine-readable evidence. The observation component
is rendered by the existing integration page; no claim of an entire physical
capture/OIDC login workflow in this same case is made.

Measured command-to-two-observation latency in v7 was 1.875 to 2.328 seconds. Scenario
wall times were 10.093 to 40.109 seconds, including private storage/browser startup.
The post-recreation scenario took 35.516 seconds and delivered two observations
in 2.890 seconds; SFU recreation/readiness took 19.766 seconds. These small local
synthetic measurements are not a capacity/SLA benchmark.

## AI and full workflow limits

Synthetic video is transported and decoded by the real worker. Its normal
`UnifiedInferenceService()` initializes without a detector and stores honest
`NOT_ANALYZED` observations. The invigilator sees Unknown, not fabricated phone,
person or directional detections. Browser metadata cannot create AI events, and
unqualified positive publication remains denied. No new inference, training,
model/data download, promotion or release enablement occurred.

| Module | Qualification decision |
|---|---|
| Phone | Existing artifact hash reverified. Development precision **38.2353%**, recall **40.6250%**, F1 **39.3939%**, TP/FP/FN 26/42/38. Below 80%; the 62-image cohort was previously reused and is not independent acceptance data. Fresh holdout rights and upstream training overlap remain unresolved. |
| Person | Existing artifact hash reverified; earlier real GPU/CPU execution is functional evidence. Independent precision/recall/F1 remain **unmeasured**. Of 256 acquired images, 72 are quarantined and 184 only provisionally plausible; source rights, exhaustive count/box labels, identity leakage and webcam-domain holdout are not cleared. |
| Head pose / gaze | Existing landmark hash reverified. **16/16 labeled mathematical geometry checks pass**, covering rotations, pupil directions, closed/ambiguous eyes and uncalibrated Unknown. These bypass face/landmark prediction. Human directional accuracy, calibration stability, occlusion/glasses and independent class metrics remain **unmeasured**. Heuristics are not object detectors. |

`ml/reports/sprint25-model-qualification-audit-20261028.json` reconciles the actual
artifact hashes, saved phone confusion counts, dataset limitations and disabled
configuration. It is an evidence audit, not a new inference evaluation. Eight
sealed test-image pixels remain unopened. Experimental activation still requires
independent F1 >=0.80 and the rights/leakage/runtime gates; the desired final
precision, recall and F1 remain >=0.90. All models and automatic dispatch remain
disabled in ordinary startup. Correcting a stale RTC status description in
`monitoring-experimental-v1.json` does not enable its adapter.

The synthetic examination path now verifies exam start through owning APIs,
native video publication, authorized worker processing, SQL storage, invigilator
delivery, associated real evidence playback and cleanup. The qualified-AI
examination/temporal-event/human-review acceptance path remains **BLOCKED**. The
adapter requires a fresh authorized recording after disconnect; it is not a
durable distributed queue and does not resume stale jobs after restart.

## Regression, skip and failure history

New final runs: **682 API passed / 1 skipped**, **113 frontend passed**, **34
monitoring/worker passed**, whole API Ruff zero findings, **360 files** formatted,
strict Mypy **333 files**, including all integration tests, passed. Earlier source-bound real PostgreSQL/media,
Keycloak browser, TURN, capture and security results remain recorded separately;
they are not presented as newly rerun by this increment. No application backend
or frontend production behavior was changed by the new integration harness.

The Windows skip is the symbolic-link traversal security case: native symlink
creation returns Windows error 1314 for this account. The **same pytest case
passes on Linux** using the cached API image, current source and existing pure
Python pytest tooling mounted read-only. The container runs with no network,
read-only root and dropped capabilities. No packages were downloaded and no
Windows privilege/Developer Mode setting was changed. This does not relabel the
Windows skip as a Windows pass.

Failed harness runs remain retained: v2 had 1 failure/2 passes because it clicked
before access bootstrap rendered the page; v3 added the readiness wait and the
completion case passed. V4 had 2 failures/2 passes because the new observation UI
assertion expected the raw `NOT_ANALYZED` enum, while the intended UI says
“Unknown · analysis unavailable.” The assertion was corrected to the actual
product contract; v5 passed the complete matrix. After final type annotations and
JSON-envelope assertions, v7 passed all four cases against the final harness source. No permission check was removed
and no application behavior was changed to satisfy those fixture assertions.

Current privacy/security/institutional deployment approval, final package and
capacity acceptance remain open. A code/evidence snapshot is not a deployable or
approved release package. The new source/evidence manifest preserves v1–v3 and
the original pre-0026 database backup. Read-only re-verification confirms schema
0026, unchanged application row counts and unchanged backup SHA-256.

## Reproduction

Use the existing isolated monitoring Python and already migrated synthetic test
database. This driver refuses ordinary database names and revisions other than
0026. It does not create, migrate, downgrade or drop a database. Give every run a
new identifier; it refuses to overwrite existing log/XML evidence.

```powershell
.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe scripts/recording_release_validation.py --database np_authz_test_f56b57ae7bf14b9ab55516c4f1cb820f --run-id new-check
# Optional: recreate only the existing local SFU before a completion check.
.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe scripts/recording_release_validation.py --database np_authz_test_f56b57ae7bf14b9ab55516c4f1cb820f --run-id new-recreation --ending complete --recreate-sfu
$env:PYTHONPATH='ml;apps/api/src'
.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe -m monitoring.directional_probe
.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe -m monitoring.release_audit
```

The recorder bundle and cached reviewed storage image must already exist. The
fixture removes only its own random ephemeral storage container/browser and
private temporary files. It does not alter the ordinary host's opt-in settings.

Authoritative structured decision: [Sprint 25 evidence](../progress/evidence/SPRINT_25.json).
