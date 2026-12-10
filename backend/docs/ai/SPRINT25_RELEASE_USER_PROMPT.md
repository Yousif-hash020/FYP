# NEUROPROCTOR — SPRINT 25 FINAL COMPLETION AND RELEASE VALIDATION

Continue working in the existing NeuroProctor FYP repository.

## Current reported status

- 682 API tests verified.
- Four real-service health test cases verified.
- Real SFU/Redis health checks implemented.
- Automatic camera-worker dispatch implemented behind opt-in configuration.
- RTC/PostgreSQL start, replay, Stop and revocation tested.
- One existing test remains skipped.
- Recorder acceptance previously used a test double.
- AI models remain disabled.
- Automatic dispatch remains disabled by default.
- Sprint 25 is still ACTIVE.

Review the actual repository and `docs/progress/evidence/SPRINT_25.json` before making changes.

## Objective

Finish the remaining Sprint 25 implementation and release-readiness work without breaking the currently verified security and RTC functionality.

### 1. Complete real recorder integration

Replace mock-only acceptance with genuine integration tests using the existing LiveKit recording architecture.

Verify:

- Authorized recording start.
- Real LiveKit Egress execution.
- Private recording storage, including MinIO where configured.
- Correct exam-attempt association.
- Tenant isolation.
- Recording lifecycle.
- Recording stop.
- File availability.
- Integrity hashes.
- Authorized playback.
- Unauthorized playback rejection.
- Revocation.
- Cleanup.
- Failure recovery.

Use real services for acceptance evidence. Keep test doubles for isolated unit tests.

### 2. Complete AI model qualification

Inspect the already integrated phone, person, head-pose and gaze modules.

Use existing validated model artifacts and test data where available.

For phone and person detection, the minimum threshold for experimental activation is independently measured F1 >= 80%.

Report precision and recall separately.

Do not treat head/gaze heuristics as validated object detectors.

Evaluate these modules with appropriate labeled directional tests.

If models do not meet the required gates, keep them disabled and report the exact blockers.

Do not fabricate accuracy or automatically enable unqualified models.

### 3. Validate automatic dispatch

Test the complete authorized camera-worker lifecycle:

- Start.
- Stream subscription.
- Inference initialization.
- Observation processing.
- Disconnect.
- Reconnection.
- Stop.
- Revocation.
- Worker cleanup.

Verify no worker can access another tenant's stream.

Ensure default dispatch remains disabled until release configuration is explicitly approved.

### 4. Full end-to-end examination test

Verify the actual workflow:

Student starts exam → webcam connects → authorized AI worker receives frames → validated observations are stored → invigilator receives updates → authorized reviewer accesses associated evidence → recording stops → session cleanup completes.

Use deterministic synthetic observations only when clearly marked as integration tests.

Distinguish synthetic events from actual AI inference.

### 5. Debug and repair

If backend, LiveKit, PostgreSQL, recording, worker or frontend code is incompatible:

- Reproduce the error.
- Identify its root cause.
- Repair relevant services and interfaces.
- Add regression tests.
- Re-run affected functionality.
- Preserve existing permissions and tenant isolation.

Do not bypass security or replace working components unnecessarily.

### 6. Complete regression and reliability tests

Run applicable:

- API tests.
- Frontend tests.
- PostgreSQL integration tests.
- Keycloak tests.
- LiveKit tests.
- Real recorder tests.
- Camera-worker tests.
- Tenant isolation tests.
- Revocation tests.
- Browser end-to-end tests.

Investigate the existing skipped test. Resolve it if applicable; otherwise document why it remains skipped.

Perform repeated RTC and recording lifecycle tests to check reliability after service recreation.

Do not claim that mock-only tests prove real-service acceptance.

### 7. Release acceptance

Review the complete Sprint 25 acceptance criteria.

Update:

`docs/progress/evidence/SPRINT_25.json`

`docs/ai/AI_FINAL_INTEGRATION_STATUS.md`

And all relevant existing release documentation.

Record:

- Passed tests.
- Failed tests.
- Skipped tests.
- Real recorder results.
- AI model validation results.
- Permission and security results.
- Performance measurements.
- Outstanding blockers.
- Exact release-readiness status.

Do not mark Sprint 25 COMPLETE unless every mandatory acceptance criterion is genuinely met.

Do not mark AI models production-approved merely because their software integration works.

## FINAL INSTRUCTION

Complete real LiveKit recording and protected evidence playback, finish AI model qualification, execute full end-to-end security and reliability testing, and resolve all relevant compatibility bugs.

Preserve the 682-test baseline and all existing security protections.

Keep unvalidated models and unapproved automatic dispatch disabled.

Produce genuine release evidence and report any remaining blockers honestly.