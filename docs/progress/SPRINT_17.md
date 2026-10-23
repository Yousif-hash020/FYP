# Sprint 17 - Incident Lifecycle, Cryptographic Chain of Custody, and Legal Hold Enforcement

## Identification

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED; authoritative incident lifecycle, human reviewer audit trails, deterministic SHA-256 event hash chaining, procedural immutable action triggers, legal hold enforcement, and tamper verification verified on branch `feature/antigravity-software`, 2026-10-23. Full prior-sprint/model acceptance remains open. Real model training, weight checkpointing, and independent benchmark evaluations belong to the Codex ML track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part 4.

## Original requirements and acceptance

**Objective:** Transition detected temporal monitoring signals and manual proctor flags into formal, reviewable incidents with verifiable cryptographic chain of custody, legal hold protections, and human-in-the-loop audit trails without autonomous disciplinary penalties.

**Implement:**
- Authoritative review incident model: `incidents` table with attempt and exam relationships, incident types, severities, status lifecycle, PTS window boundaries, evidence payload bindings, and human reviewer assignment.
- Cryptographic chain of custody: `incident_actions` table capturing every review action (`CREATE`, `ASSIGN`, `STATUS_CHANGE`, `ADD_NOTE`, `APPLY_HOLD`, `RELEASE_HOLD`, `ESCALATE`).
- Deterministic SHA-256 event hash chaining: genesis action anchored to `0` * 64; each subsequent action computes `event_sha256 = SHA256(prev_hash:incident_id:action_type:actor_id:created_at:notes)` chaining to the preceding action.
- Action immutability trigger (`np_guard_incident_action_immutable`): blocks direct SQL `UPDATE` and `DELETE` on `incident_actions`.
- Legal hold protection: automatic hold application on verified anomalies or escalations; explicit hold release audit action; preserves media recordings against automated retention purging.
- Cryptographic verification endpoint: `GET /api/v1/incidents/{incident_id}/chain` traverses and recomputes the entire hash chain, pinpointing sequence breaks, modified payloads, altered timestamps, or forged signatures.
- Multi-tenant isolation and Row Level Security: forced RLS on `incidents` and `incident_actions` scoping all operations to `current_setting('np.institution_id')`.
- Strictly no autonomous disciplinary verdicts: all review signals and incidents require human review (`requires_human_review = True`).

## Architecture and Implementation

### 1. Incident Lifecycle Module (`neuroproctor.modules.incidents`)
- **Contracts (`contracts.py`)**:
  - `IncidentType`: `MULTIPLE_PERSONS`, `PHONE_DETECTED`, `PERSISTENT_ABSENCE`, `SUSTAINED_GAZE_AWAY`, `STREAM_INTERRUPTION`, `MANUAL_PROCTOR_FLAG`.
  - `IncidentSeverity`: `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`.
  - `IncidentStatus`: `DETECTED`, `UNDER_REVIEW`, `VERIFIED_ANOMALY`, `DISMISSED`, `ESCALATED`.
  - `ActionType`: `CREATE`, `ASSIGN`, `STATUS_CHANGE`, `ADD_NOTE`, `APPLY_HOLD`, `RELEASE_HOLD`, `ESCALATE`.
  - `IncidentActionView`: Immutable audit action view with `prev_hash` and `event_sha256`.
  - `CreateIncidentRequest`: Request contract with summary, title, PTS ranges, and evidence bindings.
  - `AppendActionRequest`: Request contract to transition status, add notes, or toggle legal hold.
  - `IncidentView`: Complete incident view including current status, reviewer assignment, legal hold state, and chained action history.
  - `ChainVerificationResult`: Detailed cryptographic audit result indicating chain validity, total actions, and broken node identifiers.
- **Persistence (`models.py`)**:
  - `IncidentRow` (`incidents`): Primary incident record with composite foreign keys to `attempts_attempts` and `exams_exams`.
  - `IncidentActionRow` (`incident_actions`): Chained audit log with `ForeignKey("incidents.id")`, `prev_hash`, and `event_sha256`.
