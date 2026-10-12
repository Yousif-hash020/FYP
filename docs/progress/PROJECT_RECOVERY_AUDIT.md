# Project recovery audit

## Latest software checkpoint - 2026-10-12

Sprint08 is SOFTWARE_VERIFIED on `f44c50025a1607c5ead9913ddb14b00912434e1b`: full automated verifier PASS,309 API/82 frontend/95 PostgreSQL tests, real identity/media/browser checks and nine image/security scans. [Sprint08 record](SPRINT_08.md) and [source-bound evidence](evidence/SPRINT_08.json) preserve raw outcomes independently from the baseline below. Twelve earlier human matrix cases retain passing evidence; the remaining seven human cases stay unobserved. The later user directive replaces manual sign-off with autonomous positive/negative tests; the controlled-native-API matrix and fresh full verification are pending, with no further manual input required. C02 used a saved browser Block. Sprint08 acceptance is false and09-25 remain NOT STARTED/gated. QA follow-up16a7c5d passed real media regression and synthetic rendering checks; launchera7f22b5 records actual browser provenance. Production source remains unchanged from the verified revision.

## Baseline re-verification - 2026-10-11

The Part3A local health gate is PASS on recovery code revision `fbc64eb9204be1c8a4acf90510fa78c58780085a`. Original 01-07 software is VERIFIED COMPLETE for its documented local scope. API309/309 (305 existing +4 scanner regressions), web40/40 (39 existing +1 legacy transport regression), SDK2/2, route/auth browser16/16, PostgreSQL94/94 (zero failures/errors/skips), actual Directory/Exams/Attempts browser6each, real Keycloak2/2 and actual synthetic SFU browser1pass. Seven contracts/generated types, formatting/lint/types/build, dependency/secret/license gates pass. ESLint retains two historical warnings; no passing module was redesigned.

`python scripts/tasks.py smoke` and `python scripts/tasks.py test-images` both exited0. Nine image reports have nonempty scanned targets and zeroHIGH/CRITICAL; three IaC invocations cover five Dockerfiles with zeroHIGH/CRITICAL. Official vulnerability and Java OCI databases are SHA256 verified and dated2026-10-11. Failed earlier database transfers and incompatible Bandit results remain recorded as failed/invalid attempts. Real cookie signaling, source/room/role denials, original expiry, independent guard/restart and revocation passed. Proxy denied eight unauthorized/foreign-origin probes; private nonroot guard readiness passed; recreated API recovered behind running nginx. Synthetic50-request Redis/proxy measurement: zero failures, p50=14.06ms/p95=34.42ms; this is not production capacity.

Default ICE and forced-relay measurements both selected TURN relay; direct ICE and 30-stream capacity remain UNVERIFIED and do not become PASS. Human native camera/mic/screen permission matrix remains BLOCKED for Sprint08, institution/privacy/real-data approvals remain external, and no models/data/training exist. These limitations were already outside accepted baseline media scope. Sprint08 was subsequently reconstructed and software-verified at the2026-10-12 checkpoint; native acceptance remains blocked and later sprints remain NOT STARTED.

Raw logs: artifacts/recovery/api-python312-unit.log/xml, web-repaired-tests.log, browser-baseline-tests.log, actual-stack-smoke.log and image-security-complete.log; actual reports under artifacts/test-results. Fresh overwritten screenshot bytes were copied to artifacts/recovery/visuals, then ONLY test-overwritten historical PNGs restored to exact HEAD bytes. Historical sprint acceptance ledgers are preserved. [Recovery evidence](evidence/RECOVERY_HEALTH.json) records hashes and separate outcomes. GitHub Actions remains disabled; no remote write/deployment occurred.

Earlier sections below are chronological audit snapshots, superseded by this current checkpoint.

2026-10-11, workspace `C:\Users\Hamza\Desktop\FYP`. Origin: `https://github.com/Yousif-hash020/FYP.git`. Initial branch `main`, HEAD `a36937a2e05f185e8017da862a1e3794be53b066`, matches fetched `origin/main`. Development branch: `codex/recovery-health-audit`. No remote writes, push or Actions change performed.

Initial working tree: ` D MASTER_CODEX_PROMPT.md`. This is user work and stays deleted. No other modified/untracked Sprint 08 implementation was found. Local branches, remote Sprint 06/07 branches, reflog, stash and worktree inspection found no recoverable Sprint 08 implementation. Historical machine paths are not this checkout. A non-Git sibling directory is not evidence of a recovered implementation.

The latest user attachment, `07a507d8-ea81-4833-8d72-1517ac58eb1b/Pasted text.txt`, supplies the complete 25-sprint authority. Its exact bytes are preserved at [canonical handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md); no previous master prompt governs further work.

## Recovery result

Sprints 01–07 have committed implementations and historical acceptance. Fresh acceptance is pending dependency-bound checks; see [health matrix](COMPLETED_SPRINTS_HEALTH_AUDIT.md). Sprint 08 is NOT STARTED in this checkout, despite the earlier machine's report of local progress. No historical 30 capture tests or reported desktop/mobile tests can be claimed here. Sprints 09–25 have no accepted implementation in this checkout. Preserved legacy live monitoring/alerts/report screens are not implementations of their new contracts.

## Narrow next implementation

1. Install only frozen API/web tooling and test browser, leaving global Python packages and lockfiles unchanged.
2. Repair reproduced legacy Socket.IO access and obsolete verifier/README authority references; run affected checks.
3. Run baseline source/unit/contract/type/build/security/browser checks. Real integration requires the cold Docker stack; large download permission is separate under Part 12.
4. Reconstruct Sprint 08 camera/microphone/screen controls and local preview against existing authenticated media grants, same attempt/device generation and policy restrictions. Add bounded renewal/recovery and cleanup. Do not implement the later invigilator console or AI inference yet.
5. Record full regression and actual synthetic API/SFU tests. Human native permission prompts remain a separate acceptance subgate.

## Sprint 08 acceptance checklist

Explicit start/stop for each permitted source; camera/mic selection; preview without implicit publishing; visible capture and connection states; granted source restrictions; lease/session/policy/deadline enforcement; opaque cookie signaling; short-lived renewal; bounded reconnect; stop all tracks/timers on revocation, logout, unmount, expiry and screen-share ended; no query bearer or base64 backend media relay; desktop/mobile accessibility; unit negatives and real synthetic SFU integration; full security/regression and human native-browser permission matrix.

Camera/microphone permissions are currently denied at the document level by `apps/web/nginx.conf`. Sprint 08 must narrowly allow same-origin devices and the necessary local media preview CSP. API JSON headers do not authorize the HTML document. Do not broadly relax origins/CSP.

Human matrix: in an actual supported native browser, record camera/mic allow/deny/dismiss, later revoke, unavailable/busy device, camera/mic selection, share picker cancel, selected screen/window and stop-sharing, background/navigation/reload/logout and network loss. Provide browser/OS/date, observed cleanup and errors. Synthetic permissions cannot pass this matrix. Real student media and biometric collection are not authorized.

## Post-report progress

The user approved the concrete local cold-stack/security-database download estimate; no dataset/training/remote deployment is included. Frozen frontend dependencies installed (377applicable records, optional platform records excluded). Baseline39frontend tests/typecheck/build, lint with two existing warnings and two SDK tests pass. One additional legacy Socket.IO regression was reproduced and repaired with a passing targeted check. Backend install, Chromium and pinned Docker build verification continue; these are not PASS claims. See the latest completed-sprint health update for commands/logs.
