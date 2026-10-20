# Sprint 10 - Secure Recording and Protected Evidence Storage

## Identification

Status: FOCUSED LOCAL SOFTWARE ACCEPTED. Started 2026-10-12 after Sprint09; resumed and completed for this focused scope2026-10-20. AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4, and the later focused-testing directive.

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

SeaweedFS4.48 is rebuilt from pinned source with the reviewed Go1.26.9/x-net0.60.0 security fixes; the upstream image is rejected for four HIGH Go findings. Source export and final runtime image identities are recorded in ADR010/build provenance. The already installed cryptography50.0.2 is now an explicit locked dependency; no new Python/Node package version was acquired. The private worker is local only and refuses deployed startup. No model/data acquisition or metric is recorded.

## Tests, challenges and outcome

October12 working-tree results: six sealing/session-binding unit cases, two real PostgreSQL metadata cases with0010 up/down/up, actual private S3 access/encryption/role/deletion smoke, and one actual SFU/browser/recording/encrypted-storage/reviewer-replay case pass. The latter passed in34.52s (browser21.2s). Earlier failed startup/deadline/finalization attempts remain retained. A live-capture eligibility check incorrectly rejected finalized bytes during upload; separate bounded finalization admission fixes that path without extending collection. Historical raw results are preserved in artifacts/recovery/archives/sprint10-pre-continuation-20261020/manifest.json.

October20 actual reviewer UI and core lifecycle passed on4ac2af0: one browser case (22.4s), one PostgreSQL wrapper (86.72s), tamper/session/revocation/real grant expiry, expired-retention hold/exact deletion, actual missing-source failure and audit. The metadata cases pass on547f886 in4.62s. The original storage image scan found four HIGH Go findings; final local acceptance remains pending its patched-image build/scan and affected verification. Two vulnerability-database refreshes timed out; disclose the October11 cached database date. A canceled archive exporter overwrote an old intermediate path; the source checksum guard rejected it and a new isolated verified snapshot was regenerated. All failed diagnostics remain retained. TypeScript/build/Mypy and scoped security checks are recorded separately; no fresh full baseline, real hardware, continuous recording, audio/screen recording codec, production rollout or capacity claim is made.

## Final focused acceptance, October20

Final runtime sourcec786588 passed the actual synthetic camera/private SFU/recorder/patched S3/reviewer UI gate:1 browser23.891s plus1 PG wrapper91.427s,0 failures/errors/skips, migrations0001-0010 up/down/up. Tamper, session/role revocation, actual30s expiry, seeded expired-retention hold/exact deletion, missing-source failure and audit pass. Private-storage smoke1case passes4.87s. Both final desktop/mobile screenshots were inspected with the drawer closed. The verified source imagef30365a21889a924d395a66953d914672d06f4136f36d2393d43c34945efcdd6 has a nonempty weed scan with0HIGH/CRITICAL against the disclosed October11 cached DB; database freshness is unverified. Raw evidence and shell-warning explanation are in [Sprint10 evidence](evidence/SPRINT_10.json), with hashed archiveartifacts/recovery/archives/sprint10-final-c786588/manifest.json. Unchanged earlier metadata/crypto/static/build results are reused explicitly. This accepts the bounded local camera scope under the later user instruction, not full regression, production, continuous recording, physical hardware or actual microphone/screen recording codecs. Sprint11 may proceed.

## Academic notes

Use this approved scope for requirements/design; implementation/results must cite future actual code, exact versions and real test/evaluation evidence. No start/end dates or results are invented.
