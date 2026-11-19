# Sprint 25 - Final Hardening, Reproducible Release and FYP Delivery

Latest 2026-10-29 Pakistan-time checkpoint: **ACTIVE, release NOT ACCEPTED**. The existing real recorder and protected playback now pass with automatic unavailable-observation dispatch: 4/4 lifecycle scenarios plus one completion/replay repeat after SFU container recreation. Regression: 682 API / 113 frontend / 34 worker passes; one Windows symlink skip passes separately on Linux. The latest [controlling user instruction](../ai/SPRINT25_RELEASE_USER_PROMPT.md) requires literal Egress and independent AI acceptance; those gates remain unmet. [Current evidence and exact blockers](../ai/SPRINT25_RELEASE_VALIDATION.md). Prior sections below retain their earlier scope.

## Identification

Status: **ACTIVE — RTC reliability verified; full sprint acceptance pending.** Current verification date: 2026-10-28. No completion date. AI acceptance remains a separate unresolved track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4, and the [latest RTC instruction](../ai/RTC_RELIABILITY_USER_PROMPT.md). Preserve unrelated changes and data; no destructive database operations.

## Original requirements and acceptance

**Objective:** Make a verified local/authorized-staging academic release candidate with full documentation.

**Implement:** Reproducible packaging/containers, pinned dependencies, SBOM and license disclosures, least-privilege container/runtime controls, secrets/TLS/network hardening, threat-model/OWASP testing, migration and rollback, approved DAST against owned staging only, privacy/consent/accessibility/security review, integrated end-to-end exams, inference/incident/video/model-registry tests, capacity report, release notes, troubleshooting/operations instructions and FYP presentation/demo references.

**Docs required:** Finalize the repository `README.md`, per-sprint documents (01–25), model cards, datasets/license registry, GPU training reproducibility, testing evidence, diagrams/screenshots, and `docs/FINAL_PROJECT_IMPLEMENTATION_REFERENCE.md` with results, limitations, academic chapter mapping.

**Acceptance gate:** Applicable unit/integration/browser/security/reliability checks and AI acceptance data actually pass; unresolved blocks stated plainly. Local or explicitly authorized staging deployment may be tested; **production requires separate institutional/security/privacy approval** and cannot be inferred from a demonstration.

## Features and architecture

The RTC increment is implemented and verified: duplicate Docker NAT loopback candidates disabled; reviewed private Windows WSL-interface ICE/TURN override; reliable host API/independent guard startup; repeatable native and real browser lifecycle fixtures; worker revocation-race termination; server-clock capture eligibility in Start controls. Existing tenant RLS, server session/CSRF, private short-lived worker grants, protected observation storage and migration 0026 remain enforced. No public worker endpoint or model admission bypass was added. [Detailed files, root cause and commands](../ai/RTC_RELIABILITY.md).

## Technologies and implementation details

Existing pinned LiveKit server 1.13.9, Python RTC 1.2.0 and browser SDK 2.22.4 are used. API lock entries for certifi 2026.10.19 and filelock 4.2.1 use official publisher artifact hashes and pass frozen lock validation; other Python package entries are unchanged. Current frontend remediation and exact audits are in the evidence record. No new model, dataset, training or detector enablement occurred. [Dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md).

## Tests, challenges and outcome

Verified: **10/10 native container/room cycles**, **12/12 real browser lifecycle/observation-pipeline cases**, **30 PostgreSQL/media cases**, **682 API unit passes with 1 skipped**, **34 worker/monitoring unit passes**, **2 real Keycloak browser passes**, and **22 focused final hardening passes**. Counts overlap across focused suites. Native cycle probes replay existing upstream demo frames; browser lifecycle uses canvas video. The actual observation panel screenshot was inspected; it shows synthetic video and unavailable/Unknown analysis. No physical hardware, upstream media release rights or model accuracy is attested.

Existing capture and monitoring UI regressions, frontend checks and security gates are recorded with their final status in [machine-readable Sprint 25 evidence](evidence/SPRINT_25.json). Earlier failed browser/capture/security runs are retained and are not relabeled as passes. Test fixture fixes include selecting policy consent explicitly, tracking detached video elements and checking real logout response/cookie removal separately from a query parameter. The obsolete audio-era capture evidence contract now accepts only the ten actually implemented video-only cases and explicitly does not attest native permission UI or hardware.

