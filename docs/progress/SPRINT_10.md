# Sprint 10 - Secure Recording and Protected Evidence Storage

## Identification

Status: IN PROGRESS, architecture stage started 2026-10-12 after the focused Sprint09 checkpoint. End: NOT RECORDED. No recording implementation or acceptance is claimed yet. AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4.

## Original requirements and acceptance

**Objective:** Secure, authorization-bound media recording and integrity-protected private storage.

**Implement:** LiveKit Egress or verified compatible recorder, private S3-compatible storage (evaluate MinIO), opaque object keys, encryption at rest, recording segment/session metadata, SHA-256 integrity hashes, integrity-protected manifests, timestamps and timebase, private retrieval/replay/signed access, audit every read, partial recording/error and interrupted egress recovery, configurable retention/deletion/legal-hold hooks, least-privilege service credentials. Recording must not route full media through the normal transactional API.

**Safety/privacy:** Only collect recordings with policy/legal approval and conspicuous participant notice; no unauthorized recording of real students. A file hash proves post-capture integrity, not camera/source authenticity.

**Acceptance gate:** Authorized create/replay, unauthorized and cross-tenant denial, private bucket/network isolation, hash-tamper detection, partial/failing recording, cleanup, deletion/hold semantics and audit evidence.

## Features and architecture

The initial design keeps recording media on the private SFU/recorder/storage path. The transactional API handles job/evidence metadata and audited authorization; it does not accept uploaded video/base64 frames. A default-disabled disclosed recording policy and explicit scoped job authority precede any synthetic recording start. Public student/invigilator grant purposes stay restricted; recorder capabilities require a separate private service boundary and bounded removal/deadline handling.

Evaluate the installed LiveKit protocol against Egress and a compatible recorder before choosing an adapter. Evaluate private S3-compatible storage, including licensing and maintenance, before pinning its image/client. Planned metadata includes opaque tenant/attempt object keys, segment/timebase, SHA256 and authenticated manifests, partial/error status, audited short-lived retrieval, retention deadline and legal hold. Deletion must verify the exact owned object and honor holds; hashes establish post-capture integrity, not device authenticity.

The first implementation checks will target authorized synthetic create/replay, unauthorized and foreign-tenant denial, tamper rejection, recorder failure/partial output, and deletion/hold behavior. No broad regression rerun is scheduled without a concrete reason. No object-store/recorder image has been downloaded or selected yet; earlier local-stack download authorization is preserved, and new large acquisitions are evaluated under Part12 before action. No real student recording or AI data/model acquisition is part of this stage.

No implementation accepted for this scope in this checkout. Preserve the existing UI, modular API, forced tenant RLS, server session/CSRF and private SFU boundaries. Source/endpoints/tables/migrations for this stage: NOT IMPLEMENTED. Prior source is in [reconciliation](SPRINT_RECONCILIATION_MATRIX.md).

## Technologies and implementation details

No sprint-specific package installed or version chosen. Future components and version/access questions: [dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md). Pin and justify actual selections when implemented. No model/data acquisition or metric is recorded.

## Tests, challenges and outcome

Sprint-specific tests: NONE. Acceptance: NOT ACCEPTED. Current prerequisite verification is recorded separately in [health audit](COMPLETED_SPRINTS_HEALTH_AUDIT.md). Dependency, native human or institution checks cannot be passed by mocks. This planning record does not complete a sprint.

## Academic notes

Use this approved scope for requirements/design; implementation/results must cite future actual code, exact versions and real test/evaluation evidence. No start/end dates or results are invented.
