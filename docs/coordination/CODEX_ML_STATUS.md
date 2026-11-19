# Codex ML status - 2026-10-24

**First real GPU fine-tuning pilot completed. One experimental phone detector;
zero independently evaluated or accepted models.**

Codex owns `ml/`, ML-specific docs and isolated adapters. Antigravity owns general
software, shared backend/contracts, README/sprints and all Git operations. No
staging, commits, pushes or application-file edits were performed in this ML run.
This file is advisory, not a filesystem lock.

## Completed pilot

- SSDLite MobileNetV3, official COCO pretrained weights, 320px, batch 2,
  accumulation 2, FP32, 2 GiB allocation cap, seed 24023.
- Reviewed data: 14 training images (8 positive/6 negative), 8 validation images
  (4/4), 8 held-out test images (4/4). Test images were not used for inference or tuning.
- Three epochs, 12 optimizer updates, 12.162 seconds, 266,936,320 peak allocated
  GPU bytes. Early stopping selected epoch 0 by predeclared validation AP50.
- Selected checkpoint scores against publisher validation labels: accuracy 62.5%,
  box precision 42.86%, recall 60%, F1 50%, AP50 0.714, AP75 0.653,
  single-class interpolated mAP50:95 0.613. This evaluator does not implement all
  COCO area/crowd rules. Small-object AP and real-video metrics remain absent.
- Below target; **EXPERIMENTAL, NOT ACCEPTED**. No registry promotion, serving
  integration or production authorization. The corpus is too small and source
  annotations too uncertain for an independent quality claim.

Artifacts outside Git: `D:\NeuroProctorML\runs\phone-pilot-20261024-02`.
Source/results: `ml/reports/phone-pilot-20261024.json` and
`artifacts/test-results/ml-phone-pilot-20261024-02.log`.
The first launch stopped at its memory preflight before training; reducing the cap
from 3 GiB to 2 GiB fit actual CUDA-context headroom. Both logs are retained.

## Data and failure analysis

Raw 32-image acquisition and publisher records remain intact. Visual training
review quarantined one negative with a visible iPhone and one ambiguous handheld
device; reasons are in `ml/configs/phone-label-review.json`. Reviewed manifest:
`D:\NeuroProctorML\datasets\phone-openimages-v1\pilot-dataset-reviewed-v2.json`.

Validation found false detections on phone cases and a landline handset, and two
missed phones in a mirror scene. A publisher positive depicts a Garmin GPS; another
negative has an ambiguous handheld device. Original validation labels/results are
preserved, with disputes annotated in the experiment report. Final test remains
untouched. Publisher-author grouping is only a proxy; subject/session identities
and webcam representativeness are unknown.

## Environment and verification

- Isolated CPython 3.12.14 at `D:\NeuroProctorML\.venv`; torch2.9.1+cu126,
  torchvision0.24.1+cu126, numpy2.2.6, Pillow12.0.0, safetensors0.7.0,
  httpx0.28.1. All 26 installed distributions match `ml/uv.lock`; dependency check passes.
- Actual CUDA math, finite gradients and CUDA NMS passed on GTX1650Ti 4 GiB,
  capability7.5, CUDA12.6. Pretrained weights loaded and CPU forward passed.
- Ten distinct focused ML test cases have passing evidence across recorded runs:
  data/config, metrics, negative gradients, checkpoint recovery and label quarantine.
  Ruff/format pass. No general application baseline was rerun.
- Recovery helper restores optimizer/scheduler/RNG exactly and rejects corruption.
  Actual trained checkpoint integrity/restoration was verified. Full interrupted
  detector continuation has not been exercised; no such result is claimed.
- Earlier installer lock, offline-origin, Windows rename, interpreter and GPU
  preflight failures remain in separate logs. No other applications were terminated.

## Budgets and next bounded task

The user approved up to 8 GiB downloads, 18 GiB disk and one <=10-minute/3-epoch
pilot. That pilot is now completed. Download accounting conservatively reserves a
full cancelled torch transfer; `ml/reports/download-budget.json` leaves about6.4MiB
unreserved, with acquired pilot images totaling8,385,611bytes. Do not start another
bulk acquisition, long experiment or automatic retraining loop under this spent
single-pilot authorization.

Next: prepare a larger annotation-reviewed webcam-relevant corpus and a separate
bounded experiment proposal. Independent real videos and domain-specific labels
are still required for acceptance. No model bundle is ready for integration.
Shared interface notes: `docs/ml/CODEX_CONTRACT_COMPATIBILITY.md`; no API/schema
change is requested now. Antigravity may checkpoint the owned code/docs after
reviewing its intended file list; raw media and weights must remain outside Git.

## Next experiment prepared - 2026-10-24

Offline selection produced 315 new candidates: 256 train (128/128), 59 validation
(32positive/27negative). Prior pilot images and all previous held-out authors are
excluded. No new images acquired and no second detector experiment launched.

`docs/ml/PHONE_EXPANSION_EXPERIMENT.md` and
`ml/configs/phone-expansion-budget-proposal.json` specify an additional128MiB image
transfer,2GiB disk and one <=600second/3epoch/200update run capped at2GiB GPU.
Budget status is PREPARED_NOT_APPROVED; the explicit request is pending in chat.
The first pilot's single-run authorization does not authorize this next run.

New code: persistent transfer ledger, reviewed-label bindings, held-out identity
exclusion, offline candidate plan and guarded acquisition. Five focused boundary
cases pass in `ml-expansion-final-20261024.xml`; scoped Ruff/format pass. Future
runs also capture exact source/config bytes before execution and bind resume to
that snapshot. The first pilot did not capture its source bytes at launch; its
recorded config/data/artifact hashes and raw results are preserved. Do not imply
the new snapshot feature retroactively verified the first run's source bytes.

Zenodo14606173 metadata API confirmsCC-BY-4.0. Bounded directory/schema inspection
used1,286,969bytes without extracting images:5,575JPEGs,81unannotated test images,
no videos,action-label semantics and subject/session/consent scope unverified.
It is excluded from the proposed download and from acceptance evidence. Reports:
`ml/reports/zenodo-*.json`. No original/augmented archive download was performed.

Model remains EXPERIMENTAL; zero independently evaluated/accepted models. All
application work and Git writes remain with Antigravity.

## Expansion budget approved; acquisition/review active

The user explicitly approved the128MiB/2GiB/one10minute expansion budget in chat.
`ml/configs/phone-expansion-budget-proposal.json` now records that approval.
Current acquisition session6549 uses four metadata probes and a single locked
image-transfer/ledger path. Earlier sequential sessions3849/21528 were stopped
only after verifying their owned worker IDs to shorten stalled requests; caches
and byte counters were preserved. No user or Antigravity applications were stopped.

