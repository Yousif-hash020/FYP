# Sprint 06 — Exam attempt and check-in lifecycle

Owner: Attempts. Status: PASS. Dependencies: Sprints 01–05 PASS;
Sprint 05 evidence checkpoint `132719d`, verified implementation `47b5a398`.
Synthetic development only; no media capture or identity/model verification yet.

## Design before implementation

Attempts owns one attempt per tenant/exam/student, append-only policy acknowledgements,
transition history and bounded idempotency receipts. Typed Exams access adapter exports
only published schedule/current policy and current enrollment/explicit invigilator
eligibility; Directory supplies active student eligibility without PII/support details.
Authorization owns current roles/status, owner/student permission and staff oversight.
Shared authorized transaction makes changes, acknowledgement and audit atomic; no
cross-domain row imports. Tenant write serialization protects revocation/start races.

State machine: CREATED → CHECK_IN → READY → ACTIVE → SUBMITTED/ENDED. Network loss
produces DISCONNECTED, prolonged uncertainty INTERRUPTED; it is not misconduct or
automatic submission. Recovery restores the same attempt and previous stage, within
the server-controlled exam window. Server UTC, not a supplied browser clock, controls
check-in/start/deadline. Grace durations are engineering defaults, not institution
policy/SLO claims. Final states are immutable. No answers/grading domain in this sprint.

Policy acknowledgement records exact current immutable version, actor and server UTC;
changing pre-start policy invalidates readiness until acknowledged again. Supervised
alternative can be requested without diagnoses and approved by currently assigned
staff. READY is workflow readiness, never verified identity/liveness. Model coverage
explicitly NOT_ANALYZED; capture remains absent until owning media sprints.

Concurrent-device decision: single session-bound/device lease per nonfinal attempt.
Store a one-way session fingerprint, never cookies/tokens. Client device UUID is only
a conflict discriminator, not authority. A second device/session cannot silently
take over; assigned oversight may release the lease with an audited recovery action.
Lease generations invalidate old devices. No fingerprinting of browser/hardware.

API: enrolled student eligible-exam list and self-only join; scoped attempt list/detail,
student check-in/acknowledge/ready/start/heartbeat/disconnect/rejoin/submit; assigned
staff alternative approval/recovery/end. Strict action DTOs, expected revisions,
opaque command UUID idempotence and payload hashes; no client state/owner/tenant/time.
Same idempotency key with different action/body rejects, current authorization checked
before any replay. Bounded receipt/history growth and heartbeat budget; CSRF all writes.

UI: new student attempt view and assigned staff oversight within existing black/glass/
chamfer design, generated typed cookie client, safe errors/loading, UTC and coverage
disclosure, no permission requests or simulated monitoring. Desktop/mobile snapshots.

Migration 0007: tenant/composite exam/principal/policy FKs, unique owner/exam,
forced RLS, state/revision/generation checks, append-only history/ack/receipt; runtime
has no DELETE/DDL/history UPDATE. Disposable up/down/up; down destroys Attempts data,
not audit/scoped role history, and is not backup/restore.

Threat delta: duplicate/concurrent starts, forged policy version/time/state/owner,
cross-student/tenant join/detail, stale eligibility/assignment/lease, retry poisoning,
receipt/heartbeat exhaustion, student-issued oversight and hidden capture. Deny by
default, immutable audit and safe database outages. No punishment from dropouts.

## Verification plan

Unit state/DTO/time/replay/lease contracts; generated OpenAPI and persistence boundaries;
real PG all-route unauthenticated/role/owner/tenant/CSRF/rate negatives; duplicate join/
start/reconnect, current revoked status/role/enrollment/staff, effective policy changes,
alternative approval, simultaneous devices, deadline handling, audit rollback, pooled
RLS/runtime grants; actual API/PG desktop/mobile browser flows, measured bounded
synthetic reads and resilience; complete regression/build/image/IaC/license/security
gates before PASS. No external model evaluation or production capacity claims.

## Interim diagnostics (not PASS evidence)

First unit collection found a duplicate `test_contracts` module basename in the new
test directory. Added its package marker; no tests removed/skipped. Fresh units
221/221 passed. First lint/type diagnostics identified long SQL strings, null path
narrowing, explicit test list types and a too-broad exception assertion; repaired
with split strings, NoReturn helper, proper annotations and SQLAlchemyError checks.
Scripts must be formatted from workspace root (their existing Ruff settings), not
the API working directory; accidental different formatting was corrected and only
intended script changes remain. Initial TS check found optional generated allowed
tools; safe optional access repaired it. Web units 29/29 passed; strict types/builds
passed. Earlier targeted API/PG diagnostic 66/66 passed, then actual Attempts desktop/
mobile workflow/supervised approval browser wrapper passed in expanded run. Visual
review found screenshots at a clicked button's scroll position; reset the preserved
layout scroll container before screenshots, no UI redesign or test suppression.

