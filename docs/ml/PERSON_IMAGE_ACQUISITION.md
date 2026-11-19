# Person-image acquisition and review

Status: **APPROVED ACQUISITION COMPLETE; VISUALLY TRIAGED, NOT TRAINING-ADMITTED**,
2026-10-28. All 256 images acquired with zero failures; 82,959,482 bytes charged
within 128 MiB. All 22 contact sheets inspected: 72 quarantined, 184 provisionally
plausible. No exhaustive annotation/individual-rights clearance or training.
Completion: `ml/reports/person-image-review-completion-20261028.json`.
The original prepared plan below is retained as the resource/provenance record.

The frozen image-review plan contains 192 training and 64 validation candidates.
They include 176 MIAP-positive images and 80 hierarchy-checked human-absence
candidates. All 256 IDs and publisher author proxies are distinct across splits
and exclude reserved phone IDs/authors. These are development candidates; actual
subject/session separation and webcam relevance are not established.

## Concrete resource plan

| Item | Prepared limit or observation |
|---|---|
| Frozen image bodies | 256 official Open Images URLs |
| Declared total from successful HEAD requests | 82,959,482 bytes / 79.12 MiB |
| Proposed cumulative transfer cap | 128 MiB, including charged interrupted transfers |
| Proposed additional disk cap | 512 MiB for originals, manifests and review sheets |
| Per-image cap | 2 MiB; current largest declared image is below this |
| Concurrent fetch workers | Four |
| Image splits | 192 publisher train / 64 publisher validation |
| New weights, packages, test media, GPU training | None |

All 256 HEAD requests ultimately succeeded. The first pass recorded five
connection timeouts; only those five were retried, and both reports are retained.
No image GET occurred during size/version preflight. Each image's frozen ETag,
size, URL and attribution binding is checked before acquisition. Conditional
HEAD/GET requests refuse changed versions; byte and decoded-pixel hashes are
recorded locally. Failed acquisitions retain their ID and reason, without
silently replacing hard cases or replenishing the transfer allowance.

Proposal: `ml/configs/person-image-acquisition-budget-proposal.json`.
Fetcher: `ml/person_training/acquire_images.py`.
Renderer: `ml/person_training/review_images.py`.
Prepared output: `D:/NeuroProctorML/datasets/person-openimages-v1/image-acquisition-v1`.

## Rights and review status

All 256 publisher image records claim CC BY 2.0 and retain their attribution
hashes. MIAP annotation terms are separate. The official
[Open Images license note](https://storage.googleapis.com/openimages/web/factsfigures_v7.html#licenses)
asks users to verify each image license and does not warrant individual records.
The first original Flickr landing-page probe returned HTTP 502; it did not verify
that image's current source license. Other original pages have not been checked.
Source evidence: `ml/reports/person-image-rights-preparation-20261024.json`.

Acquisition is provisional local review, not training admission. Preserve all
attribution, source-page limitations and original bytes. Record source conflicts,
watermarks, incomplete person boxes, live people in absence candidates and other
ambiguous cases in a review ledger. Keep unresolved rights evidence explicit;
do not claim individual source verification from publisher metadata alone.

After acquisition, run image corruption and exact/near-duplicate checks, render
bound contact sheets with annotated boxes, and perform operator review. Rendering
does not create approval decisions. Codex performs the review; the user does not
need to conduct manual application tests. Changed/quarantined candidates remain
in the audit trail. Any later training dataset requires a separate reviewed
revision and frozen training/compute plan. No automatic model export or promotion.

## Verification and authorization

Five focused engineering checks pass for approval refusal, fixed input/resource
scope, pinned download/decode/hash accounting, rejection of a changed version
before image-body access and conservative accounting for interrupted buffered
responses. Synthetic fixtures are engineering evidence, not
person-model evaluation. The actual unapproved CLI must refuse before creating
the acquisition directory or transfer ledger.

The remaining original allowance is 2,781,749 bytes. The earlier MIAP approval
explicitly covered only one annotation CSV. These image bodies exceed that
allowance and scope. The [controlling ML prompt, Part 12](AI_ML_OWNERSHIP_PROMPT.md)
says: "Request separate approval when exceeding a known limit."
A separate acquisition budget is required before opening any image body.