Image/byte state lives at:
`D:\NeuroProctorML\datasets\phone-openimages-v1\expansion-v1`.
Reviewed batch00:24samples,quarantined localindices8(two visiblephones innegative)
and11(partlyvisibledevice). Batch01:12samples,allapproved after visualinspection.
Each batch's records,pages,index hash,decisions and compiled reviews are saved.
Continue with `phone_training.review_next --batch-size12` or24 as images arrive.
Do not approve uninspected pages. Finalize only after every acquired sample has a
review and decoded-duplicate audit,with at least192train/48validation rows.
No expanded GPU run has started. The original eight test images remain sealed.

## Expansion corpus finalized; approved GPU run active

Acquisition session2059 completed (four byte-reserved transfer workers);
308/315 candidates acquired,78,217,773 charged bytes of134,217,728 approved.
All308 images visually reviewed in14hashed batches. Fifty operator quarantines
and two near-duplicate exclusions leave204train(88positive/116negative),
52validation(27positive/25negative). Original eight test records are exactly
unchanged; no test images viewed or predicted. Minima192/48 passed.

Run `D:\NeuroProctorML\runs\phone-expansion-20261024-01` is actively training
under the new one-run approval, using the same official starting weights. Exact
source/config bytes and data hashes were captured before optimizer execution.
No source edits during this run. Nine focused boundary tests and scoped
Ruff/format checks pass. This is not independent evaluation or model acceptance.
Data report: `ml/reports/phone-expansion-data-20261024.json`.

## Expanded run complete - current handoff

No ML acquisition or training process remains active. The approved expansion run
completed3epochs/153updates in70.747seconds using274,362,880peak allocatedGPUbytes.
Selectedepoch1 byAP50: validation accuracy67.31%, precision62.86%, recall75.86%,
F1 68.75%, AP50 0.64265. This is not independent acceptance evidence and remains
below target. Zero models independently evaluated/accepted or registry-promoted.

Saved checkpoint integrity, equality to selectedepoch1 generation, actual latest
optimizer/scheduler state153 and exact source/config snapshot hashes pass.
Nine focused expansion boundary tests and scopedRuff/format pass. The first
verification script used a wrong report key and failed; corrected verification
passed, with both logs retained. All13FP/7FN are categorized in the run report.
Test8 remain sealed, unchanged, unviewed and unpredicted. No labels/sample list
were changed after training. Retained expansion dataset/run399,725,111bytes;
chargedtransfer78,217,773bytes. No additional framework/weights/archive download.

Reports: `ml/reports/phone-expansion-20261024.json`,
`ml/reports/phone-expansion-data-20261024.json`. Model card updated. Both approved
single-training-run budgets are now consumed; do not auto-resume/retrain/tune or
promote this model. Further work should address non-phone device confusions,
small/rear-view phones and independently grouped webcam/video data. Antigravity
continues to own application development and all Git writes. No staging/commit/
push/branch action was performed by Codex.

## Next controlled phone experiment prepared - not run

CPU-only diagnostics recomputed saved epoch1 validation scores without opening
media or running inference: image presence TP22/TN13/FP12/FN5. At square320px,
zero GT boxes have area<32^2; medium recall1/3,large recall21/26. This is diagnostic
recall, not COCO small AP. Confidence0.9 leaves8FP but recall falls to51.72%; no
threshold change was made. Independent small-phone/webcam coverage remains absent.

Prepared one change: explicit phone-absent-image loss weight1.0 ->2.0. Current
training source supports finite weights0.25..4 and preserves the legacy1.0 default.
Existing run snapshots and artifacts are unchanged; current source differs on
purpose and must not be attributed to previous experiments. Candidate config
and current reviewed data pass preflight; six invalid weight values are rejected.
Five focused CPU tests pass; no new training or GPU inference was run.

Files added: `ml/phone_training/validation_diagnostics.py`, its focused tests,
`ml/configs/phone-negative-weight-v1.json`,
`ml/configs/phone-negative-weight-budget-proposal.json`,
`ml/reports/phone-expansion-diagnostics-20261024.json`,
`ml/reports/phone-negative-weight-preparation-20261024.json`,
`docs/ml/PHONE_NEGATIVE_WEIGHT_EXPERIMENT.md`.
Owned source changes: `negative_loss.py`, `pilot.py`, `test_negative_loss.py`.
No shared backend/frontend/schema or Git write operations.

New run requires approval: zero download,512MiB additional disk,one GPU run capped
at600seconds/3epochs/200updates/2GiB allocation. The same204train/52validation,
pretrained checkpoint,seed and optimizer settings are bound by hashes. Improvement
rule: selected F1>0.6875,FP<13,recall>=22/29,all development validation only. Previous
single-run budgets are consumed. State remains EXPERIMENTAL; no accepted model or
registry/inference integration. No acquisition/training process currently running.

## Negative-loss comparison approved and running

User replied "Approve this bounded comparison." The prepared budget now records
APPROVED with the exact chat evidence. No additional download is authorized or
performed. New run `D:\NeuroProctorML\runs\phone-negative-weight-20261024-01`
is active with the configured weight2.0. GPU3733MiB free, RAM14,657,142,784bytes
free and disk52,721,004,544bytes free at preflight. Config/data/starting-weight
hashes and original sealed-test record equality pass. Train204/validation52 are
unchanged; no new image review, substitution or test inference. Source snapshots
were captured at launch; no training source edits while the worker is active.

## Negative-loss comparison complete - current status

Run `D:\NeuroProctorML\runs\phone-negative-weight-20261024-01` completed3epochs/
153updates in57.104seconds,274,362,880peak allocatedGPUbytes;308,282,582retained
bytes of512MiB. Zero downloads/new images. No training/acquisition process remains.

AP50 selectedepoch0: accuracy63.46%,precision60.61%,recall68.97%,F1 64.52%,
AP50 0.65132;20TP/13FP/9FN. All predeclared checks failed: F1 did not exceed68.75%,
FP did not fall below13,and recall fell below22/29. DO_NOT_REPLACE_BASELINE.
Keep expanded weight1 checkpointSHA256
`757743df8a1a8c9e24bcdc3875824d825d7d0303875b0bc58a2ba8970853284c`.
Do not cherry-pick a different candidate epoch/threshold based on later results.

CandidateSHA256 `b86ca962b0daa7357dc226463202f926bbce9722e910b034c5509d426c1f6712`.
Selected-epoch equality,all11generation tensor hashes,optimizer/scheduler153 and
exact source/config snapshots pass; all11 prior baseline artifact hashes unchanged.
The eight paired changed-image cases and full raw error ledger/contact sheet are
preserved. Five preparation CPU tests already pass; no redundant broad tests run.
No post-training labels/data/threshold changes, test inference, independent
acceptance evaluation, accepted bundle, ONNX export or registry import/promotion.

