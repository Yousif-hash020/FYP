# Priority AI training workstream

## Current work - Model 02 image acquisition prepared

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

## Previous milestone - Model 02 metadata reconciliation complete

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

See `docs/ml/PERSON_DATA_PREPARATION.md` and
`ml/reports/person-train-reconciliation-20261024.json`.

## Latest phone development - CPU crop inference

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

Report: `ml/reports/phone-tiled-cpu-20261024.json`.

## Latest result - approved 512px fine-tuning, 2026-10-24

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

Full evidence: `ml/reports/phone-resolution-20261024.json`. Seven real training
experiments are complete; none has independent image/video acceptance.

The earlier CPU scale-only probe regressed when 320px-trained weights were used
at 512px. It remains separate evidence: `ml/reports/phone-resolution-cpu-probe-20261024.json`.

## Previous result - longer original-anchor optimization, 2026-10-24

The approved run completed 7 epochs / 413 updates in 116.769 seconds, stopping
after four validation epochs without improved merged AP50. Peak allocation was
260.40 MiB; run output 299.08 MiB. No downloads. Same reviewed 234 train / 62
validation, original anchors/COCO weights. Merged AP50 selected epoch 2.

Merged AP50 improved 0.43716 ->0.50161; new-subset recall improved 3/35 ->5/35.
Small-area recall remains 0/21, legacy F1 was 68.57% with 17 FP, and three
preference conditions failed. Keep expanded weight1 preferred. Later epochs had
lower augmented loss but worse validation AP50; more of this run is unsupported.

All 11 generations / 42 artifact hashes, source/config/authorization and actual
optimizer state verified. Prior 231 files unchanged. Six real experiments now
complete; none independently accepted. Test images remain sealed; no trainer,
export or registry promotion. One-run approval consumed. Full evidence:
`ml/reports/phone-convergence-20261024.json` and
`docs/ml/PHONE_CONVERGENCE_EXPERIMENT.md`.

## Earlier preparation - longer original-anchor optimization, 2026-10-24

The recent three-epoch runs do not establish convergence: best AP50 occurred at
the final observed epoch, while actual LR had decayed to 3.23% of its initial
value after only 177 updates. This is verified saved scheduler/curve evidence,
not proof that more training will improve independent quality.

Prepared one original-anchor run using the same reviewed 234 train / 62 validation
and original starting weights, up to 20 epochs / 1200 updates / 600 seconds,
2 GiB VRAM allocation / 1 GiB additional disk, no downloads. Early stopping and
all fixed cohort/selection/preference gates remain. New profile requires explicit
approved, input-hash/run-bound authorization; legacy pilot limits remain intact.
Four focused checks and actual unapproved CLI refusal passed at preparation.
The user later approved the single run; its completed result appears above.
Plan: `docs/ml/PHONE_CONVERGENCE_EXPERIMENT.md`.

## Earlier result - controlled small-first anchors, 2026-10-24

The separately approved anchor comparison completed 3 epochs / 177 updates in
63.960 seconds, with 259.93 MiB peak tensor allocation and 321.41 MiB run output.
No downloads; same reviewed 234 train / 62 validation. Merged AP50 selected epoch 2.
At fixed 0.5 score/IoU, legacy F1 regressed from the same-data control's 71.88% to
67.69%, and new-subset recall fell from 3/35 to 0/35. Small-area recall remained
0/21; medium matches fell from 4/17 to 0/17. Three preference checks failed.

Retain the expanded weight1 model preferred; the new candidate is not accepted.
All 12 generations/source/config bindings and 167 protected prior-run files pass
verification. Test media stays sealed; no trainer remains. Five actual training
experiments are complete. This one-run approval is consumed; no extra run, export
or registry promotion. Full outcome: `ml/reports/phone-small-anchor-20261024.json`.

## Earlier preparation - small-first anchor geometry, 2026-10-24

CPU analysis of training labels found that none of 38 small-area phone boxes has
best-anchor IoU >=0.25 under the default SSDLite anchors. A controlled first-scale
change 0.2 to 0.05 raises this geometry coverage to 35/38, with a medium-box
tradeoff. It is not a measured model-quality result. No new training or download.

