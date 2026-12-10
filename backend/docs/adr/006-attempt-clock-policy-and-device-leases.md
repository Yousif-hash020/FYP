# ADR 006 — Attempt authority, clock, policy and concurrent-device recovery

Status: implemented; Sprint 06 full verifier pending. Institutional approval pending.

One Attempts record per institution/exam/current student; student/tenant come from
current OIDC-backed application principal, never join JSON. Natural-key idempotent
join and tenant write lock prevent duplicate attempts. Command UUID plus exact
action/actor/payload hash detects conflicting replays; current rights are checked
before replay. Return current authorized state, not a cached privileged old response.
Expected revision rejects concurrent conflicting operations. Same start command
does not create another attempt/start timestamp/event/audit mutation.

Current Exams adapter checks enrollment or both staff role and explicit business
assignment; institution invigilator role alone is insufficient. Manager oversight
requires current exam management rights. Directory exports active self-student
eligibility, no support details/diagnoses. Scope resolver delegates actual exam
resources and Attempts-owned nonfinal attempt IDs; generic roles do not create
business assignment. Same shared authorized unit of work and forced RLS, no imports
of other owners' persistence rows. Reads are current-authorized/audited; all writes
have exact Origin/session-bound CSRF and shared bounded mutation rate.

Server UTC controls check-in (30 minutes before start), start/deadline, acknowledgements
and history. These are development bounds, not university approved scheduling/SLOs.
60-second heartbeat gap is DISCONNECTED, 300 seconds INTERRUPTED, never misconduct.
Read DTO exposes persisted `state` and clock-derived `effective_state` explicitly;
GET never mutates or pretends background workers ran. Next successful authorized
command materializes applicable clock transition atomically. End-of-window becomes
ENDED, not SUBMITTED or a grade. No background scheduler/answer collection yet.
Interrupted recovery requires assigned oversight, does not extend the deadline.

READY means workflow readiness only, NOT identity/liveness verification. Exact
current immutable policy version must be acknowledged before ready/start. Changed
pre-start policy invalidates readiness until new acknowledgement. Acknowledgements
have composite attempt/exam/student/policy FKs and server UTC; they are not consent
or an institution-approved lawful basis. Standard and supervised paths are disclosed;
supervised alternative requires explicit assigned-staff/authorized-manager approval.
No medical data, media or biometrics are collected. All model coverage NOT_ANALYZED.

Single session/device lease: hash of opaque high-entropy server session plus ephemeral
client UUID. UUID is not authority or a physical-device/anti-spoof guarantee. Same
UUID with different authenticated session is denied; second devices cannot silently
take over. Authorized recovery clears holder and advances generation; old generation
cannot operate. Page reload loses ephemeral UUID and may need supervision. No
hardware fingerprint, cookie storage, localStorage, URLs or raw session in DB/logs.
Frontend heartbeats every 20 seconds only after this page acquired its lease; user
reported disconnect stops that loop. Browser background throttling can cause genuine
uncertainty and oversight; do not claim exam control or student blame.

At most 2,398 routine command receipts, with two reserved finalization slots, bounds
workflow history and retries within the eight-hour maximum schedule. Replays reuse
receipts; heartbeats do not append state changes or increment state revisions.
Shared 30/minute mutation budget is still enforced. No input chooses server states,
actor, time, policy approval, exam tenant or trusted monitoring results.

Migration 0007 owns four tables. Forced RLS, unique tenant/exam/student, composite
FKs, immutable anchors/final-state trigger and append-only acknowledgement/history/
receipt triggers; runtime has only specified mutable columns and no DELETE/DDL.
Schema owner/superuser can still alter DDL, so this is not tamper-proof certification.
Downgrade destroys Attempts data, preserves Authorization audit and historical role
rows; only rehearsed disposable DBs, not encrypted backup/restore proof. Future
governance/deletion/recording/inference/media services retain their owning sprints.

Actual desktop/mobile browser gates use trusted synthetic server sessions, API and
PostgreSQL plus an independent real Keycloak regression. No institution provisioning,
model quality, live monitoring, production capacity or deployment readiness claim.
