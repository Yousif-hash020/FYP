# Targeted small-phone development experiment

Status: **COMPLETED; EXPERIMENTAL, NOT ACCEPTED**, 2026-10-24.

User approval: "Approve small-phone data and bounded run." Frozen plan/config/
baseline hashes and the disk floor were checked before acquisition.

The original52-image development validation corpus contains no phone boxes with
area<32^2 after square320px resize. Doubling negative-image loss did not improve
the previous run. This experiment addressed missing positive data coverage;
the retained expanded weight1 checkpoint remains the preferred experiment.

## Executed result

Acquired all 52 candidates with 16,390,350 charged bytes (15.63 MiB). Visually reviewed
every image and quarantined 12 (10 train / 2 validation): mixed tablets/cordless phones/
recorders, uncertain device identity, duplicate boxes, screen depictions, and one
visible all-rights-reserved watermark conflicting with cached CC-BY metadata.
Originals, publisher boxes and review reasons are retained. No replacements or
post-training label changes. Duplicate/group audit rejected no further images.

Retained 30 new train / 10 new validation, meeting the 24 / 8 minima. The merged corpus has
234 train (118 positive / 116 negative), 62 validation (37 / 25), and 8 unchanged sealed test
records. Fresh validation contains 35 phone boxes, 21 with resized area<32^2.
Dataset SHA256: `2d105780f9be0771cbae2003b4d1c93b7fc8945dc8a311c2c9003b468406741d`.

One run completed 3 epochs / 177 updates in 59.233 seconds, with 259.93 MiB peak tensor
allocation. Initialization and all training settings followed the frozen plan.
Merged AP50 selected epoch 2; score/IoU thresholds remain 0.5 / 0.5.

| Development cohort | Images / boxes | Precision | Recall | F1 | TP / FP / FN | AP50 |
|---|---|---|---|---|---|---|
| Original baseline on legacy 52 | 52 /29 | 62.86% | 75.86% | 68.75% | 22 /13 /7 | 0.64265 |
| New checkpoint on legacy 52 | 52 /29 | 65.71% | 79.31% | 71.88% | 23 /12 /6 | 0.66562 |
| New checkpoint on new subset | 10 /35 | 75.00% | 8.57% | 15.38% | 3 /1 /32 | 0.23654 |
| New checkpoint on merged 62 | 62 /64 | 66.67% | 40.63% | 50.49% | 26 /13 /38 | 0.43716 |

Legacy 52 passes its three preference checks. New-subset recall fails the >=0.5
condition, so **DO_NOT_REPLACE_BASELINE**. Of 21 small-area boxes, 0 matched; the 3 true
positives are medium-area boxes. This is diagnostic recall, not small-object AP.
There are no previous baseline predictions on the new subset. Merged and legacy
scores are different cohorts and must not be treated as a controlled comparison.

Best SHA256: `02ec81836cc8d734bfe33418538025f010aaa865e2228e454389ac8a6ff4c1b7`.
All 12 checkpoint-generation hashes, exact source/config snapshots, actual latest
optimizer/scheduler step 177, and selected-epoch weight equality pass verification.
All 105 protected files from the two previous runs remain unchanged. Test media
was not opened or inferred. No independent acceptance, export or registry action.

Evidence: [experiment report](../../ml/reports/phone-small-data-20261024.json),
[data review](../../ml/reports/small-phone-data-20261024.json),
[saved-prediction diagnostics](../../ml/reports/small-phone-diagnostics-20261024.json).
The one-run approval is consumed. No trainer remains running. A further experiment
requires its own concrete bounded plan and approval; unused time is not another run.

## Frozen candidate plan, already executed offline

Read the existing Open Images annotation/license metadata; no new image download
or model inference was needed. Selected52 new candidates:40train/12validation,
with52 distinct publisher authors. Excluded every prior attempted image and author,
including quarantines and failures. Selection does not use model predictions.

The criterion is at least one publisher phone box with normalized area>=0.001
and<0.01, equivalent to area102.4..<1024pixels after square320px resize. All other
phone boxes remain in each image. Group/depiction/contradictory or invalid labels
are filtered using existing annotation validation. Publisher image records must
list CC-BY-2.0 with attribution and zero rotation before acquisition.

Of4,312 official train phone-box images,117 met the area/label criterion and92 had
zero-rotation attribution records. The official validation pool had no qualifying
images. The new12 local development-validation candidates therefore come from
official training data, with fresh author groups separated from old/new training.
No official validation/test image is moved into training, and no existing image
changes its split. The40-image training quota is below the requested52 because
the remaining eligible author groups were exhausted; no exclusion was relaxed.

Plan: `D:\NeuroProctorML\datasets\phone-openimages-v1\small-phone-plan-v1.json`.
SHA256 `52404b9328ee0ec114490151cbd1660c4bab3b2337ca138a9b6dbc07f81db4e1`.
Summary: `ml/reports/small-phone-plan-20261024.json`.
These were publisher labels pending the completed operator review described above.

## Approved resource envelope and conditions

| Resource | Limit |
|---|---|
| Additional image transfer, failed/resumed bytes included | 32MiB |
| Candidate images | Frozen52 only; no substitutions |
| Additional disk including checkpoint generations | 512MiB; leave20GiB free |
| Extra framework/weights/video archive transfer | None |
| Training runs | One, after review/audits pass |
| Compute | At most600seconds,200updates,3epochs,2GiB GPU allocation |
| Minimum newly reviewed images | 24train /8validation |
| Merged corpus bounds | 228..244train /60..64validation |
| Test | Original8 records/media preserved; no viewing or inference |

