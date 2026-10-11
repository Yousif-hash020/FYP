# Sprint 25 ? — Final Hardening, Reproducible Release and FYP Delivery

## Identification

Status: NOT STARTED; planning record only. Start/end: NOT RECORDED. Depends on accepted prior software prerequisites. AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4.

## Original requirements and acceptance

**Objective:** Make a verified local/authorized-staging academic release candidate with full documentation.

**Implement:** Reproducible packaging/containers, pinned dependencies, SBOM and license disclosures, least-privilege container/runtime controls, secrets/TLS/network hardening, threat-model/OWASP testing, migration and rollback, approved DAST against owned staging only, privacy/consent/accessibility/security review, integrated end-to-end exams, inference/incident/video/model-registry tests, capacity report, release notes, troubleshooting/operations instructions and FYP presentation/demo references.

**Docs required:** Finalize the repository `README.md`, per-sprint documents (01–25), model cards, datasets/license registry, GPU training reproducibility, testing evidence, diagrams/screenshots, and `docs/FINAL_PROJECT_IMPLEMENTATION_REFERENCE.md` with results, limitations, academic chapter mapping.

**Acceptance gate:** Applicable unit/integration/browser/security/reliability checks and AI acceptance data actually pass; unresolved blocks stated plainly. Local or explicitly authorized staging deployment may be tested; **production requires separate institutional/security/privacy approval** and cannot be inferred from a demonstration.

## Features and architecture

No implementation accepted for this scope in this checkout. Preserve the existing UI, modular API, forced tenant RLS, server session/CSRF and private SFU boundaries. Source/endpoints/tables/migrations for this stage: NOT IMPLEMENTED. Prior source is in [reconciliation](SPRINT_RECONCILIATION_MATRIX.md).

## Technologies and implementation details

No sprint-specific package installed or version chosen. Future components and version/access questions: [dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md). Pin and justify actual selections when implemented. No model/data acquisition or metric is recorded.

## Tests, challenges and outcome

Sprint-specific tests: NONE. Acceptance: NOT ACCEPTED. Current prerequisite verification is recorded separately in [health audit](COMPLETED_SPRINTS_HEALTH_AUDIT.md). Dependency, native human or institution checks cannot be passed by mocks. This planning record does not complete a sprint.

## Academic notes

Use this approved scope for requirements/design; implementation/results must cite future actual code, exact versions and real test/evaluation evidence. No start/end dates or results are invented.
