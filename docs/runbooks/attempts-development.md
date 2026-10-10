# Attempts/check-in local development

Synthetic records only. No real university participation, answers, biometric approval
or media collection is authorized. Model coverage NOT_ANALYZED; READY is workflow
readiness, not identity verification. No camera/screen/microphone capture in Sprint 06.

1. Start bounded local Postgres/Redis/API/web profiles using existing development
   runbooks. `uv run --project apps/api python scripts/database_setup.py` applies
   0001–0007 only in development/test with least-privilege runtime role.
2. Provision synthetic active student/staff profiles and current application roles.
   Create a future exam, enroll eligible students and explicitly assign staff;
   publish. Only currently enrolled students join self through `/app/attempts`.
3. Check-in opens 30 minutes before UTC start. Choose standard or supervised path;
   read/acknowledge exact current policy and coverage. Supervised requests must be
   approved in assigned staff oversight view. Workflow READY is not biometric proof.
4. Start requires server window/current policy and current role/enrollment. No browser
   timestamp overrides. Student can submit or report disconnection. Same attempt is
   recovered; never create a replacement attempt or infer misconduct from network loss.
5. This page sends lease-held heartbeats every 20 seconds. At 60 seconds of silence
   effective state DISCONNECTED; at 300 seconds INTERRUPTED needs assigned supervision.
   Browser throttling/network outages remain uncertain; no punitive automatic outcome.
6. Another device/session or page reload cannot silently take over. Staff may authorize
   recovery; lease generation advances. Student refreshes then rejoin claims released
   lease. Preserve last request command UUID/body for transport retry; conflicting reuse
   fails. A server state conflict requires refresh, not fabricated acknowledgement.
7. Access/status/role/enrollment/assignment removal denies even old command replays.
   API/DB outage fails closed with safe errors. Exam deadline shows derived ENDED in
   reads; next successful authorized command persists it. GET never claims a scheduler
   ran. Staff end is explicit, terminal and audited, not academic punishment/grading.

Verification: `uv run --project apps/api python scripts/authorization_integration.py`
runs actual PG, desktop/mobile Attempts/Directory/Exams browsers and disposable
migration upgrade/downgrade/upgrade. Complete stable-checkpoint gate:
`python scripts/tasks.py verify-sprint --sprint 06`. Never mark PASS on diagnostics
alone. `test-load` measures synthetic ASGI reads, not network/media/30-student capacity.

Rollback: 0007 down destroys Attempts acknowledgements/history/receipts and attempts;
not data-preserving. Never use on production. Keep reviewed encrypted backups and
external recovery acceptance before real migrations. Audit and historical scoped
assignments remain; every resource service must check current lifecycle/ownership.
Runtime role cannot delete or rewrite history/final attempts. Governance/retention
workflows arrive in their owning sprint and require approved policy.

Missing weights, university lawful basis/monitoring/accommodations, IdP/SIS access,
independent review, encryption/backup acceptance, measured hardware/network capacity,
and explicit deployment authorization remain separate university release blockers.
