# NEUROPROCTOR — FIX RTC RELIABILITY AND COMPLETE SPRINT 25

Continue working inside the existing NeuroProctor FYP repository.

Current reported state:

- Protected camera-worker authorization implemented.
- AI observation storage implemented.
- Database migration 0026 applied after backup.
- Permission tests passing.
- Tenant-isolation tests passing.
- Revocation tests passing.
- LiveKit RTC initially worked but became unreliable after recreation.
- AI models remain disabled pending independent validation.
- Sprint 25 remains active.

## PRIMARY OBJECTIVE

Identify and permanently fix the LiveKit RTC reliability issue.

Do not close Sprint 25 until its applicable acceptance criteria and end-to-end tests are verified.

## 1. Investigate the RTC failure

First determine exactly what "recreation" means in the current failure scenario: Docker/container recreation, LiveKit room recreation, participant reconnection, application restart, or another lifecycle operation.

Inspect actual logs, code and configuration.

Investigate:

- LiveKit server startup and health.
- Docker container lifecycle and network configuration.
- WebSocket signaling.
- ICE candidate negotiation.
- STUN/TURN configuration.
- UDP/TCP connectivity.
- Room creation and cleanup.
- Participant identity conflicts.
- Expired or invalid access tokens.
- Camera-worker authorization.
- Revoked permissions.
- Student and invigilator subscriptions.
- React connection lifecycle and cleanup.
- Backend connection configuration.
- Stale room or session state after restart.
- Race conditions during service initialization.
- Browser media permissions.

Determine the root cause with logs and reproducible evidence.

Do not merely increase timeouts or add arbitrary delays without identifying the underlying problem.

## 2. Preserve existing completed work

Do not remove, revert or bypass:

- Camera-worker authorization.
- Tenant isolation.
- Revocation logic.
- AI observation storage.
- Migration 0026.
- Existing database backups.
- Existing exam/session lifecycle.

Do not rerun destructive database operations.

Preserve existing data and unrelated uncommitted changes.

## 3. Fix compatibility and lifecycle issues

Repair whichever components are responsible:

- LiveKit configuration.
- Docker Compose.
- Backend token issuance.
- Room lifecycle management.
- Participant reconnection.
- Media worker initialization.
- Frontend WebRTC state management.
- Stream subscription and cleanup.
- Service startup dependencies.
- Connection failure handling.

Keep authorization and tenant boundaries intact.

Do not disable security checks to make RTC work.

## 4. Run repeatable RTC tests

Test:

1. Fresh application startup.
2. Student joins an exam room.
3. Webcam publishes successfully.
4. Invigilator receives the webcam stream.
5. Student screen sharing continues working.
6. Student disconnects and reconnects.
7. Invigilator disconnects and reconnects.
8. Room closes and is recreated.
9. LiveKit container restarts.
10. Relevant Docker services are recreated.
11. Multiple authorized participants connect.
12. Unauthorized participants are rejected.
13. Revoked camera-worker access remains revoked.
14. Media works correctly after backend restart.
15. No duplicate participants, stale tracks or orphaned workers remain.

Repeat the critical connect/disconnect/recreation cycle at least 10 times in the available test environment.

Record each pass/fail result and corresponding logs.

## 5. Verify AI integration without enabling unvalidated models

The AI models must remain disabled until independently validated.

However, test the complete observation pipeline using deterministic synthetic test events where appropriate:

- Authorized camera-worker identity.
- Correct exam-attempt association.
- Observation persistence.
- Tenant isolation.
- Revocation.
- Event retrieval.
- Dashboard delivery.
- Cleanup.

Clearly distinguish synthetic integration tests from real model inference.

Do not claim that phone/person/head/gaze AI is operational merely because synthetic observation storage passes.

## 6. Complete Sprint 25 validation

Run relevant:

- Backend tests.
- Frontend tests.
- PostgreSQL integration tests.
- Keycloak authorization tests.
- LiveKit media tests.
- Camera-worker tests.
- Database migration checks.
- Security regression tests.
- Browser end-to-end tests.

Repair regressions caused by your changes.

Do not mark skipped tests as passed.

## 7. Final documentation

Update:

`docs/ai/AI_FINAL_INTEGRATION_STATUS.md`

Also update the existing Sprint 25 progress and evidence documents.

Include:

- Exact RTC failure root cause.
- Files changed.
- Fixes implemented.
- Test commands.
- Actual RTC reconnect/recreation results.
- Permission and tenant-isolation test results.
- Migration status.
- Remaining blockers.
- AI model enablement status.
- Current Sprint 25 completion status.

## FINAL INSTRUCTION

Fix the actual RTC reliability issue, verify repeated room and service recreation, preserve all security protections, and complete applicable Sprint 25 acceptance tests.

Keep unvalidated AI models disabled.

Do not declare Sprint 25 complete unless the real end-to-end system and required regression tests pass.

Produce actual testing evidence, not only an implementation summary.