# Sprint 10 - Secure Recording and Protected Evidence Storage

## Identification

Status: IN PROGRESS, implementation and focused verification. Started 2026-10-12 after Sprint09; resumed 2026-10-20. End: NOT RECORDED. Focused acceptance is pending the extended core lifecycle check. AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4, and the later focused-testing directive.

## Original requirements and acceptance

**Objective:** Secure, authorization-bound media recording and integrity-protected private storage.

**Implement:** LiveKit Egress or verified compatible recorder, private S3-compatible storage (evaluate MinIO), opaque object keys, encryption at rest, recording segment/session metadata, SHA-256 integrity hashes, integrity-protected manifests, timestamps and timebase, private retrieval/replay/signed access, audit every read, partial recording/error and interrupted egress recovery, configurable retention/deletion/legal-hold hooks, least-privilege service credentials. Recording must not route full media through the normal transactional API.

**Safety/privacy:** Only collect recordings with policy/legal approval and conspicuous participant notice; no unauthorized recording of real students. A file hash proves post-capture integrity, not camera/source authenticity.

**Acceptance gate:** Authorized create/replay, unauthorized and cross-tenant denial, private bucket/network isolation, hash-tamper detection, partial/failing recording, cleanup, deletion/hold semantics and audit evidence.

## Features and architecture

The initial design keeps recording media on the private SFU/recorder/storage path. The transactional API handles job/evidence metadata and audited authorization; it does not accept uploaded video/base64 frames. A default-disabled disclosed recording policy and explicit scoped job authority precede any synthetic recording start. Public student/invigilator grant purposes stay restricted; recorder capabilities require a separate private service boundary and bounded removal/deadline handling.

The implementation uses a separate bounded browser recorder, installed Playwright/Chromium and LiveKit client, native WebM encoding, private SeaweedFS 4.48, SigV4, AES-256-GCM and authenticated canonical manifests. MinIO and full Egress were evaluated; see [ADR010](../adr/010-private-recording-and-encrypted-evidence.md). Metadata includes opaque scope-bound UUIDs, timebase, SHA256, real lifecycle state, audited session-bound replay, retention and holds. See [the runbook](../runbooks/private-evidence.md) for configuration and operational limits.

Core checks target authorized synthetic create/replay, unauthorized and foreign-tenant denial, tamper rejection, recorder failure/partial output, and deletion/hold behavior. No broad regression rerun is scheduled. The selected object-store image was acquired within the approved bounded local stack. No real participant recording or AI data/model acquisition is included.

The Evidence module, owning Attempts/Media/Authorization ports, migration0010 with four forced-RLS tables and immutable anchors, generated contracts, policy/participant notice, recording controls and reviewer screen are implemented. Byte ingress/replay runs separately from the ordinary API. Public student/invigilator media purposes remain unchanged. Prior source is in [reconciliation](SPRINT_RECONCILIATION_MATRIX.md).

## Technologies and implementation details

SeaweedFS4.48 is pinned by digest in ADR010. The already installed cryptography50.0.2 is now an explicit locked dependency; no new Python/Node package version was acquired. The private worker is local only and refuses deployed startup. No model/data acquisition or metric is recorded.

## Tests, challenges and outcome

October12 working-tree results: six sealing/session-binding unit cases, two real PostgreSQL metadata cases with0010 up/down/up, actual private S3 access/encryption/role/deletion smoke, and one actual SFU/browser/recording/encrypted-storage/reviewer-replay case pass. The latter passed in34.52s (browser21.2s). Earlier failed startup/deadline/finalization attempts remain retained. A live-capture eligibility check incorrectly rejected finalized bytes during upload; separate bounded finalization admission fixes that path without extending collection. Historical raw results are preserved in artifacts/recovery/archives/sprint10-pre-continuation-20261020/manifest.json.

October20 continuation adds actual reviewer UI, storage tamper denial, session/revocation/grant expiry, retention/hold deletion, worker failure and audit checks. Their execution and final focused acceptance remain pending at this implementation checkpoint. TypeScript/build/Mypy and scoped security checks are recorded separately; no fresh full baseline, real hardware, continuous recording, audio/screen recording codec, production rollout or capacity claim is made.

## Academic notes

Use this approved scope for requirements/design; implementation/results must cite future actual code, exact versions and real test/evaluation evidence. No start/end dates or results are invented.
