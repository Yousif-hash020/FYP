# Sprint 18 - Real-Time Assigned-Invigilator Alerts, Recovery Streams, and Queue Bounds

## Identification

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED; authenticated per-assignment alert broadcast, pub/sub memory bus with bounded queues and backpressure, duplicate alert storm suppression, durable PostgreSQL recovery queues with forced Row Level Security, reconnect catch-up replay, and invigilator acknowledgements verified on branch `feature/antigravity-software`, 2026-10-24. Full prior-sprint/model acceptance remains open. Real model training, weight checkpointing, and independent benchmark evaluations belong to the Codex ML track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part 4.

## Original requirements and acceptance

**Objective:** Secure, durable, and recoverable alert delivery to assigned invigilators without public broadcast, unbounded queue growth, or duplicated alert storms.

**Implement:**
- **Per-assignment authenticated stream:** Server-Sent Events (SSE) endpoint `GET /api/v1/alerts/exams/{exam_id}/stream` delivering alerts scoped strictly to assigned staff on the exam.
- **Severity and context payload:** Structured alert envelopes including `severity` (`INFO`, `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`), `alert_type` (`TEMPORAL_SIGNAL`, `INCIDENT_FLAG`, `CONTINUITY_GAP`, `MANUAL_PROCTOR_DISPATCH`), title, descriptive message, attempt/exam bindings, and JSONB diagnostic payload.
- **Invigilator acknowledgement:** `POST /api/v1/alerts/{alert_id}/acknowledge` allowing assigned staff to acknowledge or dismiss active alerts with immutable audit records (`acknowledged_at`, `acknowledged_by`).
- **Durable history & catch-up replay:** `GET /api/v1/alerts/exams/{exam_id}` with status, severity, alert type, and `since` timestamp query filters to catch up on missed alerts after client disconnection.
- **Alert storm suppression & cooldown:** Automatic suppression of identical rapid bursts on the same attempt and alert type while preserving durable database auditing.
- **Queue bounds & backpressure:** Per-subscriber bounded FIFO queues (`maxsize=100`) with oldest-drop behavior on queue saturation preventing slow-client memory exhaustion.
- **Multi-tenant isolation & Row Level Security:** Forced RLS on `invigilator_alerts` table ensuring strict tenant scoping (`institution_id = current_setting('np.institution_id')`).
- **No autonomous sanctions:** Alerts remain informational signals requiring human invigilator inspection and judgment.

## Architecture and Implementation

### 1. Invigilator Alerts Module (`neuroproctor.modules.alerts`)
- **Contracts (`contracts.py`)**:
  - `AlertSeverity`: `INFO`, `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`.
  - `AlertStatus`: `UNACKNOWLEDGED`, `ACKNOWLEDGED`, `DISMISSED`.
  - `AlertType`: `TEMPORAL_SIGNAL`, `INCIDENT_FLAG`, `CONTINUITY_GAP`, `MANUAL_PROCTOR_DISPATCH`.
  - `InvigilatorAlert`: Complete durable alert entity with attempt, exam, and institution bindings.
  - `CreateAlertRequest`: Schema for creating alerts with field constraints (title 3-120 chars, message 3-2000 chars, payload dict).
  - `AcknowledgeAlertRequest`: Schema for staff acknowledgement or dismissal with optional notes.
  - `AlertQuery`: Query filters for status, severity, alert type, since timestamp, and pagination limit (1-200).
  - `AlertDeliveryEvent`: SSE event representation.
- **Persistence (`models.py`)**:
  - `InvigilatorAlertRow` (`invigilator_alerts` table): Mapped columns for all alert attributes, composite foreign keys to `attempts_attempts` and `exams_exams`.
- **Broadcaster Pub/Sub (`broadcaster.py`)**:
  - In-memory async pub/sub bus indexed by `(institution_id, exam_id)`.
  - Configurable cooldown window (`DEFAULT_COOLDOWN_SECONDS = 5.0`).
  - Bounded subscriber queues (`max_queue_size`) with automatic non-blocking drop-oldest overflow management.
  - Context-managed `subscribe` method with automatic queue detachment upon client disconnection.
