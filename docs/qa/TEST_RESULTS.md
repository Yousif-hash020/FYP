# NeuroProctor system QA test results

**Run date:** 2026-11-11. Statuses distinguish browser/API mocks, unit tests and unavailable live services. Synthetic fixtures contain no real student data.

## Passed checks

| Check | Result | What it proves / does not prove |
|---|---|---|
| Frontend Vitest: `cd apps/web; .\node_modules\.bin\vitest.cmd run --reporter=default` | **PASS — 129 tests, 25 files** | Current page/service/component regressions, including dashboard, alerts, reports, settings, evidence-delete safeguards and prior attempt/enrollment/monitoring tests. Services are mocked where the test files define doubles; this is not a live API/database result |
| Frontend TypeScript: `cd apps/web; .\node_modules\.bin\tsc.cmd --noEmit` | **PASS** | Type contract and TS/TSX compile checks |
| Frontend lint: `cd apps/web; npm run lint` | **PASS** | ESLint checks configured JS/JSX files; this repository config excludes TS/TSX |
| Production build: `cd apps/web; .\node_modules\.bin\vite.cmd build --outDir ../../.local_ai_staging/system-qa-20261111/dist-final` | **PASS with size warning** | Production bundle builds. Main chunk 516.24 kB and LiveKit chunk 522.99 kB exceed the configured 500 kB warning threshold |
| API unit/repository suite: `cd apps/api; .\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -o addopts= --strict-config --strict-markers -q` | **PASS — 682 passed, 1 skipped, 1 warning** | Backend unit/repository behavior. The skip is a Windows symlink privilege case. These tests do not replace real PostgreSQL or service integration. No API source was changed by this QA pass |
| Desktop Chromium public/auth route smoke | **PASS — 6** | Landing, login, registration, protected redirect, no browser credential storage and student/admin route boundary with intercepted identity/authorization API responses |
| Mobile Chromium public/auth route smoke | **PASS — 6** | Same route and role checks at the Playwright mobile viewport; responses are intercepted |
| Alerts browser workflow, desktop + mobile | **PASS — 2** | Invigilator role sees assigned alert, cannot see admin/reports links, keyboard-activates Alerts, acknowledges with CSRF header, keeps localStorage empty, and passes horizontal-overflow checks at 390/768/1280 CSS px. API, SSE and responses are mocked |
| Exam management browser workflow, desktop + mobile | **PASS — 2** | Empty required form does not POST; valid synthetic draft sends CSRF-protected create payload, displays returned draft. API and subsequent reads are mocked |
| Admin grant browser workflow, desktop + mobile | **PASS — 2** | Synthetic administrator form sends the expected CSRF-protected role assignment and stale/failed authorization refresh hides grant controls. API responses are mocked |
| Targeted new frontend tests | **PASS — 16** | Alerts service/UI (6), Dashboard (4), Reports (3), Settings (1), Evidence delete confirmation (2). Included in the 129-test total |

Some Playwright commands initially caught test-selector issues (ambiguous heading and status locators); selectors were corrected and the final corresponding runs passed. These were test assertions, not observed application defects.

Browser command shapes (run from `apps/web`, all with unique output directories):

```powershell
.\node_modules\.bin\playwright.cmd test --project=desktop-chromium --grep='preserved content|protected route redirects|login does not place|student cannot open administration' --reporter=list --output='../../.local_ai_staging/system-qa-20261111/playwright-routes'
.\node_modules\.bin\playwright.cmd test --project=mobile-chromium --grep='preserved content|protected route redirects|login does not place|student cannot open administration' --reporter=list --output='../../.local_ai_staging/system-qa-20261111/playwright-mobile-routes'
.\node_modules\.bin\playwright.cmd test tests/e2e/authorization.spec.ts --grep='admin form uses strict backend contract' --reporter=list --output='../../.local_ai_staging/system-qa-20261111/playwright-admin-form'
.\node_modules\.bin\playwright.cmd test tests/e2e/exam-management.spec.ts --reporter=list --output='../../.local_ai_staging/system-qa-20261111/playwright-exam-final'
.\node_modules\.bin\playwright.cmd test tests/e2e/alerts.spec.ts --reporter=list --output='../../.local_ai_staging/system-qa-20261111/playwright-alerts-final'
```

