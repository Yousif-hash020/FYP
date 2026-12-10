# Bounded camera observation dispatch

Latest 2026-10-29 Pakistan-time acceptance now includes the **actual private recorder**, encrypted S3 bytes and browser evidence playback. Four automatic-worker/recorder lifecycle cases pass together; a completion/replay repeat passes after actual SFU recreation. Genuine disconnect requires a fresh authorized recording/worker binding; stale publication is rejected. All outputs remain NOT_ANALYZED and default dispatch stays disabled. [Current real-service evidence](SPRINT25_RELEASE_VALIDATION.md). The test-double limitations in the earlier checkpoint below no longer describe the new real-recorder cases.

The optional monitoring application now starts a camera worker from the existing
authorized camera-recording command. Ordinary API startup leaves this adapter
disabled. Every output remains `NOT_ANALYZED`; no detector is enabled or admitted.

```mermaid
flowchart LR
  A[Authenticated camera recording command] --> B[Recording policy and tenant checks]
  B --> C[Private recorder accepts command]
  C --> D[Bounded camera dispatcher]
  D --> E[Server selects current viewer grant]
  E --> F[Camera authority rechecks session and publication]
  F --> G[Native camera-only subscriber]
  G --> H[Protected unavailable observations]
```

The browser cannot supply a worker identity, publisher, room, track SID, model or
worker token. The media owner selects a current viewer grant matching the real
actor, session fingerprint, tenant and attempt. The existing authority then
independently rechecks staff eligibility, the student's publishing lease, current
camera SID, recording permission and deadline. Protected storage still rejects
public appends, changed worker bindings and unqualified positive outputs.

At most two jobs run per application process. Replaying an accepted command
reuses its active task. Admission and execution have a 35-second outer deadline;
the existing worker capability and recording deadlines can end them earlier.
Recording Stop/delete cancels the matching task after the recording owner has
authorized the command. Viewer revocation, logout, publisher loss and expiry
retain their existing authority checks. Shutdown waits at most five seconds for
tasks and retains independent durable guard eviction. A task cancelled before
its first step also releases its capacity reservation.

Recorder refusal prevents camera dispatch. Capacity/admission failures do not
turn an accepted recording into a claimed analysis success: its public analysis
status remains `NOT_ANALYZED`, and private failures are counted and logged without
exception text or credentials. The evidence domain calls an owned observation
port; composition with the camera implementation lives in the application factory.

The adapter supports one bounded recording and its current grants. It does not
resume jobs after process restart or reuse stale authority on reconnection. A
completed worker binding cannot be reassigned; a fresh authorized recording is
required. This is a single-process local adapter, not a distributed job queue.

## Configuration

`monitoring.api:create_app` injects the native runner into the normal API factory.
It requires working identity, media, recording keys, private recorder and
observation configuration. Missing prerequisites fail startup. Use the existing
isolated monitoring Python; the ordinary API environment imports no optional
monitoring, NumPy, OpenCV or PyTorch modules.

After those prerequisites are configured in the existing private environment:

```powershell
.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe scripts/serve_local_api.py --camera-monitoring
```

The default `scripts/serve_local_api.py` command retains ordinary API startup.
The current local host uses that default and does not enable camera dispatch.
No model/framework installation, dataset acquisition or training is performed by
either launcher. Deployments must provide the isolated runtime and private recorder
through their own reviewed configuration; this command is not production acceptance.

## Verified results and limits

The assembled real API factory, actual evidence dispatcher request, server-selected
camera authority, native RTC worker and PostgreSQL observation path pass two
focused cases: viewer revocation and recording Stop. Each stores two unavailable
camera observations. Both reject student/foreign-tenant commands and public frame
appends, deny positive publication, avoid duplicate workers on replay, and verify
worker absence at the SFU after cleanup. Recorder refusal starts no camera task.

Private recorder HTTP acceptance is an explicit transport double. These cases do
not produce or verify recording bytes. Native publications replay the existing
upstream demo; no physical hardware, source-media release rights, actual Keycloak
login in these cases, model inference or accuracy is attested. The revocation case
also checks its final camera-only subscription receipt; an intentionally cancelled
Stop task has no final transport receipt and is recorded as such.

The API suite passes 682 cases with one existing Windows symlink skip. Six dispatch
unit cases cover capacity, deduplication, cancellation before execution, safe error
handling, source filtering and failed configuration. Thirteen health probe cases
and four real PostgreSQL/HTTP health cases cover configured readiness, connection
refusal, Redis ACL denial, timeouts, redirects and sanitized output. Counts overlap
the main API suite and must not be summed into an invented unique total.

[Structured results and commands](../../ml/reports/sprint25-operational-integration-20261028.json)
and [Sprint 25 evidence](../progress/evidence/SPRINT_25.json) retain the failures
separately. Models and full Sprint 25/release acceptance remain unapproved.