The approved single comparison is consumed. No automatic retry or extra training.
Model remains EXPERIMENTAL; zero independently accepted models. Next priority is
independently grouped webcam/video data and hard-negative coverage, including
small phones absent from current validation. App work/Git writes stay Antigravity's.

Reports: `ml/reports/phone-negative-weight-20261024.json`,
`ml/reports/phone-negative-weight-diagnostics-20261024.json`,
`ml/reports/phone-negative-weight-preflight-20261024.json`.
Model card/training notes and `docs/ml/PHONE_NEGATIVE_WEIGHT_EXPERIMENT.md` updated.

## Video benchmark workflow implemented; no real corpus evaluated

Added `ml/phone_training/video_benchmark.py`, isolated saved-prediction scoring
with frame box metrics, persistent phone-event matching, false alerts per exam
hour including negative-only clips, and signed confirmation offsets. It performs
no capture/decoding/inference and never grants independent evaluation/acceptance.
Rejects failed/missing predictions, changed manifest/policy bindings, incorrect
class mapping, unknown/excluded groups, mixed development/holdout inputs, duplicate
video hashes, contradictory event/frame labels and irregular timestamps.

Five focused synthetic cases pass in0.12s; scopedRuff/format and diff checks pass.
Actual empty-corpus CLI execution produced NOT_EVALUATED /NO_VIDEO_CORPUS with
null frame/event metrics. No synthetic result is reported as model quality.
Policy, explicit empty corpus and NOT_RUN prediction scaffolds are in
`ml/configs/phone-video-*.json`. Media file extensions/directory are ignored.

Primary metadata survey covers MSUOEP,Roboflow Online Proctoring System,FPI-Det,
Mendeley39xs8th543,Zenodo18467740 and Proctor Net. No source has yet passed raw
video/rights/group/phone-label admission. MSU live page fetches timed out; indexed
primary excerpts are labelled as such. Roboflow counts represent different page
inventories and must be checked in any export; subject/session grouping unverified.
Mendeley features and Zenodo output images cannot substitute for raw footage.
No media/archive download, source-owner contact, credentials request, remote
inference API, recording or new training was performed.

Reports: `ml/reports/webcam-source-survey-20261024.json` and
`ml/reports/phone-video-readiness-20261024.json`.
Protocol and remaining source/admission steps:
`docs/ml/VIDEO_BENCHMARK_PROTOCOL.md`. No new approval question was raised because
no source has a concrete verified raw release/download plan yet. Existing
single-run approvals remain consumed. Preferred experimental weight1 checkpoint
unchanged; zero independently accepted models. Shared software and Git writes
remain Antigravity's. No shared-interface changes were made.

## Targeted small-phone plan prepared - current next step

Primary access follow-up: MSU direct HTTPS/HTTP requests timed out with no payload;
Roboflow download page also timed out. The version page lists22440train/1822val/
911test,3outputs/train example;22440/3+1822+911=10213 reconciles the overview count
as an arithmetic inference,not a verified export inventory. FPI publisher Drive
view exposed only sign-in; original competition image terms remain unresolved.
No raw-video corpus admitted and no decoder/package/media download performed.
`ml/reports/source-access-followup-20261024.json` preserves these distinctions.

To keep development moving, offline cached metadata yielded52 small-phone image
candidates:40train/12developmentvalidation,52distinct fresh publisher authors.
All previous attempted IDs/authors (including quarantines/failures) excluded.
Criterion: >=0.001 and<0.01 normalized phone box area; preserve all phone boxes.
Official train pool:4312phone-boximages,117area/label-eligible,92zero-rotation
attributed. Official val had0qualifying images; fresh localvalidation therefore
comes from officialtrain,with disjoint author groups. No officialval/test enters
training and no old record changes split. Publisher-author proxy is not verified
subject/session grouping or independent webcam evidence.

Frozen plan `D:\NeuroProctorML\datasets\phone-openimages-v1\small-phone-plan-v1.json`
SHA256 `52404b9328ee0ec114490151cbd1660c4bab3b2337ca138a9b6dbc07f81db4e1`.
Prepared config/budget: `ml/configs/phone-small-data-v1.json` and
`ml/configs/phone-small-data-budget-proposal.json` (PREPARED_NOT_APPROVED).
Proposed32MiB image transfer,512MiB additional disk,one <=600sec/3epoch/200update/
2GiB-GPU run. No framework/weights/video archive transfer. Require at least24new
train/8newval after visual review and duplicates (merged228..244train/60..64val).

Added `prepare_small_phone.py` and approval-gated `small_phone.py acquire|finalize`;
`review_next.py --revision small-phone-v1` renders the new batches. Acquisition
uses publisher_split for official URLs separately from local split. Finalization
recompiles explicit reviews,binds labels/groups to the frozen plan,retains baseline
and test rows,and drops only new duplicate conflicts. Source/image review and
actual finalization remain pending downloads; no end-to-end execution claim yet.

Three focused selection/authorization/metadata checks pass. Actual unapproved-plan
acquisition is refused before directory/network side effects. ScopedRuff/format
pass. No new images or training this turn. Baseline artifacts unchanged. Doc:
`docs/ml/SMALL_PHONE_DATA_EXPERIMENT.md`. Reports:
`ml/reports/small-phone-plan-20261024.json`,
`ml/reports/small-phone-preparation-20261024.json`.

After approval: acquire fixed52,visually inspect every batch,finalize only ifminima
pass,resource preflight,and run `phone-small-data-20261024-01` once from official
weights with implicit negative weight1.0. Select by mergedvalidationAP50; report
legacy52 and newsmall subset separately. Prefer new experiment only if legacy52
F1>0.6875,FP<=13,recall>=22/29,and newsmall recall>=0.5. This preference is not the
independent>=90% acceptance rule. Test8 remain sealed; no registry promotion.
No manual testing question,shared app/interface edits or Git writes were made.

## Small-phone budget approved; acquisition active

The user explicitly replied "Approve small-phone data and bounded run." Budget
proposal now records APPROVED. Plan/config/baseline SHA256 checks pass; disk free
52,412,489,728bytes at launch. Acquisition session56340 uses the existing fixed52
candidate plan,two workers and a persistent32MiB ledger. No training has started.
No extra framework/weights/archive transfer. Next: visually review each batch,
finalize only if >=24newtrain/8newval remain,then resource preflight and one run.
Original test8 remain sealed; previous artifacts unchanged.

## Small-phone experiment complete - 2026-10-24

The user-approved acquisition, visual review, finalization and single training run
are complete. Downloaded all 52 frozen candidates with 16,390,350 charged bytes
(15.63 MiB of 32 MiB). Reviewed every image; quarantined 10 train and 2 validation
images with explicit, hash-bound reasons. One image had an all-rights-reserved
watermark contradicting cached CC-BY metadata. No substitutions or label changes.
The audit retained 30 new train / 10 new validation, exceeding the 24 / 8 minima;
no additional duplicate conflicts. Merged corpus: 234 train / 62 validation, with
all baseline rows and the original 8 sealed test records preserved.