## Positive and negative scenarios

| Scenario | Status | Evidence |
|---|---|---|
| Student is redirected away from university administration | **PASS (synthetic UI)** | `tests/e2e/authorization.spec.ts`, mobile/desktop route smoke. Backend route still requires live authorization integration for end-to-end acceptance |
| Expired/no session cannot retain credentials in browser storage | **PASS (synthetic UI)** | `tests/e2e/routes.spec.ts`; `localStorage` stays empty |
| User with no provisioned assignment sees access disclosure | **PASS (synthetic UI)** | Existing authorization browser test with a mocked 403 |
| Role assignment includes intended scope and CSRF; stale authorization removes controls | **PASS (synthetic UI)** | `tests/e2e/authorization.spec.ts` admin workflow |
| Blank required exam fields cannot be submitted | **PASS (synthetic UI/browser validation)** | `tests/e2e/exam-management.spec.ts`; no create POST occurs before valid inputs |
| Valid exam draft form submits UTC payload with CSRF and shows returned server object | **PASS (mocked API)** | `tests/e2e/exam-management.spec.ts`; no database is contacted |
| Alerts list excludes an exam not present in the invigilator assignment context; acknowledge returns saved status | **PASS (component test)** | `src/pages/AlertsCenter.test.tsx` |
| Alerts uses cookie credentials, CSRF token, proper API paths; malformed SSE event invokes error path and cleanup closes stream | **PASS (service test)** | `src/services/alertsService.test.ts` with `FakeEventSource` |
| Alert service failure keeps retry available; dashboard/report failures recover without stale results | **PASS (component tests)** | `AlertsCenter.test.tsx`, `Dashboard.test.tsx`, `Reports.test.tsx` |
| Reviewer cannot open institution report view from reviewer-only role | **PASS (component test)** | `Reports.test.tsx`; directs to assigned evidence instead |
| Settings page does not expose unsaved fake save/toggle controls | **PASS** | `Settings.test.tsx` |
| Expired evidence delete cancel does not call API; explicit confirm updates UI from returned server state | **PASS (component test)** | `EvidenceReview.test.tsx`; repository/object store are mocked |
| Enrollment choice/withdrawal/assistance, attempt race handling, monitoring tile cleanup and live-request idempotency paths | **PASS (component/service tests)** | Existing tests included in full Vitest run; no live backend/media service |

## Blocked / not run

| Scenario | Status | Reason |
|---|---|---|
| Keycloak login, logout cookie revocation and revoked-session server rejection | **BLOCKED** | Keycloak service port 8081 closed; browser tests stub identity routes |
| PostgreSQL writes, tenant isolation with real RLS, concurrent updates, rollbacks, audit records and migration state | **BLOCKED** | Docker daemon unavailable and PostgreSQL 5432 closed. Database-backed scripts under `apps/api/integration_tests/` were not run |
| Actual webcam/microphone native permission grant/deny/dismiss, device indicator and screen-picker stop/cancel | **BLOCKED** | No native browser/device session with live API grants was run; automated controller tests are not permission-prompt verification |
| Real LiveKit/SFU/TURN publish, reconnect, revocation, media viewers and recording | **BLOCKED** | Ports 7880/7881/5349 closed and Docker Engine unavailable |
| Evidence object-store authorization, byte integrity and expiring replay | **BLOCKED** | SeaweedFS ports 8030/8010/8011 closed; no live object store |
| Live invigilator alerts/SSE, database acknowledgement, cross-exam API rejection | **BLOCKED** | API/DB are unavailable; browser E2E intercepts those requests |
| Complete WCAG 2.2 AA, screen-reader and color-contrast audit | **BLOCKED/PARTIAL** | Focused semantics, keyboard activation and responsive checks only; no full assistive-technology or contrast evaluation |

Docker Desktop is installed but its Windows service is stopped. Starting `com.docker.service` failed with “Cannot open com.docker.service service on computer '.'”; the current process does not have service-control rights. No stack was started and no database volume was changed.

The Playwright web server itself is local Vite. A green test with `page.route` fixtures verifies the rendered workflow and request shape only. It is never counted as Keycloak, FastAPI, PostgreSQL, LiveKit, hardware or storage acceptance.