The model factory preserves the default model and supports the explicit profile;
four focused checks and actual official-weight CPU loading pass. Same reviewed
234 train / 62 validation and frozen comparison criteria. A concrete zero-download
single-run plan is ready, capped at 512 MiB disk, 600 seconds, 3 epochs, 200 updates
and 2 GiB VRAM. The user later supplied the separate approval and the run
completed as reported above. Details: `docs/ml/SMALL_PHONE_ANCHOR_EXPERIMENT.md`.

## Earlier result - small-phone data experiment, 2026-10-24

The approved acquisition/review/run is complete. All52 images acquired within
32 MiB (15.63 MiB charged); 12 quarantined, 30 new train / 10 new validation retained.
The merged 234 train / 62 validation corpus preserved all baseline rows and 8 sealed
test records. No new weights, framework or video archive download.

One run completed 3 epochs / 177 updates in 59.233 seconds,259.93 MiB peak tensor allocation.
Merged AP50 selected epoch 2. At fixed 0.5 score / IoU,legacy 52 F1 improved 68.75% to
71.88% (23TP/12FP/6FN),but new-subset recall was 3 / 35=8.57%, failing the frozen
>=50% condition. None of 21 small-area boxes matched. Keep the previous expanded
weight1 checkpoint preferred. This is development evidence, not acceptance.

Four actual fine-tuning experiments have completed. Checkpoints/source/config
verified; no trainer is running and this one-run approval is consumed. Test media
remains sealed. Independent real-video evaluation, export and registry acceptance
remain unperformed. Detailed cohorts and integrity/resource evidence:
`ml/reports/phone-small-data-20261024.json` and
`docs/ml/SMALL_PHONE_DATA_EXPERIMENT.md`.

## Video evaluation engineering update - 2026-10-24

Implemented a bounded CPU-only scorer for saved timestamped phone predictions,
with separate frame/event metrics and false alerts per exam hour. Five focused
synthetic cases pass; they are not model-quality measurements. The actual empty
real-video scaffold returns NOT_EVALUATED /NO_VIDEO_CORPUS with null metrics.
No new training, inference, media downloads or recording occurred. The preferred
experimental weight1 checkpoint remains unchanged and is not accepted.

Six primary-source leads were assessed. No raw-video corpus has yet passed
rights/group/phone-label admission. Metadata findings and the executable workflow
are in `docs/ml/VIDEO_BENCHMARK_PROTOCOL.md`,
`ml/reports/webcam-source-survey-20261024.json` and
`ml/reports/phone-video-readiness-20261024.json`.

## Earlier result - controlled loss comparison, 2026-10-24

The separately approved negative-loss weight2 run completed3epochs/153updates in
57.104seconds,261.7MiB peak tensor allocation and294.0MiB retained artifacts.
No downloads. Selectedepoch0 by AP50: accuracy63.46%, precision60.61%,recall68.97%,
F1 64.52%,AP50 0.65132,20TP/13FP/9FN. It failed all predeclared improvement checks
against the same-cohort expanded baseline (F1 68.75%,22TP/13FP/7FN).

Keep the existing weight1 expanded checkpoint as the preferred experimental
candidate. Candidate and baseline artifacts are preserved, with checkpoint/source
integrity verified. The one-run comparison approval is consumed. No further
training process is running. The eight test images remain sealed. No independently
accepted model, registry promotion or real webcam/video evaluation exists.

Details: `ml/reports/phone-negative-weight-20261024.json` and
`docs/ml/PHONE_NEGATIVE_WEIGHT_EXPERIMENT.md`. Current data lacks small-area
validation phones; improve independently grouped webcam coverage before claiming
real-world quality. These52 repeatedly inspected development images are not an
independent acceptance corpus.

## Expanded baseline - earlier result on 2026-10-24

The separately approved expanded phone-detector experiment completed: 204train,
52validation, 3epochs,153updates,70.747seconds and261.7MiB peak tensor allocation.
Validation AP50 selected epoch1: image accuracy67.31%, box precision62.86%,
recall75.86%, F1 68.75%, AP50 0.643. All remain development validation scores,
below the90% applicable metric target. The eight test records remain unchanged
and unpredicted. Independent real-video evaluation and registry promotion have
not occurred; model state is EXPERIMENTAL, NOT ACCEPTED.

