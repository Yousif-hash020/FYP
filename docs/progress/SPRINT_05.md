# Sprint 05 — Exam and Policy Management

Owner: Exams. Status: PASS. Dependency: Sprint 04 PASS (`4e27c990`),
evidence checkpoint `57b3f60`. Synthetic development data only.

## Design before implementation

Exams owns schedules/course/tools, immutable monitoring-policy versions, enrollment
and explicit invigilator assignments. Directory supplies only same-tenant active
student/staff eligibility and bounded roster IDs through a typed adapter port.
Authorization supplies current principal/role eligibility, validated domain scopes,
minimal audited assignment operations and atomic domain audit. No imports of other
domains' persistence rows. Shared authorized transaction retains atomic writes/RLS.

API `/api/v1/exams`: capped list/create/detail/update, policy history/update,
individual enrollment and bounded roster enrollment, invigilator assignment/removal,
publish/close. Strict DTOs forbid tenant/status/version/actor mass assignment.
Expected revisions prevent silent overwrites. Dates require an explicit timezone,
normalize to UTC; half-open intervals permit adjacent exams, not overlapping student
or invigilator enrollment. Duration 1 minute–8 hours is a development resource bound,
not an approved university policy. Draft/published/closed transitions are server-only.
Published schedule/enrollment frozen; policy version changes allowed only before
start. Closing is an authorized terminal action, not a misconduct/grade decision.

Publish requires future schedule, 1–100 eligible students, and at least one eligible
assigned invigilator. Eligibility is rechecked from current profile and security
status/roles; roster/category alone cannot authorize. Imports are atomic; empty,
archived, oversized or partially ineligible roster rejected, never silently filtered.
Invigilator assignment requires an active staff profile with existing institution
invigilator role and creates only the matching exam scope. Removing assignment
revokes that narrow scope atomically. Generic scope grants resolve real same-tenant
nonclosed exams; invented/foreign scopes fail. Assigned views require both current
exact role and current domain assignment, never institution role alone.

Migration 0006 owns four tables (exam, policy versions, enrollments, invigilators),
tenant/composite FKs, checks, indexes, forced RLS. Runtime policy SELECT/INSERT only
with append-only trigger; exam UPDATE and membership DELETE narrowly granted.
Downgrade destroys Exams data; rehearse disposable DB only, never production, and
do not confuse migration rehearsal with backup recovery. No async jobs yet.

Frontend replaces the obsolete SessionManagement adapter within existing visual
system and adds authorized assigned-exam detail; generated types/cookie CSRF only.
No media, real monitoring, trained model or disciplinary authority is claimed.
Camera/screen/mic policy flags describe disclosed future capture; mic defaults off.
Policy includes supervised alternative and coverage disclosure. Human-approved
privacy/monitoring rules remain external release gates.

## Mandatory verification plan

Strict timezone/interval/boolean/Unicode/extra-field unit tests, OpenAPI/generated
types, persistence boundaries, all-route unauthenticated/role/tenant negatives;
current eligibility and assignment removal; enrollment/assignment schedule conflicts;
stale edit/publish races; policy history immutable and audit-failure rollback; RLS
pool reuse/runtime grants; real API/PostgreSQL browser desktop/mobile flows and
style snapshots; measured bounded synthetic reads; full build/regression/security,
seven images/three IaC/license scans and migration up/down/up before PASS.

Threat delta: publication CSRF/mass assignment, invented scope escalation, stale
roster/identity, schedule double booking, invigilator visibility without assignment,
policy history tamper, cross-institution IDOR, unbounded roster reads. All deny by
default. Institutional schedule/monitoring approval and operational access remain
external. No Sprint 06 work until complete Sprint 05 evidence checkpoint.

## Interim repair record (not PASS evidence)

First lint/type checks found one overlong migration string, a DTO status annotation
and a method named `list` shadowing the built-in type. All repaired without suppressions.
First unit command was incorrectly run from workspace root, loading the ignored local
development `.env` into identity tests; rerun from the task runner's API working directory.
The expanded role/action matrix also needed explicit expected permissions for new
`EXAM_READ`; existing negative tenant/status checks are retained for every new case.

First full PostgreSQL diagnostic: 45/46 passed, including all 14 new Exams checks;
two mobile directory browser checks stalled waiting for page load. The inherited
external Google Fonts stylesheet failed a separate bounded network probe. Self-host
the same five font families and weights using exact Fontsource 5.3.0 OFL-1.1 packages,
with no browser Google Fonts requests. Rerun all browser flows; do not extend timeouts,
skip failures or claim this diagnostic is a PASS. Generated policy response requires
explicit schema_version in the UI default; fixed TS type errors with generated types.