Read-only preservation verified revision 0026, unchanged baseline table counts and the original pre-0026 backup SHA-256. No downgrade/drop/restore/volume removal was run. New synthetic test databases were upgraded and retained. The Windows symlink security test is still **skipped**, not passed.

**Full Sprint 25 acceptance: NOT ACCEPTED.** Repository-wide API lint, formatting and strict type gates now pass. Earlier findings remain archived; the current static hardening report records the fixes and their regression checks. Independent model qualification, actual recorder/monitored-runtime acceptance, qualified event/recorded-evidence/human-review acceptance and final release packaging, operational/privacy/security/capacity and academic delivery acceptance remain unresolved. Existing successful RTC evidence does not discharge these gates. No production deployment is authorized.

## Academic notes

The additional real default ICE/forced-TURN browser and PostgreSQL wrapper pass, with two student rooms, two viewers, active staff revocation and a no-TURN negative control. [Transport receipt](../../ml/reports/sprint25-default-and-turn-20261028.json) retains the actual `prflx` candidate type and separately records selected TURN metadata/policy; it does not invent a literal relay candidate classification.

Final browser/frontend/security checkpoint: **113 frontend unit passes**, TypeScript/build pass, actual Live Monitoring UI browser plus PostgreSQL wrapper pass, and configured Bandit/Python/npm/secret gates pass. Five vulnerable dependency versions were replaced by reviewed pins: certifi 2026.10.19, filelock 4.2.1, follow-redirects 1.16.2, undici 7.30.1 and zod 4.6.7. No other locked package entries changed.

The latest full native capture matrix **passes all 8 scenarios / 10 video-only cases** in one run. CDP controls permissions; devices and test-card tabs are controlled; native permission UI, physical hardware and OS indicators are not attested. The earlier 6/8 headful run and the failed unsupported headless run remain archived. Pacing now occurs before page creation, while production rate limits and capture assertions are unchanged. The original navigation termination cause was not isolated. [Final capture report](../../ml/reports/sprint25-capture-browser-v2-20261028.json). Static gates also pass: zero Ruff findings across 358 formatted files and zero strict Mypy errors in 331 source/test files. No container rebuild/DAST acceptance is inferred from source/dependency scans.

Use the linked current source/evidence for the software results chapter, and retain the unavailable model results and release blockers as limitations. The [AI status](../ai/AI_FINAL_INTEGRATION_STATUS.md) separates synthetic observation delivery from independently qualified inference. The earlier [health audit](COMPLETED_SPRINTS_HEALTH_AUDIT.md) remains historical prerequisite evidence.


Static hardening continuation: [report](../../ml/reports/sprint25-static-hardening-20261028.json)
records zero Ruff/strict type errors, 663 API passes with the same single skip,
and nine targeted real PostgreSQL passes. The assembled database health probe
now actually queries through AsyncEngine. Capability lookups remain fail closed,
privacy predicates remain SQL expressions, unexpected broadcaster faults surface,
and incident negative-test SQL uses a bound parameter. Read-only preservation
checks confirm 0026, baseline counts and the original backup remain unchanged.

SFU/Redis placeholder probes are replaced by configured HTTP/PING checks with two-second deadlines. Four real health cases pass, including refused connections and Redis ACL denial; they do not establish RTC media health or Redis cluster capacity.

Optional automatic camera dispatch is implemented and verified through the assembled API factory, native RTC and PostgreSQL. Two cases cover recorder refusal, authorized start, command replay, recording Stop and viewer revocation. Recorder HTTP acceptance remains a test double and recording bytes are not verified. Ordinary host startup leaves the adapter disabled. [Dispatch architecture/configuration](../ai/OBSERVATION_DISPATCH.md), [operational results](../../ml/reports/sprint25-operational-integration-20261028.json). Current static gates pass across 358 formatted files and 331 strict type-checked files; 682 API cases pass with the same one skip.