The128MiB incremental transfer budget charged74.6MiB; retained expansion dataset
and run use381.2MiB of2GiB disk. Fifty annotation quarantines and two duplicate
exclusions were recorded before training. Checkpoint restoration and exact
source/config snapshots are verified. Nine focused boundary tests pass.
Full evidence: `ml/reports/phone-expansion-20261024.json` and
`ml/reports/phone-expansion-data-20261024.json`.

The first pilot remains recorded separately (14train/8validation; F1 50%). Its
cohort differs, so this is not a controlled improvement comparison. Both approved
single-run budgets are consumed; no additional training loop is running.

Earlier environment checkpoints and plans below are chronological snapshots.

Authority: [2026-10-23 user scope amendment](../specifications/AI_PRIORITY_AND_VIDEO_ONLY_SCOPE.md).
Source SHA-256: `766dd6cd0ec205010e04e680120003fd4ec6f52959d4ddc29425269a37ad2371`.
The later dedicated ML handover assigns application development and Git operations
to Antigravity. Codex now owns only ML work and isolated integration; see
[coordination status](../coordination/CODEX_ML_STATUS.md). Historical planning below
is retained; source/configuration presence does not establish executed training.

## Verified environment update ? 2026-10-24

The isolated environment is installed. All 26 installed distribution versions match
`ml/uv.lock`, and `uv pip check --python D:\NeuroProctorML\.venv\Scripts\python.exe`
passes. See `ml/reports/installed-environment-20261024.json` for the full inventory.
Actual CUDA math, finite gradients and CUDA NMS pass; the tiny probe used
18,088,960 bytes at peak and took 1.844 seconds. This is not a detector benchmark.

The initial concurrent installs caused a UV cache-lock timeout. The subsequent
resumable download verified the full official torch wheel SHA-256. Installation
used `uv pip install --no-deps <verified-local-wheel>`, followed by the remaining
exact locked distributions. An offline full sync attempted to resolve torch from
its registry origin again and failed. **Do not repeat a full sync that downloads
another torch wheel without checking the remaining approved transfer budget.**
Use the installed environment; the complete commands and failures are retained in
`artifacts/test-results/ml-*-20261024*.log`.

GPU memory became occupied by other applications: the latest training readiness
check had about 950 MiB free and 94% GPU utilization. Training was deferred and no
other processes were stopped. The ten-minute detector pilot has not executed.
Nine distinct focused ML tests have passing evidence across the recorded runs;
checkpoint publication was corrected after a Windows directory-rename failure.
The complete training/validation/recovery loop remains unverified by a real run.

## Environment and installation plan

Live inspection on 2026-10-23: NVIDIA GTX 1650 Ti, 4096 MiB dedicated VRAM,
driver 617.42; GPU reported idle with 0 MiB used. System RAM is 31.84 GiB,
17.11 GiB free at inspection. C: has 66.02 GiB free; D: has 60.36 GiB free.
The earlier approximately 120 GB free estimate is not current. D: is the
128 GB NVMe device; C: is the 512 GB SATA device.

Created `D:\NeuroProctorML\.venv` with the existing CPython 3.12.14 interpreter.
Datasets, caches, checkpoints and experiment outputs belong under
`D:\NeuroProctorML`, outside Git and the production API environment.

