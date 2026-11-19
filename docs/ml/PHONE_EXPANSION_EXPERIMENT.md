# Phone detector: next bounded experiment

Status: approved experiment completed on 2026-10-24. The user explicitly replied
"Approve this expansion and bounded run." The first pilot evidence is retained.
The new run is experimental and cannot authorize registry promotion.

The offline plan selects 315 new Open Images candidates: 256 training images
(128 phone-positive/128 explicit negatives), and 59 validation images (32/27).
The requested 32 validation negatives could not all be selected while preserving
the author and old-data exclusions; no test images were substituted. The original
eight test images remain sealed. This is further development data, not an
independent exam/webcam acceptance corpus.

Source metadata is already present and per-image publisher attribution/license
records are retained. Images are listed CC-BY-2.0; annotations CC-BY-4.0. Every
selected image must pass decoding, geometry, exact/perceptual duplicate screening
and explicit label/box review. Reviews bind image bytes and annotation contents.
Unreviewed samples cannot enter this experiment's training path. Reviews by Codex
remain operator reviews, not independent model acceptance evidence.

## Approved incremental resources

| Resource | Hard limit |
|---|---|
| Additional image transfer | 128 MiB, persisted ledger including failed transfers |
| Additional working disk | 2 GiB, keeping at least 20 GiB free |
| Framework/pretrained downloads | None |
| Detector runs | One |
| GPU allocation | 2 GiB |
| Training | At most 600 seconds, 200 updates or 3 epochs |
| Batch/accumulation/image size | 2 / 2 / 320px, FP32 |
| Minimum reviewed corpus | 192 training and 48 validation images, both classes |

Use the same architecture and optimizer settings as the first pilot so that this
experiment tests a larger reviewed corpus rather than an unbounded parameter
search. Early stopping and validation AP50 choose a checkpoint. Do not train if
data review, licensing, minimum counts, GPU availability or disk checks fail.
Do not replenish elapsed time or transfer limits on resume. No registry promotion.

Concrete files:

- `ml/configs/phone-expansion-v1.json`: training settings with annotation review required.
- `ml/configs/phone-expansion-budget-proposal.json`: approved limits and chat evidence.
- `ml/phone_training/prepare_expansion.py`: offline selection plan, already executed.
- `ml/phone_training/acquire_expansion.py`: completed bounded acquisition with persistent reservations.
- `ml/reports/expansion-plan-20261024.json`: counts and frozen plan digest.

The full candidate metadata lives outside Git at
`D:\NeuroProctorML\datasets\phone-openimages-v1\expansion-plan-v1.json`.
Acquisition completed: 308/315 candidates, 78,217,773 charged bytes (74.6 MiB).
Six transport failures and one rejected image format/dimension are retained in
the acquisition report; no replacement samples were selected. All 308 acquired
images were visually inspected across 14 hashed review batches before training.
Fifty annotation uncertainties/errors were quarantined; two near-duplicate images
were excluded. Original media and source labels remain unchanged. The resulting
corpus has 204 train (88 positive/116 negative) and 52 validation (27/25) images.
All eight original test records are equal to the original manifest and remain
unviewed/unpredicted. The reviewed dataset SHA256 is
`d2d92b8b613d13435d862173c9d591031fbd33d8128206a827dd975393b7d675`.

Review is by the Codex operator, not an independent evaluator. Positive samples
with non-phone devices, empty cases, missing/truncated boxes, screenshots or
obvious composited UI were quarantined; negatives with visible phones or
uncertain handheld devices were also quarantined. Product photographs remain
part of this development corpus. No accuracy-based sample removal occurred.
Details and review evidence hashes: `ml/reports/phone-expansion-data-20261024.json`.

The one approved expanded run started at
`D:\NeuroProctorML\runs\phone-expansion-20261024-01`, with exact training
source/config snapshots captured before execution. It starts from the same
official COCO weights, not the small pilot checkpoint. No additional framework
or pretrained weight transfer occurred.

## Other source investigated

Zenodo record [14606173](https://zenodo.org/records/14606173) declares CC-BY-4.0 in
its official API. Bounded archive-header inspection found 5,575 JPEGs and no video
files in the 833,824,026-byte original archive; the 6.4 GB augmented archive was
not requested. All 81 supplied test JPEGs lack matching label files. The YAML's
validation path also differs from the archive's `valid/images` path. The classes
include `mobile_use`; whether its boxes describe phones or action regions remains
unverified. Filename prefixes overlap across train/validation, but their identity
semantics are unknown. Participant consent and subject/session grouping require
verification before use. It is excluded from this experiment and its budget.

Investigation evidence is in `ml/reports/zenodo-*.json`. No images were extracted.
No claim of independent real-video evaluation follows from this image dataset.

## Completed run and limits

Three epochs/153 updates completed in70.747seconds, peak allocated274,362,880bytes.
The selected epoch1 (by AP50) has validation accuracy67.31%, precision62.86%,
recall75.86%, F1 68.75%, AP50 0.64265 and approximate mAP50:95 0.52530.
Its22TP/13FP/7FN are fully accounted for in the validation error ledger.
The checkpoint equals the saved epoch1 generation and differs from pretrained
weights in406floating tensors. Latest optimizer/scheduler state restores at153.
Exact training source/config snapshot hashes and every saved generation's tensor
hash were verified. No extra training or test inference was used for verification.

Retained expansion dataset and run total399,725,111bytes, within2GiB; D: has49.1GiB
free after execution. One approved run is consumed. State remainsEXPERIMENTAL,
NOT ACCEPTED; independent real webcam/video evaluation, accepted registry bundle
and ONNX equivalence remain absent. Different validation cohorts prevent a
controlled first-pilot improvement claim. No second expansion run was launched.

Full run, resource limits, hashes and limitations:
`ml/reports/phone-expansion-20261024.json`.