Run: `D:\NeuroProctorML\runs\phone-small-data-20261024-01`.
Completed 3 epochs, 177 optimizer updates, 59.233 seconds, 259.93 MiB peak tensor
allocation. All data/run artifacts use 357,201,673 bytes (340.65 MiB of 512 MiB);
52,054,720,512 bytes free on D: at final verification. No framework, pretrained
weight or video archive transfer. No training worker remains. The one-run budget
is consumed; remaining time/disk does not authorize another run.

Merged development AP50 selected epoch 2, with fixed score 0.5 / IoU 0.5:

| Cohort | Precision | Recall | F1 | TP / FP / FN | AP50 |
|---|---|---|---|---|---|
| Legacy 52 | 65.71% | 79.31% | 71.88% | 23 / 12 / 6 | 0.66562 |
| New 10 | 75.00% | 8.57% | 15.38% | 3 / 1 / 32 | 0.23654 |
| Merged 62 | 66.67% | 40.63% | 50.49% | 26 / 13 / 38 | 0.43716 |

The legacy cohort improved from baseline F1 68.75% and passed its three preference
checks, but new-subset recall failed the predeclared >=50% condition. None of the
21 small-area phone boxes matched; the 3 new-subset hits were medium-area boxes.
Decision: **DO_NOT_REPLACE_BASELINE**. Keep the expanded weight1 checkpoint
`757743df8a1a8c9e24bcdc3875824d825d7d0303875b0bc58a2ba8970853284c`
as preferred experimental model. There are no prior baseline predictions for the
new subset. Merged and legacy cohorts are not a controlled score comparison.

New best SHA256: `02ec81836cc8d734bfe33418538025f010aaa865e2228e454389ac8a6ff4c1b7`.
All 12 generation hashes and 39 report/artifact hashes verified; best weights equal
the selected epoch checkpoint. Actual optimizer/scheduler step 177, 266 parameter
state entries, 406 changed floating tensors and exact source/config snapshots
verified. All 105 protected files from both previous runs remain unchanged.
All 13 FP / 38 FN are accounted for in the saved merged error ledger. No extra
training/inference, test media access, post-training label edits or threshold
changes occurred during analysis. Four actual fine-tuning experiments are now
complete; none is independently accepted, exported or promoted to the registry.

Reports: `ml/reports/phone-small-data-20261024.json`,
`ml/reports/small-phone-data-20261024.json`,
`ml/reports/small-phone-diagnostics-20261024.json`,
`ml/reports/small-phone-preflight-20261024.json`.
Plan/result: `docs/ml/SMALL_PHONE_DATA_EXPERIMENT.md`; model card updated.
No shared application/interface edits, manual testing request or Git writes.

Next technical decision is a separately bounded input-resolution or architecture
comparison for small instances, or admission of independently grouped webcam
data after rights checks. Repeating this short run is not supported by its result.
Independent real-video admission/evaluation remains unresolved; author grouping
and operator visual review do not establish subject/session independence.

## Next controlled experiment prepared - small-first anchors, 2026-10-24

No new training run or download. CPU training-label geometry analysis identified
a plausible contributor to missed small phones: default SSD anchors have best IoU
<0.25 for all 38 small-area training boxes. Changing only the first scale from
0.2 to 0.05 gives >=0.25 overlap for 35/38 and >=0.5 for 6/38 (previously 0/38).
Medium >=0.5 coverage decreases 32/40 to 23/40; large coverage remains 76/76.
This is geometry, not measured detector recall. No validation/test labels selected
the scale; synthetic zeros supplied feature grids. No media opened or GPU used.

Added `ml/phone_training/model_factory.py` and `anchor_geometry.py`; updated the
owned `pilot.py` to use a validated profile while preserving default behavior.
Head shapes, parameter count 3,440,060 and anchor count 3,234 are unchanged.
Four focused CPU tests pass (6.79 seconds), including default-state equality,
head compatibility, invalid-profile/resolution refusal, train-only geometry and
the existing pilot resource/test-access checks. Actual official weights load
strictly with finite parameters. Scoped Ruff and formatting pass. All 144 checked
prior-run artifacts remain unchanged; eight test images stay sealed.

Prepared `ml/configs/phone-small-anchor-v1.json` (only new setting:
`anchor_profile=small_first_v1`) and
`ml/configs/phone-small-anchor-budget-proposal.json` (PREPARED_NOT_APPROVED).
Same reviewed 234 train / 62 validation, same original weights/settings, fixed
0.5 score/IoU and merged-AP50 checkpoint selection. Compare against the preceding
same-data default-anchor run, with separate legacy-52/new-10/small-area results.
The previous four development-preference checks remain unchanged. Expanded
weight1 remains preferred; no accepted/exported/deployed model exists.

Proposed one run, zero downloads, <=512 MiB additional disk, <=600 seconds,
3 epochs / 200 updates / 2 GiB allocated VRAM. Recheck GPU/RAM/disk/protected
hashes before launch. Prior single-run approvals are consumed; controlling ML
prompt Part 12 requires separate approval for this additional run. No extra
training starts until granted. No shared application/interface edits or Git writes.

Plan: `docs/ml/SMALL_PHONE_ANCHOR_EXPERIMENT.md`.
Reports: `ml/reports/phone-anchor-geometry-20261024.json`,
`ml/reports/small-anchor-preparation-20261024.json`.
Tests: `artifacts/test-results/ml-anchor-profile-preparation-20261024.xml`.

## Approved anchor comparison complete - 2026-10-24

User approval: "Approve this bounded anchor comparison." Marked the bounded
budget APPROVED, verified the prepared config/source hashes, all 296 development
image hashes, exact reviewed dataset and original pretrained weights. No existing
trainer; launch resources passed (3758 MiB GPU free, 17,517,387,776 bytes RAM free,
52,054,720,512 bytes disk free). No applications were stopped or shared code edited.

Run: `D:\NeuroProctorML\runs\phone-small-anchor-20261024-01`.
Completed 3 epochs / 177 updates in 63.960 seconds, 259.93 MiB peak allocation,
337,025,496 bytes retained run output (321.41 MiB of the 512 MiB limit).
Zero downloads or new images. The first anchor scale was the only experimental
change. Same 234 train / 62 validation, original COCO weights and other settings.
Merged AP50 selected epoch 2 with unchanged score 0.5 / IoU 0.5.

| Cohort | Control F1 | Candidate F1 | Candidate precision / recall | TP / FP / FN | AP50 |
|---|---|---|---|---|---|
| Legacy 52 | 71.88% | 67.69% | 61.11% / 75.86% | 22 / 14 / 7 | 0.66328 |
| New 10 | 15.38% | 0.00% | 0.00% / 0.00% | 0 / 0 / 35 | 0.14605 |
| Merged 62 | 50.49% | 44.00% | 61.11% / 34.38% | 22 / 14 / 42 | 0.39731 |

