# Sprint 22 - University SIS/LMS Adapters and Integration

## Identification

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED. Start: 2026-10-24. End: 2026-10-24. Source Branch: `feature/antigravity-software`. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part 4. AI model training/benchmarking is tracked separately under Codex ML.

## Original requirements and acceptance

**Objective:** Deliver controlled external university integration with minimal privilege, deterministic offline sandbox simulation, and strict safeguards preventing automated or unintended grade submissions.

**Implemented:**
- **SIS/LMS Integration Provider Contracts:** Supports standard integration interfaces (`LTI_1_3`, `CANVAS`, `MOODLE`, `GENERIC_REST`, and `SANDBOX`).
- **Deterministic Local Sandbox Provider:** `SandboxSISProvider` serves predictable course rosters, student enrollments, exam schedules, and calendar events with zero external network dependencies.
- **Signed Inbound Webhooks & Replay Protection:** Enforces HMAC-SHA256 signature verification and a strict 300-second (5-minute) replay window.
- **Conflict Reconciliation Strategies:** Supports configurable conflict resolution (`SKIP`, `OVERWRITE`, `REJECT`, `MANUAL_OVERRIDE`) on identifier collisions and invalid exam schedule windows, recording all conflict occurrences in immutable audit logs.
- **Dry-Run & Idempotent Sync Execution:** `TriggerSyncRequest` with `idempotency_key` ensures duplicate submissions safely return cached audit outcomes without duplicated state mutation.
- **Strict Grade Passback Safeguard Invariant:**
  - Automated grade submission to external SIS/LMS is **strictly prohibited and disabled by default**.
  - `POST /api/v1/integrations/grade-passback/preview` provides read-only verification of eligible candidates.
  - Fail-closed policy evaluation prevents grade writing when `grade_passback_enabled=False`.
- **Decoupled Cross-Domain Synchronization:**
  - `SQLDirectoryIntegrationAccess`: Safely provisions identities and upserts people and rosters into `directory`.
  - `SQLExamIntegrationAccess`: Safely synchronizes exam schedules and enrolls principals into `exams`.
  - Completely preserves domain encapsulation without cross-domain persistence row imports (verified with `test_module_boundaries.py`).
- **Durable Persistence & Forced Row Level Security (RLS):**
  - Migration `0023_sis_lms_integrations.py`: Tables `integration_configs` and `integration_sync_audits` with forced PostgreSQL RLS (`current_setting('np.institution_id')`).

**Acceptance gates verified:**
- Local fake/sandbox provider contract tests passing across rosters, schedules, outage simulation, and HMAC verification.
- Idempotency and replay protection verified.
- Tenant mapping and conflict reconciliation verified across `SKIP` and `REJECT` strategies.
- Grade passback fail-closed gating verified.
- Actual university rollout remains properly blocked until real institution credentials exist.

## Features and architecture

### Architecture & Decoupled Domain
The integration domain is implemented in `neuroproctor.modules.integrations`:
- **`contracts.py`**: Pydantic v2 schemas defining `ProviderType`, `SyncEntityType`, `SyncStatus`, `ConflictResolutionStrategy`, `IntegrationConfigCreate`, `IntegrationConfigUpdate`, `IntegrationConfigView`, `TriggerSyncRequest`, `SyncJobView`, `GradePassbackCandidate`, and `GradePassbackPreviewResponse`.
- **`models.py`**: SQLAlchemy Declarative models (`IntegrationConfigRow`, `IntegrationSyncAuditRow`) with UUID primary keys, tenant scoping, and JSON/conflict storage.
- **`ports.py`**: Dependency inversion protocols (`DirectoryIntegrationPort`, `ExamIntegrationPort`, `SISProviderPort`) with decoupled results (`SyncedPersonResult`, `SyncedRosterResult`, `SyncedExamResult`).
- **`sandbox_provider.py`**: `SandboxSISProvider` simulating LTI 1.3 Advantage, Canvas, Moodle, outage faults, and HMAC-SHA256 signature validation with timestamp replay protection.
- **`repository.py`**: `IntegrationRepository` orchestrating config CRUD, sync execution with idempotency caching, conflict reconciliation, dry-run evaluation, and grade passback gating.
- **`router.py`**: FastAPI router mounted at `/api/v1/integrations` with CSRF protection, tenant context propagation, and role authorization.

### Adapters
- **`directory.integration_access.SQLDirectoryIntegrationAccess`**: Syncs external person and roster records without importing external persistence models.
- **`exams.integration_access.SQLExamIntegrationAccess`**: Syncs exam schedules and principal enrollments without importing directory persistence rows.

### Database & Security
- **Migration `0023_sis_lms_integrations.py`**:
  - Tables: `integration_configs`, `integration_sync_audits`.
  - Forced Row Level Security (RLS) with tenant policies checking `institution_id::text = current_setting('np.institution_id', true)`.
  - Table grants applied for `neuroproctor_app` role.

### Endpoints
- `POST /api/v1/integrations/configs`
- `GET /api/v1/integrations/configs`
- `GET /api/v1/integrations/configs/{config_id}`
- `PUT /api/v1/integrations/configs/{config_id}`
- `POST /api/v1/integrations/configs/{config_id}/sync`
- `GET /api/v1/integrations/syncs`
- `GET /api/v1/integrations/syncs/{sync_id}`
- `POST /api/v1/integrations/grade-passback/preview`

## Technologies and implementation details

- **Backend**: Python 3.12.14, FastAPI, SQLAlchemy 2.0 Async, Pydantic v2, Alembic, PostgreSQL 16.
- **Frontend Sync**: OpenAPI 3.1.0 synchronized to `packages/contracts/api.openapi.json` and TypeScript types generated in `apps/web/src/services/generated/api.d.ts`.
- **Quality Gates**:
  - `mypy` strict mode clean across all integration source files and tests (0 errors in 13 source files).
  - `bandit` security audit passed on `neuroproctor.modules.integrations` with 0 findings across 973 LOC.
  - Architecture boundary test passed with 0 illegal cross-domain imports.

## Tests, challenges and outcome

### Focused Test Suite
- `apps/api/tests/integrations/test_contracts.py` (4 tests: enum values, config create validation, external record contracts, grade passback preview schema)
- `apps/api/tests/integrations/test_sandbox_provider.py` (3 tests: roster/schedule generation, outage simulation, HMAC webhook signature & replay verification)
- `apps/api/tests/integrations/test_repository.py` (5 tests: non-admin forbidden, duplicate name rejection, successful creation, idempotency cache replay, dry-run vs live sync)
- `apps/api/tests/integrations/test_conflict_reconciliation.py` (2 tests: skip strategy handling and reject strategy handling)
- `apps/api/tests/integrations/test_grade_passback_gating.py` (3 tests: student access denial, disabled by default fail-closed check, enabled when policy permits)
- Total module tests: 17/17 PASS.

### Full System Verification
- API pytest suite: 597 passed, 1 skipped (Windows symlink check), 0 failures.
- Web vitest suite: 109 passed, 0 failures.
- Web TypeScript compiler (`tsc --noEmit`): 0 errors.
- OpenAPI & TypeScript contract synchronization: 0 drift.

### Outcome
Sprint 22 University SIS/LMS Adapters, sandbox offline simulation, conflict reconciliation, and grade passback gating successfully verified and accepted.
