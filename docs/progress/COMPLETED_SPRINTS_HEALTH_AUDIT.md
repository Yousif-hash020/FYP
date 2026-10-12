# Sprints 01–07 recovery health audit

## Latest software checkpoint - 2026-10-12

Sprint08 is SOFTWARE_VERIFIED on `f44c50025a1607c5ead9913ddb14b00912434e1b`: full automated verifier PASS,309 API/82 frontend/95 PostgreSQL tests, real identity/media/browser checks and nine image/security scans. [Sprint08 record](SPRINT_08.md) and [source-bound evidence](evidence/SPRINT_08.json) preserve raw outcomes independently from the baseline below. Twelve earlier human matrix cases retain passing evidence; the remaining seven human cases stay unobserved. The later user directive replaces manual sign-off with autonomous positive/negative tests; the controlled-native-API matrix and fresh full verification are pending, with no further manual input required. C02 used a saved browser Block. Sprint08 acceptance is false and09-25 remain NOT STARTED/gated. QA follow-up16a7c5d passed real media regression and synthetic rendering checks; launchera7f22b5 records actual browser provenance. Production source remains unchanged from the verified revision.

## Baseline re-verification - 2026-10-11

The Part3A local health gate is PASS on recovery code revision `fbc64eb9204be1c8a4acf90510fa78c58780085a`. Original 01-07 software is VERIFIED COMPLETE for its documented local scope. API309/309 (305 existing +4 scanner regressions), web40/40 (39 existing +1 legacy transport regression), SDK2/2, route/auth browser16/16, PostgreSQL94/94 (zero failures/errors/skips), actual Directory/Exams/Attempts browser6each, real Keycloak2/2 and actual synthetic SFU browser1pass. Seven contracts/generated types, formatting/lint/types/build, dependency/secret/license gates pass. ESLint retains two historical warnings; no passing module was redesigned.

`python scripts/tasks.py smoke` and `python scripts/tasks.py test-images` both exited0. Nine image reports have nonempty scanned targets and zeroHIGH/CRITICAL; three IaC invocations cover five Dockerfiles with zeroHIGH/CRITICAL. Official vulnerability and Java OCI databases are SHA256 verified and dated2026-10-11. Failed earlier database transfers and incompatible Bandit results remain recorded as failed/invalid attempts. Real cookie signaling, source/room/role denials, original expiry, independent guard/restart and revocation passed. Proxy denied eight unauthorized/foreign-origin probes; private nonroot guard readiness passed; recreated API recovered behind running nginx. Synthetic50-request Redis/proxy measurement: zero failures, p50=14.06ms/p95=34.42ms; this is not production capacity.

Default ICE and forced-relay measurements both selected TURN relay; direct ICE and 30-stream capacity remain UNVERIFIED and do not become PASS. Human native camera/mic/screen permission matrix remains BLOCKED for Sprint08, institution/privacy/real-data approvals remain external, and no models/data/training exist. These limitations were already outside accepted baseline media scope. Sprint08 was subsequently reconstructed and software-verified at the2026-10-12 checkpoint; native acceptance remains blocked and later sprints remain NOT STARTED.

Raw logs: artifacts/recovery/api-python312-unit.log/xml, web-repaired-tests.log, browser-baseline-tests.log, actual-stack-smoke.log and image-security-complete.log; actual reports under artifacts/test-results. Fresh overwritten screenshot bytes were copied to artifacts/recovery/visuals, then ONLY test-overwritten historical PNGs restored to exact HEAD bytes. Historical sprint acceptance ledgers are preserved. [Recovery evidence](evidence/RECOVERY_HEALTH.json) records hashes and separate outcomes. GitHub Actions remains disabled; no remote write/deployment occurred.

Earlier sections below are chronological audit snapshots, superseded by this current checkpoint.

