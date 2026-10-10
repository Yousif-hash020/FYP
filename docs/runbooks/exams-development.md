# Local synthetic exam management

Precondition: Sprints 01–04 verified, Docker available, ignored generated development
`.env`. Local migrations only; no production credentials/data or paid infrastructure.

```powershell
python scripts/tasks.py dev
python scripts/tasks.py migrate-up
# Provision synthetic administrator using the Authorization development runbook.
# Directory profiles are separate from trusted roles. Grant student/invigilator
# institution roles explicitly; profile kind and roster do not grant them.
uv run --project apps/api python scripts/authorization_integration.py
python scripts/tasks.py test-unit
python scripts/tasks.py test-contract
python scripts/tasks.py test-load
# Commit implementation with no dirty source before the full gate:
python scripts/tasks.py verify-sprint --sprint 05
python scripts/capture_evidence.py --sprint 05
```

At `/app/sessions`, eligible institution admins create a draft with explicit local
timezone shown and UTC schedule returned. Add current student IDs or an active roster
(maximum 100), then an active staff invigilator with existing institution role. Publish
requires future schedule and rechecks all participants; stale revision/conflict errors
require refresh, never overwrite. Missing models are disclosed, not passed evaluation.
Allowed tools/monitoring flags are policy metadata only; no capture is started.

Invigilators see only actual assignments with matching current exact scope. Admins can
remove assignments after publication; API reads fail immediately after commit and UI
refresh removes stale detail. Exact role revocation also denies reads and publication;
reassign only through an explicit authorized action. Frozen enrollment/schedule requires
a new draft, not hidden live modification. Policies before start create a new immutable
version; acknowledge effective version in the future Attempts lifecycle. Mic defaults
off and supervised alternatives cannot be disabled. Closing is not academic punishment.

Migration 0006 rollback destroys four Exams tables, not directory/security/audit data.
Scoped role audit/history remains; nonexistent resource UUIDs cannot grant live access.
Never run a destructive down on university data without reviewed encrypted backup and
restore plan. Disposable migration rehearsal is NOT a backup-restore test.

`test-load` runs real-PG bounded synthetic measurements (authorization, directory,
50-row import and 50 audited exam reads), not 30-student media capacity. JUnit/JSON/logs
are under ignored `artifacts/test-results`; successful sprint evidence archives immutable
copies by verified SHA before later sprint outputs replace working reports.

Public `/THIRD_PARTY_FONTS.txt` preserves full OFL notices for self-hosted original
fonts. No browser font-CDN requests should occur. Build/security/license scans remain
required after package or container changes. No production readiness, legal approval,
model validation or authorized real monitoring is claimed.