Training geometry improved, but actual validation regressed. Small-area matches
remain 0/21, medium matches fell 4/17 to 0/17, large matches stayed 22/26. Only the
legacy recall preference check passed; legacy F1, legacy FP and new-subset recall
checks failed. **DO_NOT_REPLACE_BASELINE**. Expanded weight1 remains preferred,
SHA256 `757743df8a1a8c9e24bcdc3875824d825d7d0303875b0bc58a2ba8970853284c`.
Do not repeat this short anchor-only recipe or claim geometric coverage is quality.

New best SHA256: `cc150d0ce69e75b731b42565e5b450cec013eb5fc02bda93153323e7f80a1af9`.
Verified all 12 checkpoint generations and 39 artifact hashes, best equals selected
epoch weights, actual optimizer/scheduler step 177, 266 optimizer state entries,
406 changed floating tensors, 25 exact source snapshots and config/data bindings.
All 167 protected previous-run files unchanged. Error ledger accounts for all
14 FP / 42 FN, with nine paired image error changes versus the same-data control.
No post-training label/cohort/threshold/selection changes or extra model runs.

Five real fine-tuning experiments have now completed; none independently accepted.
Original eight test images remain sealed. No export, accepted bundle, registry
promotion or deployment. No training worker remains; this one-run approval is
consumed. Any further training needs its own evidence-based plan and bounded
authorization. No new approval request or automatic retraining loop was started.

Results: `ml/reports/phone-small-anchor-20261024.json`,
`ml/reports/small-anchor-diagnostics-20261024.json`,
`ml/reports/small-anchor-preflight-20261024.json`.
Updated model card and `docs/ml/SMALL_PHONE_ANCHOR_EXPERIMENT.md`.
Prior focused preparation checks remain valid; actual run/checkpoint/metric
verification is complete. No manual testing, shared application edits or Git writes.

## Longer original-anchor optimization prepared - 2026-10-24

Audited saved report curves against actual latest checkpoint scheduler state;
no media opened, no inference/GPU/training/download. Both recent same-data runs
hit the three-epoch ceiling with best AP50 at the final observed epoch. At 177
updates, verified LR was 0.000064556 (3.23% of initial 0.002) under cosine T_max
200. Default-anchor mean augmented training loss fell 4.31185 ->2.83633 ->2.15761;
AP50 was 0.40895 ->0.39616 ->0.43716. Convergence is not established. These curves
justify testing a longer recipe, not an independent quality or causal claim.

Prepared original-anchor convergence config on the same reviewed 234 train / 62
validation and original COCO starting weights: up to 20 epochs, 1200 updates,
600 seconds, 2 GiB allocation, 1 GiB extra disk, zero downloads. Expected 1180
updates and about 395 seconds at the control rate, subject to host load. Early
stop after four completed validation epochs without AP50 improvement. Recovery
interval 200 plus every completed epoch; all generations retained (<=27, estimated
815 MiB). No checkpoint pruning. Same 320px, loss, seed, augmentation and optimizer.
Cosine horizon and stopping patience change with duration; this is an extended
optimization recipe, not a pure one-variable epoch ablation.

Added `ml/phone_training/execution_budget.py` and `convergence_audit.py`, and updated
owned `pilot.py`. Legacy configs retain old 3-epoch/200-update limits. New named
profile requires an explicit approved budget bound to config/data/weights and one
run path before run creation or GPU work. Authorization is snapshotted and bound
into checkpoints/resume. Actual unapproved CLI refused with no run directory.

Four focused CPU tests passed in 2.75 seconds, including limit/profile refusal,
authorization hash/envelope/run binding, actual safe checkpoint scheduler audit
and mismatch refusal, plus existing pilot resource/test-access checks. Scoped
Ruff/formatting pass. All 231 checked previous-run files unchanged. Original eight
test images remain sealed. No shared application/interface edits or Git writes.

Config: `ml/configs/phone-convergence-v1.json`, SHA256
`b2910408405c30fa6ebeafbfd6d3e9987cbe7a6b49899caea04566645c7877fa`.
Budget: `ml/configs/phone-convergence-budget-proposal.json` (PREPARED_NOT_APPROVED).
Plan: `docs/ml/PHONE_CONVERGENCE_EXPERIMENT.md`.
Reports: `ml/reports/phone-convergence-audit-20261024.json`,
`ml/reports/convergence-preparation-20261024.json`.
All four development-preference checks and independent acceptance gates remain
unchanged. Five completed experiments remain experimental; expanded weight1
stays preferred. Further GPU training awaits separate bounded approval under
controlling prompt Part 12; no automatic run or repeated request was started.

## Convergence run approved and active - 2026-10-24

User reply: "Approve this bounded convergence run." Budget now APPROVED. Prepared
source/config hashes, dataset/weights and all 296 development-image hashes passed;
231 protected previous-run files unchanged. GPU free 3724 MiB, free RAM
17,458,786,304 bytes, free disk 51,717,287,936 bytes; no other trainer at launch.
No test image accessed. The real approved-budget gate passed and authorization
was saved/bound into the new run's checkpoints.

One process is training `D:\NeuroProctorML\runs\phone-convergence-20261024-01`,
original anchors/COCO weights, same 234 train / 62 validation. Up to 20 epochs,
1200 updates, 600 seconds, 2 GiB allocated VRAM and 1 GiB added disk. No downloads.
Source/config remains frozen during training. Results are not yet finalized.
No shared application/interface edits, user-app changes or Git writes.

## Approved convergence run complete - 2026-10-24

The separately approved longer run completed by its planned early-stopping rule:
7 completed epochs, 413 optimizer updates, 116.769 seconds. Best merged AP50 was
at epoch 2; the following four validation epochs did not exceed it. Peak tensor
allocation 273,051,136 bytes (260.40 MiB); retained run output 313,603,545 bytes
(299.08 MiB of 1 GiB). No downloads or new images; all 11 generations retained.
No trainer remains running. The one-run approval is consumed.

Run: `D:\NeuroProctorML\runs\phone-convergence-20261024-01`.
Same reviewed 234 train / 62 validation, original anchors/COCO weights. Selected
epoch 2 by merged AP50, with fixed score 0.5 / IoU 0.5:

| Cohort | Control F1 | New F1 | New precision / recall | TP / FP / FN | AP50 |
|---|---|---|---|---|---|
| Legacy 52 | 71.88% | 68.57% | 58.54% / 82.76% | 24 / 17 / 5 | 0.69708 |
| New 10 | 15.38% | 23.81% | 71.43% / 14.29% | 5 / 2 / 30 | 0.37436 |
| Merged 62 | 50.49% | 51.79% | 60.42% / 45.31% | 29 / 19 / 35 | 0.50161 |