Audit date: 2026-10-11. Baseline: `a36937a2e05f185e8017da862a1e3794be53b066`.
Authority: [consolidated user handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Parts 2–4 and 12. Previous master prompts are superseded. This report supplements historical acceptance; it does not rewrite it.

## Current execution evidence

| Command | Actual result | Limit |
| --- | --- | --- |
| `python -B scripts/verify_source_boundary.py` | PASS | Frontend exists; legacy backend/ai_service absent |
| `python -B scripts/security_scan.py` | PASS | No high-signal credential patterns; not a penetration test |
| `python -B -m pytest apps/api/tests/test_module_boundaries.py -o addopts= -p no:cacheprovider -q` | PASS, 1 test, 0.09 s | AST/module boundaries only; not the API suite |
| `python -B -m pip check` | PASS | Global Python environment, not project dependency verification |
| Python AST parsing, API sources/scripts/Alembic | PASS | Syntax only; 53 API source files, 14 scripts, 9 migration files |
| `docker images` / `docker ps` | Empty | Engine works; no project images or services |
| GitHub REST `GET /repos/Yousif-hash020/FYP/actions/permissions` | `enabled: false` | Read only; Actions remains disabled |

No available test was intentionally skipped. Dependency-bound checks are BLOCKED, not PASS or a fabricated test failure. Raw historical ignored artifacts are absent; the committed evidence summaries are available.

## Independent requirement-to-source reconciliation

| Sprint | Original requirements | Implementation/file evidence | Functional status | Security status | Tests/commands and results | Dependencies | Issues | Acceptance status | Minimal next action |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | Modular API, preserved frontend, containers, typed contracts and code gates | `apps/api/src/neuroproctor`, `apps/web`, `packages/contracts`, `infrastructure`, `scripts/tasks.py` | Sources present; module/source boundaries pass | Secret scan passes; legacy Socket.IO escape found | Boundary pytest 1 PASS; source/secret scans PASS; formatting/build/type gates BLOCKED | API venv, node_modules, browsers, images absent | SessionContext calls old socket despite disabled Axios; obsolete master in verifier inputs | IMPLEMENTED BUT UNVERIFIED; historical PASS, FIX REQUIRED for legacy transport | Install frozen deps; reproduce/fix only old socket path; update authority references |
| 02 | Keycloak OIDC/PKCE, server session, CSRF, logout/revocation, protected routes | `apps/api/src/neuroproctor/modules/identity`, `apps/web/src/context/AuthContext.jsx`, `apps/api/tests/identity`, `scripts/identity_integration.py`, web integration tests | Implemented; runtime not reverified | Issuer/audience/signature/time and nonce/state checks, exact Origin and HttpOnly cookie implementation inspected | Identity pytest and real Keycloak browser checks BLOCKED | Locked API/web deps, Redis, Keycloak, browser | No reproduced defect in accepted identity implementation | IMPLEMENTED BUT UNVERIFIED | Run focused tests, real synthetic login/revocation and outage tests |
| 03 | Tenant/resource RBAC, PostgreSQL forced RLS, immutable audit | `modules/authorization`, migrations `0001`–`0004`, `scripts/authorization_integration.py`, authorization test suite | Sources present; DB behavior not reverified | Composite tenant keys, limited runtime role, forced RLS and append-only audit inspected | Negative authorization unit/PG/browser checks BLOCKED | API deps and PostgreSQL images/runtime roles | No reproduced isolation defect; source review alone cannot accept security | IMPLEMENTED BUT UNVERIFIED | Execute tenant/role/resource negatives and migration round trip |
| 04 | Institution/student/staff directory, rosters, bounded atomic CSV import | `modules/directory`, migration `0005`, `apps/web/src/pages/admin`, directory tests | Typed adapters and bounded import implementation present | Server authorization, tenant keys and transactional replay controls inspected | Directory unit/PG and six actual API browser checks BLOCKED | Frozen deps, PG, authenticated synthetic users | No reproduced directory defect | IMPLEMENTED BUT UNVERIFIED | Test validation, atomic rollback, replay and cross-tenant denials |
| 05 | UTC scheduling, immutable policy revisions, enrollment/assignment, publication states | `modules/exams`, migration `0006`, `apps/web/src/pages/ExamManagement.tsx`, exams tests | Implementation present | Publication and current access eligibility server-side, policy immutable | Exams unit/PG and actual API browser checks BLOCKED | Frozen deps and synthetic stack | Policy flags describe future capture; they do not prove monitoring | IMPLEMENTED BUT UNVERIFIED | Run schedule/state/concurrency/policy negatives |
| 06 | Check-in, policy ack, attempt states, device leases, alternatives/recovery | `modules/attempts`, migration `0007`, `apps/web/src/pages/AttemptManagement.tsx`, attempts tests | Implementation present; no capture UI | Clock-independent generations, policy/deadline and session/device lease checks inspected | Attempts unit/PG and actual API browser checks BLOCKED | Frozen deps, PG, Redis/Keycloak | READY is not identity verification; preserve device ID across future capture | IMPLEMENTED BUT UNVERIFIED | Test stale lease, forced takeover, expiry and idempotent recovery |
| 07 | Private SFU/TURN, isolated rooms, restricted grants, cookie signaling, independent removal | `modules/media`, migration `0008`, `apps/web/src/services/mediaTransport.ts`, pinned SDK plugin, `infrastructure/media`, media test suites | Infrastructure/code present; no running SFU | Grants 30 s, original expiry guard, no URL JWT, role/source isolation inspected | API media tests, 2 SDK tests, actual SFU and forced TURN checks BLOCKED | Frozen deps, patched LiveKit image, synthetic stack/browser | Original default ICE and forced TURN both selected relay; direct ICE and 30-stream capacity never verified | IMPLEMENTED BUT UNVERIFIED | Re-run real SFU revocation/expiry/source isolation, guard outage/restart and relay evidence |

## Historical evidence and preservation

`docs/progress/sprint-status.json` reports PASS 01–07. Evidence JSON for 02–07 is committed. Sprint 07 historical results include 305 API tests, 39 web tests, 94 PG tests, two SDK tests and real synthetic browser/SFU checks. These are not fresh results. Accepted source revision `039aae1a5fd1e7335743f50209b43e5249f62ac1` and baseline HEAD have identical implementation/config/lockfiles; later changes concern documentation/screenshots.

No critical/high exploit was reproduced in the accepted API modules. A specific legacy transport defect needs a narrow repair: `SessionContext.jsx` creates a Socket.IO client for `http://localhost:5000` and connects on authenticated user state without the explicit legacy opt-in. The Axios-only guard cannot stop Socket.IO. Browser reproduction is pending dependencies. Nginx CSP limits this in the deployed frontend; Vite development does not have that CSP.

The verifier includes deleted `MASTER_CODEX_PROMPT.md` in its stable-code input list, and README calls it controlling. Replace that obsolete reference with the new canonical handover, preserving the user's deletion. This is a recovery compatibility change, not authority to redesign accepted modules.

No completed sprint needs a broad rewrite. Do not begin capture integration until baseline prerequisite checks are addressed; external/human subgates must stay explicit.

## Post-report recovery update

Ordinary local installation began after the baseline report. The user approved the estimated1?3GB cold test-stack/scanner download on2026-10-11. Frozen `npm ci --ignore-scripts --no-audit --no-fund` installed377applicable packages. Existing frontend baseline:39/39PASS; TypeScript and buildPASS; lintPASS with two historical hook warnings in AlertsCenter/Reports; pinned SDK2/2PASS. Native Chromium installation and Docker builds are ongoing.

The targeted SessionContext regression failed before repair (socket.connect called once with legacy opt-in disabled), then passed after reusing `legacyApiExplicitlyEnabled` in its effect. Source changes are limited to that flag/effect, one regression test, the obsolete verifier authority path and documentation. Logs: artifacts/recovery/legacy-socket-reproduction.log, legacy-socket-fixed.log, web-baseline-tests.log, web-baseline-types.log, web-baseline-build.log, web-lint.log and web-sdk.log. No remaining gate is silently accepted.

## Fresh recovery checks on committed source673a5ec

Frontend suite after the minimal repair:40/40PASS (39existing +1regression); TypeScriptPASS. `python scripts/tasks.py test-e2e`:16/16desktop/mobile route/authorization browser testsPASS in21.4s. `npm audit --audit-level=high --json`:zero vulnerabilities at every severity. Trivy0.75.0 Windows archive SHAverified against the runbook; installed version verified. Three actual IaC invocations scanned3infrastructureDockerfiles +1API +1webDockerfile with zeroHIGH/CRITICAL. Preliminary Compose-only scan detected0targets and does not establish Compose security.

Current logs/artifacts: artifacts/recovery/web-repaired-tests.log, browser-baseline-tests.log, npm-audit.json, infrastructure-iac.json, api-iac.json, web-iac.json. Python3.14.6 meets the API>=3.12constraint and compatible locked Windows wheels were confirmed; it is being used only in the isolated project environment rather than downloading an unnecessary second interpreter. Backend/full stack/image gates remain pending. No dataset/model/training operation occurred.

## Backend and compatibility findings

On Python 3.14.6, the complete application unit suite passed 305/305 with zero failures/errors/skips (17.68s). Per-module counts: foundation8, identity41, authorization68, directory48, exams30, attempts27, media83. Logs and JUnit: artifacts/recovery/api-unit.log/xml. Mypy passed90sourcefiles; Ruff passed; both builds and all seven targeted API contract checks/generated types passed. Pip-audit reported no known vulnerabilities (the local editable project is not a published PyPI package and is reviewed by source checks); npm audit reported0. License inventory recorded75Python/427JSentries, pending release legal review.

Formatting initially failed because core.autocrlf=true created CRLF in49otherwise unchanged tracked frontend inputs. Each file was compared byte-for-byte to HEAD after CRLF normalization before writing only LF; no functional source content changed. Added .gitattributes to retain LF across platforms and include that policy in verifier inputs. Fresh formatting now passes. Browser-generated screenshots were saved under artifacts/recovery/visuals and the two overwritten historical tracked screenshots restored to their exact HEAD bytes.

IMPORTANT: the original test-security command returned0 but Bandit1.8.6 raised Python3.14 ast.Num errors and skipped51files. That result is INVALID, not accepted security verification. Added JSON coverage validation in scripts/tasks.py: scanner errors, missing report coverage or zero source lines fail the gate. Four injected regression cases pass, and the real51error report is correctly rejected. Python3.12.14installed from uv's official21MiBdistribution; apps/api/.python-version now selects it for development. Dependencies remain frozen and unchanged; security must rerun under that compatible interpreter. Official Python AST removal reference: https://docs.python.org/3.14/library/ast.html.

The scanner archive was checksum verified. Trivy image DB download timed out at its default mirror; one bounded retry uses official ghcr.io/aquasecurity/trivy-db:2 and a15minute timeout. No image-security PASS is claimed while pending. Container builds have completed the web/LiveKit/Keycloak/PostgreSQL stages; API/guard dependency layers remain pending. Sprint08implementation is still gated on these baseline prerequisites.

## Compatible current baseline

Python3.12.14:309/309APItestsPASS with zero failures/errors/skips; exact75applicable lock records match installed versions after PEP503name normalization, frozen/offline syncPASS. New scanner coverage gate rejects the real51errorPython3.14report; four regression casesPASS. Compatible Bandit has0errors/0findings on5710source lines. Formatting/lint/typesPASS (mypy91sourcefiles); pip/npm audits and license inventoryPASS. Container runtime image builds are now complete; actual integrations/imageDBscan pending. Only targeted recovery source/policy changes were made; no accepted API business module rewritten.
