# ADR 005 — Exam scopes, publication and immutable policy history

Status: accepted engineering implementation; Sprint 05 full verification passed
on `47b5a398` at 2026-10-10T17:10:52.108024Z. Institutional approval pending.

Exams owns four tables and exposes actual resource scope resolution to Authorization.
Directory's typed eligibility adapter exports only active kind and bounded roster IDs
in the current authorized transaction, never names, references or support preferences.
Authorization remains current identity/status/role authority. Owning-domain adapters
share the existing unit of work for atomic audit, profile eligibility and narrowly
scoped assignment changes; no other domain row imports. Main is the composition root.

Schedule input requires explicit timezone and normalizes UTC. Half-open intervals
allow adjacent schedules, but overlapping nonclosed student/invigilator assignments
conflict, including draft edits and final publication recheck. Tenant-wide write lock
serializes privilege and schedule changes; optimistic revisions reject stale clients.
One minute–eight hours, 100 students, 20 invigilators and bounded roster imports are
local engineering resource bounds, not measured deployment capacity or university rules.

Only institution university/exam administrators create exams; exam-scoped administrators
manage their actual resources. Invigilators need both an exact current exam role and
explicit domain assignment to read exam/policy/participant metadata. Institution role
alone does not expose exams; general authorized scope grants alone do not create
business assignment. Assignment requires active staff with preexisting institution
invigilator role; it grants only the matching exam scope, not a new institution role.
Removal atomically revokes that scope, including after publication. Missing/closed/
foreign exam scopes fail; attempt scope remains unavailable until its owning sprint.

Publication is an explicit CSRF-protected authorized server transition, never a browser
status PATCH. Recheck every enrollment's active student profile, security status and
institution or matching exact-exam student role, plus a currently eligible assigned/
exact-scoped invigilator. Exact student roles never authorize another exam.
No automatic role grants from roster/import. Published schedule and enrollment freeze;
policy changes append immutable history only before start, advancing policy and exam
revision. Current policy composite FK is deferred for atomic first creation. Runtime
cannot UPDATE/DELETE policy history; an append-only trigger also prevents ordinary
operator DML (schema owner/superuser can still disable DDL, not a certification).

Mic off by default; supervised alternative cannot be disabled. Policy flags do not
trigger capture. Coverage notice is untrusted display text, not AI results, institutional
approval or disciplinary authority. Human approved monitoring/processing and future
policy acknowledgement are separate gates. Closing is terminal exam scheduling state,
not grading or punishment. No proctoring/model quality is asserted in this sprint.

Migration 0006 down destroys Exams-owned data. It does not erase Authorization audit
or historical scoped grants. Resource owners must always resolve existence/current
lifecycle; stale UUID role rows alone are never media authority. Rehearsed only against
new disposable test DBs; real rollback requires reviewed encrypted backup/recovery.

Existing SessionManagement route uses generated contracts, cookies/CSRF, UTC labels,
admin writes/assigned read-only views and original glass/chamfer cards. Five original
font families/weights are bundled locally via exact OFL-1.1 Fontsource assets with full
notices. Browser Google Fonts dependency was removed after a failed network probe and
mobile load failures; same families, not a redesign. CSP no longer permits font CDNs.

Actual browser tests inject trusted synthetic server sessions with a real API/PG;
they are not real IdP onboarding. Independent Keycloak integration remains mandatory.
No external weights, training, real student records, paid services or deployment.
