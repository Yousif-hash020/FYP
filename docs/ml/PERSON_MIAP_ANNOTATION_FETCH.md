# Completed MIAP training-annotation acquisition

Status: **COMPLETED AND VERIFIED**, 2026-10-24.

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

Evidence: `ml/reports/person-miap-train-source-20261024.json`,
`ml/reports/person-train-reconciliation-20261024.json` and
`ml/reports/person-miap-train-verification-20261024.json`.

## Retained approved resource boundary

| Item | Bound |
|---|---|
| Source | Official `open_images_extended_miap_boxes_train.csv` |
| Observed remote size | 37,065,903 bytes, approximately 35.35 MiB |
| Additional transfer budget | 40 MiB including resumable transfer charges |
| Additional disk budget | 64 MiB |
| Expected ETag / publisher MD5 hex | `0d2396bf8b9407a9c3f8a7186886e188` |
| Images, weights, packages, test annotations | None |
| GPU use / optimizer updates | None |

The [official MIAP data card](https://storage.googleapis.com/openimages/open_images_extended_miap/Open%20Images%20Extended%20-%20MIAP%20-%20Data%20Card.pdf)
records CC-BY-4.0 for annotations and lists person detection as an intended use.
Source-image license evidence remains separate. Derived model data will retain
person boxes and review flags; age/gender presentation fields are excluded.

Frozen proposal: `ml/configs/person-miap-train-budget-proposal.json`.
Fetcher: `ml/person_training/fetch_train_annotations.py`.
Local output:
`D:/NeuroProctorML/source-metadata/person-miap-20261024/miap-train.csv`.

The fetcher requires explicit approval evidence before opening a network client
or transfer ledger. It binds the candidate plans, license evidence, official URL,
ETag, byte limits and output paths. Conditional requests and publisher MD5 checks
prevent admission of a changed remote generation. Interrupted transfers retain
their cumulative byte ledger; no different source or automatic image acquisition.

## Why separate approval was required

The original 8 GiB download ledger conservatively retains the cancelled-wheel
charge and all existing reserves. The new hierarchy, validation annotations and
data card used 2,649,162 bytes from its remaining allowance, leaving 2,781,749
bytes. This is insufficient for the training CSV. No conservative charge was
removed to create extra allowance.

The [controlling ML prompt, Part 12](AI_ML_OWNERSHIP_PROMPT.md) says:
"Request separate approval when exceeding a known limit."
The user approved this separate budget, which exceeded the remaining original
download limit. It did not reuse
any consumed one-run GPU authorization.

The approved acquisition and local reconciliation are complete as reported above.
The separate image-acquisition and training stages remain unauthorized by this
metadata-only approval. The frozen image-review metadata is prepared without
performing an image download.
