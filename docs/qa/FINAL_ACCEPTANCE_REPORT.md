# NeuroProctor final QA acceptance report

**Date:** 2026-11-11
**Decision:** **PARTIAL — NOT ACCEPTED for full A–Z or live-examination release.**
**Reason:** Frontend regressions and synthetic browser paths pass, but required live identity, database, evidence-storage, native capture and RTC checks could not run. No mock result is represented as a live integration pass.

## Acceptance matrix

| Acceptance area | Status | Evidence / limitation |
|---|---|---|
| Screen/feature inventory and action-to-API mapping | **PARTIAL** | Main routed pages and primary interaction groups are mapped in [`SYSTEM_QA_AUDIT.md`](SYSTEM_QA_AUDIT.md). Native and database-side actions remain unverified |
| Confirmed frontend defects | **PASS for fixes** | Alerts/dashboard/reports/settings/navigation/evidence-delete issues fixed with regression coverage |
| Frontend regression | **PASS** | 129 Vitest cases across 25 files; TypeScript and configured JS/JSX lint pass |
| Browser positive/negative workflows | **PARTIAL** | 18 Playwright project invocations pass across desktop/mobile, using intercepted API/identity responses. They prove UI/request behavior, not backend results |
| API service/backend unit behavior | **PASS at unit level** | 682 API unit/repository cases pass; one Windows symlink case skipped. No current API source change in this QA pass |
| Authentication and authorization | **PARTIAL** | Role route boundaries and CSRF payloads tested with synthetic browser fixtures; Keycloak, live cookie revocation and direct-server denial against a running API are blocked |
| Tenant isolation and database effects | **BLOCKED** | PostgreSQL port 5432 closed and Docker Engine unavailable; no SQL/RLS/audit-row integration execution |
| Enrollment/attempt persisted lifecycle | **BLOCKED** | UI/component and repository unit cases pass, but no real test DB is available |
| Webcam, microphone and screen share | **BLOCKED** | No native permissions, hardware indicators or live media grant flow tested in this run |
| LiveKit, TURN and reconnection | **BLOCKED** | Service ports closed and Docker unavailable |
| Evidence storage/playback | **BLOCKED** | SeaweedFS/object storage unavailable; only UI confirmation behavior was tested |
| Reporting | **PARTIAL** | Frontend now uses the existing authorized report endpoint, but live aggregate query and generated values cannot be verified |
| Accessibility/responsive design | **PARTIAL** | Focused labels, keyboard activation and phone/tablet-width/desktop overflow checks pass; full WCAG, contrast and screen-reader audit not performed |
| Production packaging | **PARTIAL** | Production Vite build succeeds with main/LiveKit chunks of 516.24/522.99 kB and >500 kB warnings; no release signing/SBOM/deployment acceptance was part of this QA run |
| Protected ML pipeline and artifacts | **PASS for scope preservation** | No model pipeline or model artifact was edited by this pass; AI features remain unqualified and must stay disabled for actual examinations |

## Commands and evidence

- Frontend: `.\node_modules\.bin\vitest.cmd run --reporter=default` — 129 passed, 25 files.
- Types: `.\node_modules\.bin\tsc.cmd --noEmit` — pass.
- Lint: `npm run lint` — pass for JS/JSX patterns configured by `apps/web/eslint.config.js`.
- Build: `.\node_modules\.bin\vite.cmd build --outDir ../../.local_ai_staging/system-qa-20261111/dist-final` — pass; main chunk 516.24 kB, LiveKit chunk 522.99 kB.
- API: `.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -o addopts= --strict-config --strict-markers -q` from `apps/api` — 682 passed, 1 skipped, 1 warning.
- Playwright: public/auth desktop and mobile route suites (6 each); `authorization.spec.ts` admin-grant scenario (2); `exam-management.spec.ts` create/required-field scenario (2); `alerts.spec.ts` keyboard/acknowledgement/responsive scenario (2). All browser network dependencies in these workflows were intercepted with synthetic fixtures.
- Runtime availability: `docker ps` failed to connect to `dockerDesktopLinuxEngine`; TCP probes to PostgreSQL, Redis, Keycloak, LiveKit/TURN, SeaweedFS, API and legacy API ports returned closed.

See [`TEST_RESULTS.md`](TEST_RESULTS.md) for scenario-level results and the distinction between mock, unit and blocked integration evidence. See [`HCI_UX_IMPROVEMENTS.md`](HCI_UX_IMPROVEMENTS.md) for implemented changes and residual accessibility work.

## Blockers to full acceptance

1. Start the Docker Desktop service from an account with Windows service-control rights. The current process was denied by `Start-Service com.docker.service`; after the engine is available, start an isolated project using `infrastructure/compose/compose.yml` and the service-specific runbooks under `docs/runbooks/`.
2. Run the PostgreSQL-backed API scripts and browser integration suites in `apps/api/integration_tests/` with isolated synthetic test data; verify tenant boundaries, state writes, audit records, concurrency and rollback.
3. Start Keycloak, LiveKit/TURN and the configured object store; repeat sign-in/logout, real media permissions, publish/reconnect/revoke, recordings and protected playback in a real browser. Do not substitute route mocks for these checks.
4. Complete WCAG 2.2 AA contrast, keyboard/focus and assistive-technology review, including all dialogs and form error paths.
5. Review the existing Vite bundle-size warning before release packaging.

The application QA work in this pass is complete, but the system does not meet the prompt’s live end-to-end, database-integrity, native-device or full accessibility acceptance criteria. No deployment, model qualification or examination readiness is inferred.