- **Database Migration (`0018_incidents_lifecycle.py`)**:
  - Tables `incidents` and `incident_actions` with forced Row Level Security (`ENABLE/FORCE ROW LEVEL SECURITY`).
  - Immutability trigger `np_guard_incident_action_immutable` attached `BEFORE UPDATE OR DELETE` to `incident_actions`.
- **Decoupled Ports & Admission (`ports.py`, `neuroproctor.modules.attempts.incident_access`)**:
  - `SQLAttemptIncidentAccess` verifies staff roles (`invigilator`, `reviewer`, `exam_admin`, `university_admin`) for incident creation and action appending, and student ownership for viewing their own incidents.
- **Repository (`repository.py`)**:
  - Deterministic event hash computation (`compute_event_hash`).
  - Atomic incident creation and genesis action insertion with immediate topological flush.
  - Action appending with pessimistic locking (`row.status`, `legal_hold` update).
  - Cryptographic chain verification traversing all actions and validating each link against computed hashes.
- **REST Endpoints (`router.py`)**:
  - `POST /api/v1/incidents/attempts/{attempt_id}`: Create review incident (staff only).
  - `GET /api/v1/incidents/attempts/{attempt_id}`: List incidents for attempt with status/severity/type filters.
  - `GET /api/v1/incidents/{incident_id}`: Retrieve incident with complete chain of custody.
  - `POST /api/v1/incidents/{incident_id}/actions`: Append reviewer action or status transition (staff only).
  - `GET /api/v1/incidents/{incident_id}/chain`: Verify cryptographic integrity of the action chain.

## Verification & Quality Gates

1. **Unit Tests (`apps/api/tests/incidents/`)**:
   - `test_contracts.py` (5 tests): Validated all enums, request schemas, constraints, and serialization.
   - `test_chain.py` (5 tests): Verified deterministic hash calculation, genesis anchor, valid chain verification, and detected tampered notes, altered timestamps, and broken prev_hash pointers.
   - `test_repository.py` (4 tests): Verified staff incident creation, 403 non-staff rejection, action appending with hash chaining, closed incident guard, and tamper detection.
2. **API Unit Test Suite (`apps/api/tests/`)**:
   - 513 passed, 1 skipped (Windows symlink reparse check), 0 errors in 46.95s.
3. **Module Boundaries (`tests/test_module_boundaries.py`)**:
   - 0 illegal cross-domain internal SQL imports across all domain packages.
4. **Disposable PostgreSQL Database Integration (`integration_tests/test_incidents_database.py`)**:
   - Verified forced RLS on `incidents` and `incident_actions`.
   - Verified student creation rejection (403).
   - Verified invigilator incident creation and genesis action persistence.
   - Verified multi-step chain progression (`DETECTED` -> `UNDER_REVIEW` -> `ADD_NOTE` -> `VERIFIED_ANOMALY` with legal hold -> `RELEASE_HOLD`).
   - Verified chain verification API returns `is_valid: true`.
   - Verified procedural trigger blocks raw SQL `UPDATE` and `DELETE` on `incident_actions`.
   - Verified query filtering, student owner read-only access, and foreign tenant isolation.
   - Full migration upgrade -> downgrade -> upgrade cycle cleanly executed on disposable test database.
5. **Contract Drift & Types (`scripts/generate_contracts.py --check`)**:
   - OpenAPI 3.1.0 schema generated and verified against TypeScript definitions (`packages/contracts/api.openapi.json` and `apps/web/src/services/generated/api.d.ts`).
6. **Frontend Vitest Suite (`npm test -- --run` in `apps/web`)**:
   - 109/109 tests passed across 18 test files.
7. **Frontend Type Check (`npx tsc --noEmit` in `apps/web`)**:
   - 0 TypeScript compiler errors.
