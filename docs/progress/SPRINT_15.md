# Sprint 15 - Person, Mobile Phone, Objects, Tracking and Pose Observation

## Identification

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED (AI_CONTRACT_ONLY); visual proctoring observation infrastructure, forced-RLS PostgreSQL persistence, monotonic session guards, immutable frame triggers, and synthetic CPU inference adapters verified on branch `feature/antigravity-software`, 2026-10-23. Full prior-sprint/model acceptance remains open. Real model training, dataset curation, weight checkpoints, and benchmark evaluations belong to the Codex ML track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part 4.

## Original requirements and acceptance

**Objective:** Reliable modular proctoring observations on webcam-style videos without autonomous disciplinary conclusions.

**Implement:**
- Person and second-person detection, mobile-phone detection, policy-defined objects, frame timestamping, tracking identities, head pose and appropriate person/hand/phone association.
- Bounded inference, CPU/GPU fallback, and model registry integration.
- Report uncertainty and `UNKNOWN_OWNERSHIP`; never assert phone ownership or misconduct without unambiguous spatial evidence.
- Frame immutability, monotonic stream progression, and tenant isolation via forced Row Level Security (RLS).
- API routes mounted under `/api/v1/observations/attempts/{attempt_id}`.

**AI track:** Clean, licensed, annotated image datasets, realistic webcam conditions, small/occluded phones, desk/hand positions, and hard negatives. Independent evaluation of AP50/AP75/mAP50:95, small-object AP, tracking IDF1, identity switches, and pose error. Synthetic CPU test fixtures verify contracts only; real model acceptance is tracked separately.

## Architecture and Implementation

### 1. Visual Observations Module (`neuroproctor.modules.observations`)
- **Contracts (`contracts.py`)**:
  - `BoundingBox`: Normalized coordinates `(ymin, xmin, ymax, xmax)` with validation enforcing bounds `[0.0, 1.0]`.
  - `PersonObservation`: Track ID, bounding box, confidence, and primary candidate designation.
  - `PhoneAssociation`: Status (`NONE`, `HOLDING`, `NEAR_HAND`, `ON_DESK`, `UNKNOWN_OWNERSHIP`), associated track ID, and distance metric.
  - `ObjectObservation`: Label (`phone`, `book`, `paper`, `earphone`, `screen`), confidence, bounding box, and association.
  - `HeadPoseObservation`: Yaw, pitch, roll angles, categorical gaze direction (`FORWARD`, `LOOKING_LEFT`, `LOOKING_RIGHT`, `LOOKING_UP`, `LOOKING_DOWN`, `UNKNOWN`), and confidence.
  - `FrameObservation`: Monotonic PTS, timebase rational (`timebase_num`, `timebase_den`), frame SHA-256, segment ID, person count, persons list, objects list, pose, uncertainty, and status.
  - `CreateSessionRequest`, `BatchIngestRequest`, `ObservationSessionView`, `ObservationQuery`, `ObservationSummaryView`.
- **Honest Attribution & Boundary Safeguard**:
  - If a mobile phone or secondary object is observed, ownership is classified as `UNKNOWN_OWNERSHIP` unless spatial evidence establishes physical holding by the candidate. Misconduct determinations are strictly prohibited from being automated.
- **Persistence (`models.py`)**:
  - `ObservationSessionRow` (`observation_sessions`): Stream session state, tracking `status` (`ACTIVE`, `FINALIZED`, `ABORTED`), `last_pts`, `frame_count`, `recording_id`, and timestamps.
  - `ObservationFrameRow` (`observation_frames`): Frame-by-frame proctoring evidence with `pts`, timebase, `frame_sha256`, flags (`multiple_persons`, `phone_detected`, `phone_ownership`), pose metrics, uncertainty, and full `JSONB` details.
- **Database Migration (`0016_visual_observations.py`)**:
  - Tables `observation_sessions` and `observation_frames` with composite foreign keys to `attempts_attempts(institution_id, id)`.
  - Forced Row Level Security (`ALTER TABLE ... FORCE ROW LEVEL SECURITY`) with `institution_id::text = current_setting('np.institution_id', true)`.
  - **Monotonic Progression Trigger** (`np_guard_observation_session_monotonic`): Raises exception if an `UPDATE` reduces `last_pts` or `frame_count`.
  - **Immutability Trigger** (`np_guard_observation_frame_immutable`): Strictly blocks any `UPDATE` or `DELETE` operations on `observation_frames`.
- **Decoupled Ports & Admission (`ports.py`, `neuroproctor.modules.attempts.observation_access`)**:
  - Protocol `AttemptScopePort` implemented by `SQLAttemptObservationAccess`, verifying role assignments (`invigilator`, `admin`, `proctor`, or candidate student) within the active institution.