Merged AP50 improved 0.43716 ->0.50161 and new-subset recall 3/35 ->5/35, but
all five hits were medium-area. Small-area recall is still 0/21. Legacy FP rose
12 ->17. Only legacy recall passed the four preference checks; legacy F1, legacy
FP and new-subset recall failed. **DO_NOT_REPLACE_BASELINE**. Expanded weight1
remains preferred, SHA256
`757743df8a1a8c9e24bcdc3875824d825d7d0303875b0bc58a2ba8970853284c`.

After selected epoch 2, augmented training loss fell 2.28855 ->1.62537 while
validation AP50 ended at 0.38001. Final actual LR was 0.00147024, 73.51% of its
initial value. This supports investigating overfitting/optimization/domain or
small-object representation, not spending unused budget on this same run.
Absolute convergence and a unique causal explanation are not established.
Improvement by epoch 2 cannot be assigned to extra epochs alone because the
cosine horizon changed. No post-training threshold/label/cohort/selection edits.

Best SHA256: `ec13da64a0632e9cad0020f23751cf69d541beec7ffda2d38814832b178a1855`.
Verified all 11 generations and 42 artifact hashes, selected-epoch equality,
actual optimizer/scheduler step 413, 266 optimizer state entries, 406 changed
floating tensors, 27 exact source snapshots and authorization/config/data
bindings. All 231 protected previous-run files remain unchanged. Error ledger
accounts for 19 FP / 35 FN; 11 paired image error changes versus the same-data
control are retained. Analysis adds no training or model-inference steps.

Six real experiments completed; none independently accepted. Original eight test
images remain sealed. No export, accepted bundle, registry promotion or deployment.
No shared application/interface edits, manual testing request, user-app changes,
Git writes or additional training/approval loop. Results/model card updated.

Reports: `ml/reports/phone-convergence-20261024.json`,
`ml/reports/convergence-diagnostics-20261024.json`,
`ml/reports/phone-convergence-result-audit-20261024.json`,
`ml/reports/convergence-preflight-20261024.json`.
Plan/result: `docs/ml/PHONE_CONVERGENCE_EXPERIMENT.md`.

## Controlled 512px comparison prepared - 2026-10-24

No new training, real-media inference, downloads or GPU use. Saved predictions
show IoU>=0.5 candidates for 13/21 fixed small objects at retained scores, five
at score>=0.25 and none at>=0.5. Eight have no sufficiently overlapping retained
candidate. This is per-object availability, not one-to-one recall; no threshold
was tuned. Confidence and localization limitations remain unresolved.

Verified actual CPU transform/backbone/head at 512px: first grid32x32 vs20x20,
8190 anchors vs3234, same 3,440,060 parameters and original normalized scales.
Input pixels increase2.56x. Normalized anchor mismatch remains: all38 fixed-small
training objects still have best anchor IoU<0.25. Higher resolution is a hypothesis
about appearance/spatial detail, not a verified improvement or anchor-size fix.

Added `ml/phone_training/resolution_audit.py`, extended `execution_budget.py` with
purpose-specific `resolution_v1` limits while preserving legacy/convergence
limits, and added `ml/tests/test_resolution_preparation.py`. Seven focused checks
pass in9.42seconds, including finite CPU synthetic forward/backward without an
optimizer step, fixed-area diagnostics and test/altered-truth refusal, old/new
profile bounds and wrong-purpose/insufficient-budget refusal. Official pretrained
weights load strictly on CPU with finite parameters. Actual unapproved CLI also
refused before run creation/GPU use. Scoped Ruff/formatting pass. All300 checked
previous-run files remain unchanged. Real512px GPU memory/time are unmeasured.

Prepared `ml/configs/phone-resolution-v1.json`: original COCO weights, same234train/
62validation, 512px, batch2/accum2, FP32, same seed/optimizer/loss/augmentations,
cosine horizon1200, 20epoch ceiling and AP50 patience4. Only learned-model change
is input size; named profile and wall ceiling1200sec authorize its resource cost.
One run proposed, no downloads, <=20min/20epochs/1200updates/2GiB allocation and
1GiB additional disk. Expected1180updates, <=27retained generations, conservative
911MiB run output, rough854sec duration at input-pixel-scaled prior rate.

Frozen development IDs/box indices in
`ml/configs/phone-development-cohorts-v1.json`:52legacy/10new/21small objects,
area reference320px. Future512px evaluation must report these same21 objects;
native512 area categories cannot replace them. Original8test images stay sealed.
MergedAP50 selection, score0.5/IoU0.5 and all four preference/acceptance gates stay
fixed. Expanded weight1 remains preferred; six experiments remain not accepted.

Config SHA256 `4038ed242261135b038c6de91787871c98c7fd783a940f3f6b2aa743778b514d`.
Cohort SHA256 `b6f4b9fbfdadacc6e74ac435bf9776478c51e499ad0ea7fea4b0e77ab395baa4`.
Budget `ml/configs/phone-resolution-budget-proposal.json`:PREPARED_NOT_APPROVED.
Plan `docs/ml/PHONE_RESOLUTION_EXPERIMENT.md`.
Reports `ml/reports/phone-resolution-audit-20261024.json` and
`ml/reports/resolution-preparation-20261024.json`.
Separate approval required by controlling promptPart 12: prior one-run approvals
consumed and wall limit increases. No automatic training, manual testing request,
shared application/interface edits, user-app changes or Git writes.

## Additional CPU resolution probe complete - 2026-10-24

Performed ordinary bounded CPU evaluation before requesting another GPU training
budget: same convergence checkpoint, original62development images,320px and512px,
fixed0.5score/IoU and320px reference-area buckets.124actual forward passes,
33.969seconds (180sec ceiling), two CPU threads, zero optimizer updates or GPU use.
Input data/checkpoint/cohort hashes bound; original test images never opened.

CPU320 exactly reproduced saved GPU TP/FP/FN,precision/recall/F1 andAP50. CPU512
regressed: merged F1 51.79% ->17.54%, AP50 0.50161 ->0.06012,29TP/19FP/35FN ->
10TP/40FP/54FN. Both have0/21fixed-small matches. Decision:
DO_NOT_CHANGE_EXISTING_INFERENCE_RESOLUTION. Applying320-trained weights at512
is not a valid drop-in quality improvement. Separately trained512 performance
remains unmeasured; this probe does not prove or rule it out.

Added `ml/phone_training/cpu_resolution_probe.py`; actual bounded execution passed
and scoped Ruff/format checks pass. Predictions/report retained under
`D:\NeuroProctorML\evaluations\phone-resolution-cpu-20261024-01` (about1.43MiB).
Tracked report `ml/reports/phone-resolution-cpu-probe-20261024.json` contains full
metrics, provenance and artifact hashes. Updated plan/model card/preparation
evidence to distinguish earlier synthetic checks from this real CPU evaluation.
Six fine-tuning experiments remain complete; this adds two inference profiles,
not training runs. No new downloads, test access, deployment/model preference
change, shared application/interface edits or Git writes. The proposed512px
training budget remains PREPARED_NOT_APPROVED.