Successful intermediate checks: 194 API units, 24 frontend units, 51 real PostgreSQL
checks and directory/exam browser 6 each; migration 0001–0006 up/down/up; strict
types/builds/contracts/provenance; Bandit, pip/npm and secret scan zero findings;
72 Python/413 JavaScript license inventory. Added an exact-exam student-scope check
and repaired SQL predicate typing (no Python bool/SQL expression mixing); rerun 52
PG checks and complete clean-revision verifier before acceptance. Original font
notices are bundled in full, not just SPDX labels. Visual screenshots now wait for
mutation completion, not transient disabled buttons. A paginated selection review
repaired old-offset response handling using the current detail request generation.

Final pre-checkpoint PG suite reran 52/52 successfully, including real browser suites
6/6 each and all scoped student/admin/current assignment, roster bounds and history
checks. `test-load` measured four real-PG paths successfully. No production capacity
or PASS evidence yet; the committed revision must pass the complete verifier.

First full verifier on `cf05f5b3060b97d8f6bacaaebfc43d5fa38f7096` failed at Docker
web `npm ci` with ECONNRESET. Prior local gates/16 route E2E passed, but this revision
is NOT accepted sprint PASS/evidence. Use a bounded npm fetch retry and BuildKit cache
(same locked integrity checks, TLS and mandatory audit) and rerun the full gate.
Review also requires explicit publication/schedule rejection for over-limit stored
membership, rather than validating only a capped query prefix. Add both student and
invigilator database regression cases before the new repair checkpoint.

The repaired Docker builder completed locked install/build successfully (141.5 s
install plus build/export), with zero npm audit findings. A separate bounded
container registry probe returned HTTP 200. No insecure registry/TLS overrides.
Two new cap tests correctly rejected publication/schedule but the first diagnostic
process loaded before the AuditRow import repair, so its final audit assertions
failed with NameError. Restore that fixture import, rerun all 54 PG tests and
the complete verifier; never count partial assertion success as a test PASS.

Fresh repaired PG regression: 54/54 passed; strict types/format/lint passed. Both cap
cases assert no publication audit, unchanged draft state and unchanged revision.
Proceed to a new stable repair SHA and full regression/security run. Do not reuse
the failed `cf05f5b` verifier or claim a university capacity measurement.

## Verified engineering evidence

Full `python scripts/tasks.py verify-sprint --sprint 05` exited 0 at
2026-10-10T17:10:52.108024Z against unchanged repair revision
`47b5a3984f32d06cecb5d3f4f9200e57b01a4a18`. Evidence JSON records 47 successful
commands, report hashes, seven image identities and immutable local archives.
The earlier failed revision and diagnostic failures are not accepted evidence.

- Format, lint, strict types, API/web builds, generated OpenAPI drift, frontend
  provenance and persistence boundaries passed.
- API units 194/194, web units 24/24, PostgreSQL integration 54/54 (including two
  actual-browser wrappers), directory browser 6/6, Exams browser 6/6, route/auth
  browser 16/16 and independent real Keycloak PKCE browser 2/2. No skipped cases.
- Disposable migrations 0001–0006 upgrade/downgrade/upgrade passed. All 15 Exams
  methods have unauthenticated/current-role negatives; tenant/CSRF/revision,
  schedule conflicts, immutable policies, scoped eligibility, revoked assignments,
  concurrent publish, stored membership caps, audit rollback and runtime RLS passed.
- Bandit, pip/npm audit and secret checks: zero findings. Seven image/three IaC
  scopes: zero critical/high blocking findings. Licenses inventoried: 72 Python,
  413 JavaScript entries; institutional redistribution/legal approval remains open.
- Fifty synthetic audited Exams ASGI reads, concurrency 5, two DB connections:
  zero failures, P50 129.39 ms / P95 383.21 ms. Directory: 50 reads, zero failures,
  P50 105.27 / P95 120.76 ms; 50-row atomic import 760.47 ms. Authorization:
  P50 70.68 / P95 131.66 ms. These exclude network and do not prove capacity/SLOs.
- Redis and API-recreation/proxy recovery passed; 50 unauthenticated proxy requests
  had zero failures, P50 79.34 / P95 248.43 ms. Local containers stopped without
  deleting persistent development volumes.
- Latest Exams desktop/mobile and affected access/directory screenshots inspected;
  original black/glass/chamfer style and original self-hosted font families remain.
  Synthetic-only data and explicit no-analysis/no-live-media notice are visible.

Affected components: Exams models/repository/router/scope adapter, Directory
eligibility port, Authorization narrow eligibility/scope/audit ports, migration
0006/runtime grants, generated contracts, original Sessions view/typed adapter,
font assets/notices/CSP, API/DB/browser tests and task/evidence automation. ADR 005
records atomic ownership, current assignment and history decisions; runbook documents
non-data-preserving rollback and bounded local operation.

All weights remain missing. No media, recording, inference or actual model behavior
is asserted; no university data, training, paid services or production deployment.
Human monitoring/privacy/IdP/licensing/security/capacity/production gates remain open.
Proceed automatically to Sprint 06 after this evidence checkpoint.
