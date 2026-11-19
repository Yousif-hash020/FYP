# Person and multiple-person detector preparation

Status: **192 train / 64 validation metadata candidates reconciled; images and
training remain pending**, 2026-10-24.

## Image acquisition prepared; approval pending

Prepared the exact 256-image person acquisition/review step. All 256 official
endpoints have successful HEAD size/version evidence (five connection timeouts
resolved by retrying only those five). Declared total 82,959,482 bytes / 79.12 MiB.
No image bodies downloaded. Proposed 128 MiB cumulative transfer / 512 MiB disk,
2 MiB per image and four workers; no test media, weights, packages or GPU training.

The fetcher binds the frozen train/validation plans, review plan, HEAD versions
and publisher attribution hashes. Conditional requests refuse changed sources.
Interrupted reads conservatively retain the full remaining reserved charge,
including bytes buffered before HTTP failure. All failures retain an ID/reason;
there is no automatic replacement or training admission. Five focused checks
pass, including the buffered-read failure path. Real unapproved CLI refusal also
passed before acquisition state creation. Contact sheets render person boxes
and bind review evidence; they do not manufacture approval decisions.

All 256 publisher records claim CC BY 2.0, but individual source licenses remain
unverified; the first original-source probe returned HTTP 502. This limitation
is explicit and distinct from the cached license claims. Images are proposed for
provisional local review with attribution, not automatic training admission.
Codex will perform annotation/rights review after acquisition authorization.

Plan: `docs/ml/PERSON_IMAGE_ACQUISITION.md`.
Proposal: `ml/configs/person-image-acquisition-budget-proposal.json`.
Evidence: `ml/reports/person-image-acquisition-preparation-20261024.json`.

## Latest completed work

The user-approved training annotation download completed: 37,065,903 bytes
(35.35 MiB), within the 40 MiB transfer / 64 MiB disk limits. ETag, publisher MD5,
SHA256 and the persistent transfer ledger passed verification. No images,
weights, test annotations or GPU work. The original 8 GiB budget remains unchanged
by this separately approved transfer.

Parsed 373,386 MIAP training rows over 70,000 images. The original 192-case training
ledger is preserved: 115 positive candidates lie outside MIAP, 13 positive candidates
are covered, and 64 human-absence cases remain consistent. Eight of the 13 covered
positive cases have different box counts. No person inference or model metrics
were used to revise the candidates.

The revised 192 training candidates contain 64 single-box MIAP positives,
64 multiple-box MIAP positives and 64 hierarchy-checked absence candidates. It
retains 77 original IDs, including all 64 absence cases. Reconciliation completed
in 19.687 seconds under the 120-second local CPU limit. Group/depiction,
duplicate and invalid-geometry images remain recorded in the source quarantine
counts. The 256-case image review plan is frozen from 192 train / 64 validation.
All 256 IDs and author proxies are distinct across splits and exclude the reserved
phone images/authors. Actual subject/session independence remains unverified.

Selected training-positive boxes were checked against the raw MIAP rows. Earlier
candidate plans and the unchanged 64-case validation plan retain their hashes.
The source metadata directory is 37.88 MiB; all person candidate plans total 1.01 MiB,
within the 64 MiB disk allowance with conservative overhead. Five focused checks
pass. No broad suite rerun and no additional GPU run.

No person images have been acquired or visually reviewed, no person-model
training or quality measurement has occurred, and no model is accepted or ready
for integration. Per-image rights, visual labels, image integrity/duplicates,
authorized image acquisition and a frozen compute plan remain next stages.

| Metadata candidate category | Train | Validation |
|---|---:|---:|
| One annotated person box | 64 | 24 |
| Multiple annotated person boxes | 64 | 24 |
| Human-verified absence, hierarchy checked | 64 | 16 |

These are review candidates, not accepted people-count ground truth. Positive
boxes come from MIAP; demographic attributes are excluded from derived model data.
Occlusion and truncation flags are retained for difficult valid boxes.

Current external plans:

- `D:/NeuroProctorML/datasets/person-openimages-v1/train-candidate-plan-v2.json`
- `D:/NeuroProctorML/datasets/person-openimages-v1/validation-candidate-plan-v2.json`
- `D:/NeuroProctorML/datasets/person-openimages-v1/image-review-plan-v1.json`

The image-review plan binds all 256 selected IDs to fixed official Open Images
image URLs and annotation/attribution hashes. It grants no image download budget.

## Preserved earlier stages

The first validation plan selected 64 direct-Person candidates. MIAP covered 36 of
its 48 positive cases and changed 10 box counts. Its complete 64-case ledger records
51 reconciled, 12 outside MIAP and 1 requiring group/depiction review; the revised
validation plan retains 51 original IDs. The original plans remain unchanged.

The provisional train scan used cached CSVs only: a fixed 8,192-image pool and
75.281 seconds under 180 seconds. It selected 192 review candidates using partial
person-family annotations. The MIAP reconciliation above supersedes those partial
positive labels without deleting their audit records.

The hierarchy/validation annotations/data card used 2,649,162 bytes from the original
approved metadata budget, leaving 2,781,749 unreserved bytes. The newly approved
training CSV used a separate 40 MiB transfer budget. Earlier conservative charges
remain; no allowance was released by discarding a failed transfer estimate.

## Sources and remaining work

The official [Open Images description](https://storage.googleapis.com/openimages/web/factsfigures.html)
explains hierarchy and group annotations. The official
[MIAP data card](https://storage.googleapis.com/openimages/open_images_extended_miap/Open%20Images%20Extended%20-%20MIAP%20-%20Data%20Card.pdf)
records CC-BY-4.0 annotation terms and person detection as an intended use.
Source-image licenses are separate and remain subject to verification.

Next: verify per-image rights, acquire only a separately approved bounded image
subset, visually review all annotations, then audit image corruption, exact/near
duplicates and cross-split groups. Freeze a person training recipe and compute
budget only after those prerequisites. Representative independent webcam-video
evaluation remains required before acceptance.

The existing original COCO detector is only a possible future baseline. No person
accuracy, identity or count metrics have been measured. No shared interfaces,
application behavior or Git history changed. Detection does not confirm identity
or misconduct. Training and image acquisition are not authorized by this completed
metadata-only task.

Reports: `ml/reports/person-train-reconciliation-20261024.json`,
`ml/reports/person-validation-reconciliation-20261024.json`,
`ml/reports/person-miap-train-verification-20261024.json`.