Pin PyTorch 2.9.1 CUDA 12.6 with torchvision 0.24.1, NumPy 2.2.6, Pillow 12.0.0
and safetensors 0.7.0 in `ml/pyproject.toml`. No torchaudio, Ultralytics,
TensorFlow, full CUDA SDK, driver change or production API upgrade is needed.
The [official version matrix](https://pytorch.org/get-started/previous-versions/)
lists the paired CUDA wheels. Driver backward compatibility is described by
[NVIDIA](https://docs.nvidia.com/deploy/cuda-compatibility/minor-version-compatibility.html).
Actual CUDA kernels, torchvision NMS, finite gradients and peak allocation must
be tested after installation; version compatibility alone is not a passing GPU smoke.

```powershell
$env:UV_PROJECT_ENVIRONMENT = 'D:\NeuroProctorML\.venv'
$env:UV_CACHE_DIR = 'D:\NeuroProctorML\cache\uv'
& "$env:APPDATA\Python\Python314\Scripts\uv.exe" sync --project ml --frozen
& "$env:APPDATA\Python\Python314\Scripts\uv.exe" pip check --python D:\NeuroProctorML\.venv\Scripts\python.exe
```

`ml/uv.lock` has now been generated; no claim of installation
or training is made merely from this plan. The CUDA wheels are large. Proposed
combined envelope: up to 8 GiB downloaded (framework, metadata, bounded images,
official 13.4 MB detector weights), at most 18 GiB working disk, leaving 20 GiB
free on D:. The user explicitly approved this bounded envelope in chat on2026-10-23.
Retry transfer costs count against it; do not automatically repeat full downloads.
No paid service or real student collection is included.

## First bounded experiment

Mobile phone detection first. Candidate baseline: torchvision SSDLite MobileNetV3,
a compact detector whose [official model page](https://docs.pytorch.org/vision/0.24/models/generated/torchvision.models.detection.ssdlite320_mobilenet_v3_large.html)
documents 3.44M parameters and a 13.4 MB COCO checkpoint. These published figures
are not measurements on this machine and are not phone-model acceptance metrics.
Code is BSD-3-Clause; pretrained data-derived terms require a separate record.
The [torchvision weights notice](https://docs.pytorch.org/vision/stable/models.html)
expressly distinguishes those terms from the code license.

YOLOX Nano/Tiny ([official source](https://github.com/Megvii-BaseDetection/YOLOX),
Apache-2.0 code) remains a comparison candidate. Its Windows training pipeline and
checkpoint terms are not yet validated. Ultralytics describes AGPL/enterprise
options in its [license page](https://www.ultralytics.com/license); no project
relicensing, paid license or Ultralytics installation is assumed. Architecture
selection is provisional until local memory/latency/validation measurements exist.

`ml/configs/phone-pilot.json` bounds the first run to 256 training images,
64 validation images, 320 pixels, batch 2, accumulation 2, at most 3 epochs,
200 optimizer steps or 600 seconds, whichever comes first. GPU allocation is
capped at 3072 MiB, loader workers 0; stop on OOM, nonfinite loss or storage floor.
FP32 is the initial baseline; AMP can be enabled only after a finite-gradient
probe. No automatic enlargement or unlimited retries. Resume retains the original
step/time budget. Validation selects checkpoints; independent test data stays sealed.

## Acceptance

No model has been trained, evaluated or accepted at this planning checkpoint.
No score may be inferred from software tests or pretrained published benchmarks.
The first short run is an engineering pilot, not a quality claim. Independent
real webcam video, subject/session separation, annotation review and deployment
rights remain required. Image accuracy and IoU-conditioned box precision,
recall/F1 each target >=0.90; AP50/AP75/mAP50:95 and small-object AP are reported
separately. Video event F1, false alerts per exam hour, duration and latency must
be measured on a frozen independently labeled real-video corpus. Missing evidence
keeps acceptance false. Registry imports remain experimental/quarantined until
its existing independent approval gates pass.


## 2026-10-28 integration request and actual execution

The new user prompt now permits relevant shared integration changes and uses
independent per-class F1 >=80% for experimental integration; final P/R/F1 target
remains >=90%. This does not retroactively accept previous experiments.
The separately approved 256-image person acquisition completed (79.12 MiB), with
72 visually quarantined/184 provisional cases; no training admission or GPU training.

Imported Sania YOLO12 checkpoint was tested on actual local CUDA and CPU. Its
reused-development F1 is 39.39%, with 26 TP/42 FP/38 FN and 0/21 small-phone matches.
COCO SSDLite person also executed GPU/CPU; no independent person metrics.
Dlib CPU landmarks and diagnostic head/eye paths ran; no directional acceptance.
No new training updates, final-test pixels, automatic export/promotion or deployment.
No existing model is enabled by the new work.

Loaders, qualification/session/worker/transport adapters, temporal fixes and an
authorized stored-observation panel are implemented. Native RTC timed out; real
qualified AI event/evidence E2E remains incomplete. See
docs/ai/AI_FINAL_INTEGRATION_STATUS.md and AI_INTEGRATION_COMMANDS.md for evidence.

## 2026-10-28 continuation

No new model training was started. Work implemented private camera authority and protected observation storage/consumers. Imported phone development F1 remains 39.39%; independent model qualification is still missing. Reliable PostgreSQL permission checks passed; native transport recreation remains unresolved after an earlier success. No model was enabled or promoted.