- **Repository (`repository.py`)**:
  - Monotonic PTS verification against session `last_pts` before frame ingestion.
  - Ingestion updates session `last_pts` and `frame_count` atomically.
  - Accurate summary duration calculated directly from frame timebase rational (`(max_pts - min_pts) * timebase_num / timebase_den`).
- **REST Endpoints (`router.py`)**:
  - `POST /api/v1/observations/attempts/{attempt_id}/sessions`: Create or retrieve observation session.
  - `GET /api/v1/observations/attempts/{attempt_id}/sessions/{stream_id}`: Fetch session status.
  - `POST /api/v1/observations/attempts/{attempt_id}/sessions/{stream_id}/frames`: Ingest batch of frame observations.
  - `GET /api/v1/observations/attempts/{attempt_id}`: Query frames bounded by `start_pts`, `end_pts`, or flag filters.
  - `GET /api/v1/observations/attempts/{attempt_id}/summary`: Aggregated frame metrics, anomalies, and exact duration.

### 2. Synthetic Inference Adapter (`adapters.py`)
- Provides deterministic CPU inference modes for local testing and contract verification without requiring GPU hardware or live neural network weights:
  - `contract_only`: Default minimal observation with uncertainty = 1.0.
  - `normal_candidate`: Single person centered, forward gaze, no prohibited objects.
  - `multi_person`: Primary candidate plus second person detected.
  - `phone_visible`: Phone detected with `UNKNOWN_OWNERSHIP` attribution.
  - `looking_away`: Yaw angle >= 35.0 degrees, `LOOKING_LEFT` / `LOOKING_RIGHT`.

## Technologies and Implementation Details

- **Backend**: Python 3.12.14, Pydantic 2.14.0, SQLAlchemy 2.0.44, FastAPI 0.133.0, Alembic.
- **Database**: PostgreSQL 16 with Row Level Security, composite unique keys, and procedural PL/pgSQL immutability/progression triggers.
- **Contracts**: OpenAPI 3.1.0 (`packages/contracts/api.openapi.json`) and TypeScript types (`apps/web/src/services/generated/api.d.ts`).
- **Media Scope**: Strictly video-only. All microphone, audio, and speech processing remains decommissioned.

## Tests, Verification and Outcome

### 1. Unit Tests (`apps/api/tests/observations/`)
- `test_contracts.py` (11 tests): Bounding box validation, normalization, string-to-UUID parsing, frame observation validation, and summary schemas.
- `test_adapters.py` (5 tests): Synthetic inference adapter modes (`contract_only`, `normal_candidate`, `multi_person`, `phone_visible`, `looking_away`).
- `test_repository.py` (4 tests): Attempt lifecycle prerequisites, session creation, monotonic PTS rejection, and frame batch persistence.
- Result: **20 passed in 0.45s**.

### 2. Database & API Integration Tests (`apps/api/integration_tests/test_observation_database.py`)
- Executed via `scripts/authorization_integration.py --mode observation` in a disposable PostgreSQL database.
- Full Alembic migration round-trip verified: `upgrade head` -> `downgrade base` -> `upgrade head` with zero residual tables on downgrade.
- Verified:
  1. `relrowsecurity` and `relforcerowsecurity` active on `observation_sessions` and `observation_frames`.
  2. Monotonic session guard trigger blocks decrement of `last_pts`.
  3. Frame ingestion of batch frames with PTS monotonicity.
  4. Non-monotonic frame ingestion (PTS <= last_pts) rejected with HTTP 422 `PTS_NOT_MONOTONIC`.
  5. Frame immutability trigger blocks direct SQL `UPDATE` and `DELETE` on `observation_frames`.
  6. Querying frames by time range (`start_pts`, `end_pts`).
  7. Observation summary metrics and duration arithmetic (0.033s for 33ms window).
  8. Cross-tenant isolation blocking foreign tenant access.
- Result: **1 passed in 3.31s**.

### 3. Boundary, Health, and Static Analysis
- `tests/test_module_boundaries.py`: 1 passed (strict boundary rules, zero illegal imports).
- `tests/test_health.py`: 7 passed (OpenAPI synchronization verified).
- `mypy src/neuroproctor/modules/observations`: **Success: no issues found in 7 source files**.
- `npm test -- --run` in `apps/web`: **109 passed across 18 test files**.
- `npx tsc --noEmit` in `apps/web`: **Clean type check, 0 errors**.

## Academic Notes

Software contracts, forced RLS persistence, and deterministic CPU test adapters are verified on branch `feature/antigravity-software`. Deep learning model training (bounding box detectors, 3D head pose estimators, tracking re-ID), weight checkpoints, and real-world benchmark evaluations (AP50, AP75, mAP, IDF1) remain assigned to Codex under the dedicated ML track. Observations recorded by this infrastructure constitute technical evidence only and must never be construed as autonomous cheating determinations.
