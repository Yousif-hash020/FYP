# Pre-development verification report

## Latest software checkpoint - 2026-10-12

Sprint08 is SOFTWARE_VERIFIED on `f44c50025a1607c5ead9913ddb14b00912434e1b`: full automated verifier PASS,309 API/82 frontend/95 PostgreSQL tests, real identity/media/browser checks and nine image/security scans. [Sprint08 record](SPRINT_08.md) and [source-bound evidence](evidence/SPRINT_08.json) preserve raw outcomes independently from the baseline below. Twelve earlier human matrix cases retain passing evidence; the remaining seven human cases stay unobserved. The later user directive replaces manual sign-off with autonomous positive/negative tests; the controlled-native-API matrix and fresh full verification are pending, with no further manual input required. C02 used a saved browser Block. Sprint08 acceptance is false and09-25 remain NOT STARTED/gated. QA follow-up16a7c5d passed real media regression and synthetic rendering checks; launchera7f22b5 records actual browser provenance. Production source remains unchanged from the verified revision.

## Baseline re-verification - 2026-10-11

The Part3A local health gate is PASS on recovery code revision `fbc64eb9204be1c8a4acf90510fa78c58780085a`. Original 01-07 software is VERIFIED COMPLETE for its documented local scope. API309/309 (305 existing +4 scanner regressions), web40/40 (39 existing +1 legacy transport regression), SDK2/2, route/auth browser16/16, PostgreSQL94/94 (zero failures/errors/skips), actual Directory/Exams/Attempts browser6each, real Keycloak2/2 and actual synthetic SFU browser1pass. Seven contracts/generated types, formatting/lint/types/build, dependency/secret/license gates pass. ESLint retains two historical warnings; no passing module was redesigned.

`python scripts/tasks.py smoke` and `python scripts/tasks.py test-images` both exited0. Nine image reports have nonempty scanned targets and zeroHIGH/CRITICAL; three IaC invocations cover five Dockerfiles with zeroHIGH/CRITICAL. Official vulnerability and Java OCI databases are SHA256 verified and dated2026-10-11. Failed earlier database transfers and incompatible Bandit results remain recorded as failed/invalid attempts. Real cookie signaling, source/room/role denials, original expiry, independent guard/restart and revocation passed. Proxy denied eight unauthorized/foreign-origin probes; private nonroot guard readiness passed; recreated API recovered behind running nginx. Synthetic50-request Redis/proxy measurement: zero failures, p50=14.06ms/p95=34.42ms; this is not production capacity.

Default ICE and forced-relay measurements both selected TURN relay; direct ICE and 30-stream capacity remain UNVERIFIED and do not become PASS. Human native camera/mic/screen permission matrix remains BLOCKED for Sprint08, institution/privacy/real-data approvals remain external, and no models/data/training exist. These limitations were already outside accepted baseline media scope. Sprint08 was subsequently reconstructed and software-verified at the2026-10-12 checkpoint; native acceptance remains blocked and later sprints remain NOT STARTED.

Raw logs: artifacts/recovery/api-python312-unit.log/xml, web-repaired-tests.log, browser-baseline-tests.log, actual-stack-smoke.log and image-security-complete.log; actual reports under artifacts/test-results. Fresh overwritten screenshot bytes were copied to artifacts/recovery/visuals, then ONLY test-overwritten historical PNGs restored to exact HEAD bytes. Historical sprint acceptance ledgers are preserved. [Recovery evidence](evidence/RECOVERY_HEALTH.json) records hashes and separate outcomes. GitHub Actions remains disabled; no remote write/deployment occurred.

Earlier sections below are chronological audit snapshots, superseded by this current checkpoint.

2026-10-11. Read-only discovery completed before dependency installation or accepted-source edits. [Authority](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Parts 3A and 12.

## Gate decision

Baseline inspection and available-tool checks PASS; full completed-sprint re-verification BLOCKED by missing isolated API environment, node_modules, browser binaries and cold container images. Historical PASS is retained separately. There is no fresh 305/39/94 claim and no production readiness claim. [Per-sprint evidence](COMPLETED_SPRINTS_HEALTH_AUDIT.md), [full package inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md), [all 25 sprints](SPRINT_RECONCILIATION_MATRIX.md).

The user authorized ordinary local installation, development branch, tests and documentation after this report. Proceed with small compatible pinned tooling and existing lockfiles. Large Docker/model/data downloads, long GPU work, remote writes and production require separate permission. No new dataset or model training belongs to Sprint 08.

## Hardware measured here

Windows 11 Home; Intel i5-10300H (4 cores/8 threads); physical RAM 34,188,738,560 bytes, approximately 31.84 GiB. Latest available OS memory approximately 18.16 GiB. `nvidia-smi`: GTX 1650 Ti, **4096 MiB dedicated VRAM**, driver 610.74; compute capability 7.5. CUDA 13.3 displayed by the driver is not proof of an installed toolkit. `nvcc` absent. Global Python 3.14.6 has CPU-only Torch 2.13.0 (`torch.version.cuda` None, CUDA unavailable); do not use it as a verified GPU environment.

C: free 124,329,459,712 bytes (~115.79 GiB); D: free 64,811,413,504 bytes (~60.36 GiB). Recheck before every substantial download/training run. Prefer C: for future bounded datasets outside Git; preserve free-space reserve and account for Docker disk growth. Use an isolated compatible Python/Torch/CUDA environment when Sprint 11 starts, verified with an actual CUDA allocation and small inference/training smoke test. Do not upgrade OS/driver or install CUDA just because the driver advertises a newer API.

## Proven concerns and external gates

Legacy Socket.IO bypasses the disabled Axios path; verify and repair narrowly. The verifier and README still reference the superseded, user-deleted master. No other accepted source defect has been reproduced. No broad upgrade/refactor justified.

Docker Engine 29.8.2 / Compose 5.5.1 now respond but have no images or containers. Cold image builds and vulnerability databases require a download estimate and large-download approval. GitHub Actions is disabled by current read-only API evidence. Actual institution IdP/SIS/LMS credentials, privacy review, dataset licenses/access and deployment approval are unavailable; synthetic local checks cannot replace them. Native human camera/mic/screen permission evidence is unavailable.

## Next action

Install uv 0.12.20 and frozen project dependencies into an isolated environment, run the gates that do not require Docker, document outputs, then address baseline blockers before Sprint 08. Keep a separate recovery log; never overwrite historical evidence JSON or convert BLOCKED to PASS.

## Post-report progress

The user approved the concrete local cold-stack/security-database download estimate; no dataset/training/remote deployment is included. Frozen frontend dependencies installed (377applicable records, optional platform records excluded). Baseline39frontend tests/typecheck/build, lint with two existing warnings and two SDK tests pass. One additional legacy Socket.IO regression was reproduced and repaired with a passing targeted check. Backend install, Chromium and pinned Docker build verification continue; these are not PASS claims. See the latest completed-sprint health update for commands/logs.