Additional same-session/device spoof, all-write CSRF/origin, bounded receipt/final
reservation and rate-limit regressions must run in the next fresh process; an active
diagnostic process had loaded tests before these additions. All final security gates
and stable committed full verifier remain pending. No Sprint 07 advancement yet.

Expanded diagnostic 67/67 passed with actual Attempts/Directory/Exams browser suites
6 each. New all-write CSRF/origin and same-device/new-session cases passed in the
following expanded run; its rate-limit assertion used the wrong generic code instead
of the existing `ACTION_RATE_LIMITED`. Source assertion corrected, no limit weakened;
the already-loaded process must finish/report its failure then fresh regression run.
Visual review also updates the attempt list from successful state transitions so it
does not display stale CHECK_IN while detail is ACTIVE. Full gates remain pending.

Fresh corrected PG regression completed 69/69 (including all three actual browser
wrappers, 6 browser checks each), 0001–0007 up/down/up. API units 221/221 and web
29/29 reran; strict lint/type/build and contracts/source boundary passed. Bandit,
pip/npm and secret scans zero findings, licenses 72 Python/413 JS. Snapshot paint
review adds two animation-frame waits after resetting the existing scroll container
and disables screenshot-only animations; production UI animation/styling unchanged.
These remain diagnostics, not a committed-SHA full security verifier PASS.

`python scripts/tasks.py test-load` passed 5/5 real PostgreSQL measurements (64
non-load cases deselected, not waived from mandatory full regression). Complete
implementation checkpoint and stable-SHA verifier next; source must remain frozen.

## Accepted full verification

`python scripts/tasks.py verify-sprint --sprint 06` exited 0 at
2026-10-10T17:52:19.989375Z on unchanged implementation revision
`672d9d42136a3add47bcb00cd62695eba46884f2`. The historical diagnostic pending
statements above are superseded by this completed gate, not reused as PASS evidence.
`python scripts/capture_evidence.py --sprint 06` captured 48 successful commands,
artifact hashes, image IDs and immutable local archives in
`docs/progress/evidence/SPRINT_06.json` before changing HEAD.

Passed: formatting/lint/types/build; API units 221, web units 29; all six OpenAPI
contracts/generated types and source boundaries; real PG integration 69 (includes
three actual API/browser wrappers); Attempts/Directory/Exams browser 6 each;
route/auth browser 16 and independent real Keycloak browser 2. No mandatory test
skipped. Migration 0001–0007 up/down/up passed on disposable synthetic DB;
least-privilege runtime, RLS, immutable history, audit rollback, all-write CSRF/
Origin, current rights-before-replay, device/session conflict, lease generation,
deadline, supervised alternative, same-attempt recovery and bounded receipts/rates
passed. Redis/API/proxy recreation recovered. Bandit/pip/npm/secret scans zero
findings; seven images and three IaC scans zero critical/high; license inventory
72 Python/413 JS (institutional legal acceptance remains pending).

Measured 50 audited Attempts ASGI reads, concurrency 5/pool 2: zero failures,
P50 104.28 ms/P95 192.31 ms. Exam reads 85.40/110.65 ms; Directory reads
79.04/85.11 ms; Authorization reads 70.83/202.36 ms. Network latency excluded.
Bounded 50-row Directory import 472.51 ms. Proxy unauthenticated 50-request
measurement 55.84/152.56 ms. None establishes production media capacity or SLO.
Latest desktop/mobile Attempts and affected retained views visually reviewed;
paint settling corrected snapshot capture without changing production animation.

Implemented files: Attempts module and 0007 migration; public Exams/Directory/
Authorization ports and composition; typed attempt client/view/route/sidebar;
unit/contract/real-PG/browser tests; mandatory task/evidence support; ADR 006,
runbook, architecture/threat/compliance/progress records. READY is not biometric
assurance; all model weights remain missing, with NOT_ANALYZED coverage. No media,
recording, inference or answer persistence implemented yet. University privacy,
accessibility/recovery acceptance, independent security and deployment gates remain
external. Next: Sprint 07 Media Access after this evidence checkpoint.

User authorized a new GitHub repository and completed-sprint pushes on 2026-10-11
local date. Created private `Yousif-hash020/FYP`, authenticated exact owner using
Git Credential Manager without printing/storing tokens. Hosted Actions disabled
before upload to avoid cloud consumption; local gates stay required. Push only
accepted checkpoint history, never `.env`, local logs, weights or real data.