- **Decoupled Ports & Admission (`ports.py`, `alert_access.py`)**:
  - `ExamAlertAccessPort` / `SQLExamAlertAccess`: Validates actor is an assigned invigilator or exam administrator.
  - `AttemptAlertAccessPort` / `SQLAttemptAlertAccess`: Validates attempt belongs to exam and caller holds staff authority.
- **Repository (`repository.py`)**:
  - `create_alert`: Validates permissions, checks storm suppression cooldown, persists alert to database, and publishes to active broadcaster subscribers.
  - `list_alerts`: Queries durable alerts with composite index acceleration and tenant scoping.
  - `acknowledge_alert`: Transitions status to `ACKNOWLEDGED` or `DISMISSED`, sets actor ID and timestamp.
  - `stream_alerts`: Authenticates staff, replays past alerts since requested timestamp, subscribes to live bus, and yields keepalive heartbeats.
- **API Router (`router.py`)**:
  - `POST /api/v1/alerts/exams/{exam_id}`: Create and dispatch alert (staff only, CSRF protected).
  - `GET /api/v1/alerts/exams/{exam_id}`: Query alert history.
  - `POST /api/v1/alerts/{alert_id}/acknowledge`: Acknowledge or dismiss alert (staff only, CSRF protected).
  - `GET /api/v1/alerts/exams/{exam_id}/stream`: Authenticated SSE stream.
- **Database Migration (`0019_invigilator_alerts.py`)**:
  - Creates table `invigilator_alerts` with foreign keys to `attempts_attempts` and `exams_exams`.
  - CHECK constraints on severity, alert_type, status, and bounded payload JSONB.
  - Indexes: `ix_invigilator_alerts_exam` and `ix_invigilator_alerts_attempt`.
  - Forced Row Level Security (`ENABLE ROW LEVEL SECURITY`, `FORCE ROW LEVEL SECURITY`, `CREATE POLICY tenant_scope`).

## Verification & Quality Gates

1. **Alerts Unit Tests (`apps/api/tests/alerts/`)**:
   - `test_contracts.py` (5 tests): Enums, create alert validation, acknowledge validation, query defaults, serialization.
   - `test_broadcaster.py` (3 tests): Tenant and exam isolation, queue saturation drop-oldest, storm cooldown tracking.
   - `test_repository.py` (6 tests): Alert creation and broadcast, mismatched exam 400 rejection, status acknowledgement, 404 nonexistent alert, non-staff 403 denial, streaming replay with disconnect handling.
   - Total: 14 passed in 1.10s.
2. **Full API Test Suite (`apps/api/tests/`)**:
   - 526 passed, 1 skipped (Windows symlink reparse check), 0 errors in 18.65s.
3. **Module Boundaries (`tests/test_module_boundaries.py`)**:
   - 0 illegal cross-domain internal SQL imports across all domain packages.
4. **Strict Static Type Analysis (`mypy`)**:
   - 148 source files verified under strict mode: 0 errors.
5. **Security Scanning (`bandit`)**:
   - Scanned all alert module source files: 0 issues identified across all severities.
6. **Frontend Unit Tests (`npm test` in `apps/web`)**:
   - 109/109 vitest tests passed across 18 test files in 40.42s.
7. **Frontend Type Check (`npm run typecheck` in `apps/web`)**:
   - Clean (`tsc --noEmit`), 0 errors.
8. **Frontend Linter (`npm run lint` in `apps/web`)**:
   - Clean (`eslint .`), 0 errors.
9. **Frontend Production Build (`npm run build` in `apps/web`)**:
   - Built successfully in 8.38s.
10. **Contract Synchronization (`packages/contracts/api.openapi.json` & `apps/web/src/services/generated/api.d.ts`)**:
    - Complete OpenAPI 3.1.0 specifications and TypeScript type definitions for all alert schemas.

## Academic Notes

- All alert streams and persistence are strictly scoped by tenant and exam assignment; global or cross-institution broadcasts are architecturally forbidden.
- Real model training, weight checkpointing, and independent benchmark evaluations belong exclusively to the Codex ML track (`ml/`).