## Approved 512px experiment running - 2026-10-24

User approved one bounded 512px fine-tuning run. Preflight passed; run
`D:/NeuroProctorML/runs/phone-resolution-20261024-01` started with existing
234 train/62 development validation images and original pretrained weights.
Limits: 20 minutes, 20 epochs, 1,200 updates, 2 GiB allocated VRAM, 1 GiB disk;
early stopping enabled. No downloads, no test media, no promotion.


## Approved 512px experiment complete - 2026-10-24

The approved 512px run completed 9 epochs / 531 updates in 250.469
seconds, stopping after four completed validation epochs without improved merged
AP50. Peak allocation 562.28 MiB; retained run output 354.38 MiB. No downloads.
Same reviewed 234 train / 62 development validation images, original COCO weights,
original anchors and fixed score 0.5 / IoU 0.5. Merged AP50 selected epoch 4 (zero based).

| Development cohort | Accuracy | Box precision | Box recall | Box F1 | TP / FP / FN | AP50 |
|---|---|---|---|---|---|---|
| Legacy 52 | 65.38% | 54.17% | 89.66% | 67.53% | 26 / 22 / 3 | 0.71008 |
| New 10 | 70.00% | 42.86% | 8.57% | 14.29% | 3 / 4 / 32 | 0.20764 |
| Merged 62 | 66.13% | 52.73% | 45.31% | 48.74% | 29 / 26 / 35 | 0.43230 |

Compared with the controlled 320px convergence reference, merged AP50 fell
0.50161 ->0.43230 and F1 51.79% ->48.74%; FP rose 19 ->26 with the same 29 TP.
Legacy recall improved 24/29 ->26/29, but FP rose 17 ->22 and F1 fell
68.57% ->67.53%. New-subset recall fell 5/35 ->3/35. These mixed development
results do not establish a general causal effect of resolution.

Frozen 320px-area recall remains 0/21 small, with 5/17 medium and 24/26 large.
All three new-subset hits are medium-area. The area definition and object cohort
were preserved; no threshold tuning. Three of four frozen preference conditions
fail: legacy F1, legacy FP and new-subset recall. Keep the earlier expanded
weight1 checkpoint preferred experimentally. No model accepted, exported or promoted.

All 13 generations / 75 saved artifact hashes, actual optimizer/scheduler
state and 29 source files verified. Selected best weights equal the epoch-4
checkpoint; all 300 protected previous files remain unchanged. Test images stay
sealed. One-run approval consumed; no additional training was launched.

Report: `ml/reports/phone-resolution-20261024.json`. Model card and execution
plan updated. Seven actual fine-tuning experiments; none independently accepted.
No shared application/schema/registry interface or Git history changed.


## CPU crop inference development - 2026-10-24

Owned additions: `ml/phone_training/tiled_inference.py`, `cpu_tiled_probe.py`,
`ml/tests/test_tiled_inference.py`, frozen policy and ML experiment documentation.
Four focused checks pass. Zero-download CPU inference only: 248 new crop forwards,
240-second wall limit, two CPU threads, 64 MiB output cap, same62development IDs.
No GPU training, test access or shared interface changes. Original training
approvals remain consumed. Prior375artifacts verified before evaluation.


## Crop pipeline complete; Model 02 data preparation started - 2026-10-24

Implemented overlapping crop geometry, coordinate remapping and cross-view
NMS, with one frozen CPU experiment on all 62 development images. It completed
248 additional crop forwards in 34.766 seconds, using two CPU threads
and 3.22 MiB output. Existing full-frame predictions were reused.
Zero training/GPU use/downloads/test-media access; seven trained experiments remain.

| CPU development profile | Precision | Recall | F1 | TP / FP / FN | AP50 | Fixed-small matches |
|---|---|---|---|---|---|---|---|
| Original full frame | 60.42% | 45.31% | 51.79% | 29 / 19 / 35 | 0.50161 | 0 / 21 |
| Full frame + same merge NMS | 60.42% | 45.31% | 51.79% | 29 / 19 / 35 | 0.50114 | 0 / 21 |
| Full frame + four crops | 39.64% | 68.75% | 50.29% | 44 / 67 / 20 | 0.45998 | 7 / 21 |

The same 21 small truth objects remain fixed at the 320px area definition.
Crop inference recovers 7/21 previously missed small objects. New10 recall rises
5/35 ->19/35 (54.29%), with 19 TP / 4 FP / 16 FN; F1 is 65.52%.
However, legacy52 FP rises 17 ->63 and legacy F1 falls 68.57% ->42.74%.
Merged F1 falls 51.79% ->50.29% despite recall rising 45.31% ->68.75%.
These comparisons use the convergence checkpoint, not the preferred expansion.

Two frozen preference checks fail (legacy F1 and FP), so keep expanded weight1
preferred. This pipeline is not accepted or integrated. No threshold or crop
search followed the result. The added-view timing excludes the cached global
forward: a live pipeline needs five views, and webcam FPS remains unmeasured.
All 375 protected previous artifacts and 31 captured source files passed integrity
checks. Four focused engineering checks passed; no broad suite was repeated.

Added isolated `ml/person_training/metadata_audit.py` and person model card.
Cached official metadata inventory selected 64 review candidates (24 one-direct-box,
24 multiple-direct-box, 16 human-absence), with 64 unique author proxies, excluding
304 reserved phone IDs and their authors. No new images, weights or packages;
no image views, GPU work or task-specific person training. Labels are explicitly
incomplete candidates, not exhaustive counts or independent evaluation. Missing
human labels are never treated as negative. Two focused annotation checks pass.
Next dependencies: exhaustive/hierarchy/MIAP assessment, rights/visual review,
fresh publisher-train candidates and leakage audits. No shared contracts changed.

Ready for model integration: NO. Artifacts: crop report/predictions, person
candidate metadata plan/audit, roadmap and model cards. No model export,
promotion, application changes or Git writes. Full reports:
`ml/reports/phone-tiled-cpu-20261024.json`,
`ml/reports/person-metadata-audit-20261024.json`.


## Model 02 hierarchy/MIAP reconciliation and train candidates - 2026-10-24

Completed isolated additions in `ml/person_training/annotations.py`,
`prepare_validation.py`, `prepare_train.py` and approval-gated
`fetch_train_annotations.py`, with focused tests and ML documentation.
No shared contracts, application code, Git index or history changed.