If transport, review or duplicate checks leave fewer than24train/8validation new
images, stop without training. Do not replenish samples or weaken minima. Keep
all raw labels/media, receipts and quarantine reasons. The original204train and
52validation records are preserved; new conflicting duplicates are excluded.

Use the same official pretrained weights,320px,batch2,accumulation2,FP32,seed24023,
optimizer,augmentations and implicit negative-loss weight1.0 as the expanded
baseline. The failed weight2 checkpoint is not the initialization. Freeze
score0.5 /IoU0.5 and choose the new checkpoint by merged development-validation
AP50. Do not repeat training or tune on the original image test.

Report the legacy52 validation IDs separately from the newly added small-phone
subset and from the combined development score. Cohort changes must be visible;
there are no prior baseline predictions for new images. The development preference
rule is legacy52 F1>0.6875,FP<=13,recall>=22/29,plus new-small-subset box recall>=0.5.
This is not independent acceptance or a replacement for the >=90% quality targets.
Retain the existing experimental model unless all preference checks pass.

Before launch, verify GPU>=2304MiB free,RAM>=4GiB free,free disk floor,all hashes,
completed review and no existing training worker. Stop on nonfinite loss/gradients,
OOM,integrity failures or any budget bound. No applications are terminated.

## Reviewable implementation

- `prepare_small_phone.py`: offline area/source selection; completed.
- `small_phone.py acquire`: requires explicit approved, hash-matching budget before
  any request; two reserved-byte workers, pinned official image URL construction.
- `review_next.py --revision small-phone-v1`: render review batches with bound
  image/box evidence. Every acquired image requires explicit operator review.
- `small_phone.py finalize`: recompile review decisions, verify frozen annotations,
  remove new duplicate conflicts, preserve baseline/test rows and enforce minima.
- `ml/configs/phone-small-data-v1.json`: same baseline training settings with
  increased reviewed-corpus minima.
- `ml/configs/phone-small-data-budget-proposal.json`: exact proposed limits and hashes.

Executed workflow (preserve completed run directories; do not repeat this run):

```powershell
$env:PYTHONPATH = 'ml'
D:\NeuroProctorML\.venv\Scripts\python.exe -X utf8 -m phone_training.small_phone acquire
D:\NeuroProctorML\.venv\Scripts\python.exe -X utf8 -m phone_training.review_next --revision small-phone-v1
# Inspect every rendered page and save bound decisions before finalization.
D:\NeuroProctorML\.venv\Scripts\python.exe -X utf8 -m phone_training.small_phone finalize
D:\NeuroProctorML\.venv\Scripts\python.exe -X utf8 -u -m phone_training.pilot `
  --config ml/configs/phone-small-data-v1.json `
  --dataset D:\NeuroProctorML\datasets\phone-openimages-v1\small-phone-v1\reviewed-dataset-v1.json `
  --root D:\NeuroProctorML\datasets\phone-openimages-v1 `
  --weights D:\NeuroProctorML\pretrained\ssdlite320_mobilenet_v3_large_coco-a79551df.pth `
  --weights-sha256 a79551df90c79834bcd3bb3845ef9d966b5449a3a9b2833ae8404778ca5d65d2 `
  --run D:\NeuroProctorML\runs\phone-small-data-20261024-01
```

Three focused checks pass: prior-author exclusion/source split preservation,
unapproved/changed/oversized budget refusal,and exact phone metadata filtering.
These preparation checks preceded approval; actual acquisition, review,
finalization and training results are recorded above.
Evidence: `ml/reports/small-phone-preparation-20261024.json` and
`artifacts/test-results/ml-small-phone-preparation-20261024.xml`.

## Separate raw-video access findings

Raw webcam acceptance remains pending. Bounded direct MSU requests also timed out;
request evidence is retained under`D:\NeuroProctorML\source-metadata\msu-oep-20261024`.
The [Roboflow version page](https://universe.roboflow.com/online-exam-cheating-detection-kvdul/online-proctoring-system-x27ou-e7abr/dataset/1)
lists22,440train/1,822validation/911test images and3 outputs per training example.
The arithmetic22,440/3+1,822+911=10,213 reconciles the version total with the overview
if every source train example produces exactly3outputs; this is an inference,
not a verified export inventory. Original rights and subject/session mapping are
still unresolved. Its download-page fetch timed out.

FPI-Det's publisher-linked Google Drive page exposed only a sign-in link in the
retrieved view; complete archive access/size was not verified. The linked
[original competition](https://www.datafountain.cn/competitions/506) exposes a
competition agreement label but did not resolve image usage terms. Do not infer
permission for those originals from the repository's software license alone.
No source owner was contacted and no credential was requested.

This small-phone corpus remains still-image development data, with publisher
author grouping only. It does not solve the missing independent webcam/subject/
session evidence and cannot authorize acceptance,packaging or registry promotion.

The [controlling ML prompt](AI_ML_OWNERSHIP_PROMPT.md),Part12,says
"Request separate approval when exceeding a known limit." All prior single-run
approvals, including this small-phone experiment, are consumed. The user approved
this transfer and run; any additional run needs a new bounded authorization.