Fetched 2,649,162 bytes of official hierarchy, MIAP validation CSV and data card,
with publisher MD5/SHA256 receipts. Charged original approved metadata allowance;
remaining unreserved bytes are 2,781,749. All conservative earlier charges retained.
MIAP validation has 23,940 rows / 7,410 images. Of the initial 48 positive candidates,
36 are MIAP-covered and 10 have changed box counts. Complete 64-case ledger retained:
51 reconciled, 12 outside MIAP, 1 requires group/depiction review. Revised validation
has 24 single-box / 24 multiple-box MIAP positives plus 16 hierarchy-checked absences,
retaining 51 original IDs. No person model inference informed these selections.

Streamed existing train metadata in 75.281 seconds under 180 seconds and an 8,192-image
candidate-pool limit. Selected 192 provisional candidates (64 single-box, 64 multiple-box,
64 absence), distinct from the 64 validation authors and all reserved phone authors.
All 256 image IDs/authors are distinct; verified subject/session separation remains
unknown. No new person images opened/downloaded, no GPU or task-specific training.
Training candidates still need exhaustive MIAP reconciliation and visual review.

Prepared one official MIAP training-annotation download: expected 37,065,903 bytes,
new 40 MiB transfer / 64 MiB disk maximum, no images/weights/test annotations or GPU.
It exceeds the original remaining allowance, so separate approval is required by
controlling Part 12. Fetcher is PREPARED_NOT_APPROVED. Two authorization checks and
the actual unapproved CLI refuse before any network client/transfer-ledger state.
Four annotation/split checks pass; six focused checks total, no broad suite rerun.

Reports: `person-validation-reconciliation-20261024.json`,
`person-train-candidates-20261024.json`, `person-miap-source-evidence-20261024.json`
under `ml/reports/`. Plan: `docs/ml/PERSON_MIAP_ANNOTATION_FETCH.md`.
Ready for model integration: NO. No accepted count/identity/accuracy metrics,
model export or registry promotion. Phone preference unchanged; seven earlier
fine-tuning experiments remain experimental.


## Approved MIAP training metadata acquisition in progress - 2026-10-24

User approved one metadata-only MIAP training CSV fetch, 40 MiB cumulative
transfer / 64 MiB disk. Exact approved proposal and evidence are recorded in
`ml/configs/person-miap-train-budget-proposal.json` and
`ml/reports/person-miap-train-preflight-20261024.json`. Transfer runs against the
pinned official ETag with persistent accounting. No person images, GPU training,
model weights or test annotations. Reconciliation code is prepared in the isolated
`ml/person_training/reconcile_train.py`. Five focused checks pass for indexing,
complete candidate ledgers, malformed IDs and authorization fixtures. Test fixtures
now explicitly use unapproved status instead of inheriting the mutable live ledger.


## Approved person-training metadata complete and reconciled - 2026-10-24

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

Owned additions: `ml/person_training/reconcile_train.py`, focused reconciliation
checks, approved metadata report/verification and updated person model card and
ML docs. Authorization test fixtures now explicitly reset mutable live approval
state before testing refusal. The actual approved fetch and local reconciliation
succeeded. No shared API/schema/application edits or Git writes.

Reports: `person-miap-train-source-20261024.json`,
`person-train-reconciliation-20261024.json`,
`person-miap-train-verification-20261024.json` under `ml/reports/`.
Ready for model integration: NO. Current image-acquisition budget: NONE.
Seven earlier phone fine-tuning experiments remain experimental; preferred phone
checkpoint unchanged. No new GPU run or model quality metric is claimed.


## Model 02 person image acquisition/review prepared - 2026-10-24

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

Owned additions: `ml/person_training/acquire_images.py`, `review_images.py`,
focused image-acquisition checks, budget proposal and ML docs/reports. All earlier
candidate plans and model artifacts preserved. No shared API/schema/application
or Git writes. The prior MIAP approval is complete and explicitly excluded images;
original unreserved allowance 2,781,749 bytes is insufficient. Controlling Part 12
requires a separate download approval. No current image-acquisition authorization,
no ready-for-training dataset and no accepted person model.


## Current integration work - 2026-10-28

The user's new Complete AI Integration Master Prompt supersedes the old ML-only
shared-file ownership restriction while Antigravity is inactive. Active request
is preserved in docs/ai/AI_INTEGRATION_USER_PROMPT.md. Existing dirty software
and seven earlier phone experiments are preserved. No commits/pushes/deployment.

Approved person acquisition/review is complete: 256 images, 79.12 MiB charged,
zero failures; 22 contact sheets inspected, 72 quarantined and 184 provisional.
No source-rights/exhaustive-label clearance, person training or acceptance.

Sania source cloned at 9da40d98785234db98fe16889844514afd564400; original models
and videos preserved in ignored staging. YOLO12 phone and existing COCO SSDLite
person ran on actual local GTX 1650 Ti GPU and CPU. YOLO8 file invalid (2 bytes).
YOLO12 development P/R/F1 = 0.382353/0.406250/0.393939 on reused 62-case
validation, TP/FP/FN=26/42/38, small phone recall 0/21. No fresh acceptance set.
No model qualifies; all detector flags remain disabled, no new training.

CPU dlib extracted 68 landmarks on 18 of 23 decoded sampled frames; five NO_FACE
and one failed terminal decode. Head/eye estimates remain unvalidated diagnostics.
New modular loaders, qualification checks, temporary IoU tracking, per-session
worker and official video-only LiveKit subscriber are implemented. Actual native
RTC peer connection timed out twice, so real worker frame reception is unverified.
Application-owned worker grant/protected publisher wiring is still pending.

Shared edits: additive capability/model/track contracts + generated interfaces,
camera/latest query, attempt-state ingestion guard, temporal unknown/gap/capability
fixes, stored-observation panel in existing live dashboard. Existing production
registry/tenant/evidence architecture preserved. No fake AI events/screenshots.
32 monitoring checks pass; focused API 141 pass/1 skip; real PostgreSQL observation
case and disposable migration round-trip pass; selected frontend 16 pass; typecheck
and build pass; agent-browser desktop/mobile unavailable-state check passes.
New-runtime local audit: 26 packages, zero known advisories after repairs.

Full status: docs/ai/AI_FINAL_INTEGRATION_STATUS.md. Full application E2E: NOT
COMPLETE. Remaining gates: fresh trustworthy rights-reviewed benchmark, model
quality/rights, native RTC connectivity and application worker/event/evidence wiring.

## 2026-10-28 protected camera continuation

No new training/download or model enablement. Private session-backed camera authority, durable source checks, protected observation ownership and worker-only consumers implemented; schema 0026 applied locally after backup. Current PostgreSQL authority scenarios: 3 passed; temporal integration: 1 passed; scoped media checks: 8 passed. An initial native+SQL run passed, but SFU recreation subsequently failed; current native revision is not verified. Full integration and Sprint 25 acceptance remain incomplete. See docs/ai/AI_FINAL_INTEGRATION_STATUS.md and integration-evidence-manifest-v2-20261028.json.
