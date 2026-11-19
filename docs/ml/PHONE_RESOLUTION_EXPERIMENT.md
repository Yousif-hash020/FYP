# Controlled 512px phone detector experiment

Status: **COMPLETED; EXPERIMENTAL, NOT ACCEPTED**, 2026-10-24.

## Completed approved run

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

Evidence: `ml/reports/phone-resolution-20261024.json`,
`ml/reports/resolution-diagnostics-20261024.json`,
`ml/reports/resolution-optimization-20261024.json`.

## Retained preparation and execution plan

The following feasibility and probe evidence predates the approved run.

## Completed diagnosis and CPU feasibility

Saved predictions from the selected convergence checkpoint contain a detection
overlapping 13/21 small objects at IoU >=0.5 at some retained score; five of these
objects have a candidate score >=0.25 and none >=0.5. Eight have no sufficiently
overlapping retained candidate. These are per-object candidate-availability
diagnostics, not one-to-one detection metrics. They show confidence and localization
limitations, not a proven single cause. No threshold was selected or changed.

The actual pinned torchvision transform/backbone/head were exercised on synthetic
CPU tensors:

| Component | Existing 320px | Proposed 512px |
|---|---|---|
| Actual transformed image | 320 x 320 | 512 x 512 |
| First feature grid | 20 x 20 | 32 x 32 |
| All feature grids | 20,10,5,3,2,1 | 32,16,8,4,2,1 |
| Anchor locations including shapes | 3,234 | 8,190 |
| Parameters | 3,440,060 | 3,440,060 |
| Normalized anchor scales | Original | Original, unchanged |
| Input pixels | 102,400 | 262,144 (2.56x) |

Higher resolution supplies more object pixels and spatial samples. It does not
fix normalized anchor-size mismatch: the best-anchor IoU remains <0.25 for all
38 reference-small training boxes at both resolutions. A quality gain is only a
hypothesis. Pretrained convolution/head tensor shapes remain compatible, while
actual GPU memory, runtime and detection quality at 512px were unmeasured at
preparation. They are now recorded in the completed result above.

Seven focused checks passed in 9.42 seconds, covering actual 512px transform and
finite synthetic loss/backpropagation, fixed-area saved diagnostics and rejection
of test/altered truth, profile limits and purpose-specific authorization. Existing
convergence guards were checked as part of this focused set. No optimizer update,
real-media training/inference or GPU work occurred. Actual official weights also
load strictly on CPU with finite parameters. Scoped Ruff/formatting pass.

Evidence: [CPU geometry and saved predictions](../../ml/reports/phone-resolution-audit-20261024.json),
[preparation checks](../../ml/reports/resolution-preparation-20261024.json).

## Additional real CPU inference probe

Compared the existing convergence checkpoint at 320px and 512px on exactly the
same 62 development images, fixed score 0.5 / IoU 0.5 and frozen area buckets.
Both passes used CPU, providing a device-matched control: 124 real image forward
passes, 33.969 seconds total, no optimizer updates, training or GPU use. The CPU
320px pass reproduced the saved GPU TP/FP/FN, precision/recall/F1 and AP50 exactly.

| Same checkpoint, CPU input | Merged AP50 | Merged F1 | TP / FP / FN | Fixed-small matches |
|---|---|---|---|---|
| 320px | 0.50161 | 51.79% | 29 / 19 / 35 | 0 / 21 |
| 512px | 0.06012 | 17.54% | 10 / 40 / 54 | 0 / 21 |

Decision: **DO_NOT_CHANGE_EXISTING_INFERENCE_RESOLUTION**. Simply applying the
320-trained checkpoint at 512px regresses. This rejects a drop-in scale change;
it does not prove or rule out benefit from separate 512px fine-tuning. The later approved
512px fine-tuning run is reported above; this CPU probe did not predict its result.
No model, threshold, preferred checkpoint or deployment setting was changed.

This is repeated development evaluation, not independent acceptance. Original
test media stays sealed. Report and full prediction hashes:
[CPU scale probe](../../ml/reports/phone-resolution-cpu-probe-20261024.json).
Actual predictions are retained outside Git at
`D:\NeuroProctorML\evaluations\phone-resolution-cpu-20261024-01`.

## Frozen comparison

Same reviewed 234 training / 62 development-validation records. Original eight
test records/media remain sealed. No downloads, relabeling, replacements or cohort
changes. Publisher-author grouping remains a proxy, not verified independent
subject/session isolation. Cached Open Images image CC-BY-2.0 metadata/attribution
and annotation CC-BY-4.0 terms apply as previously recorded; original landing-page
terms are not independently rechecked. This is not independent exam footage.

Dataset: `D:\NeuroProctorML\datasets\phone-openimages-v1\small-phone-v1\reviewed-dataset-v1.json`.
SHA256: `2d105780f9be0771cbae2003b4d1c93b7fc8945dc8a311c2c9003b468406741d`.

Initialize from the original official COCO weights, not a fine-tuned checkpoint:
`D:\NeuroProctorML\pretrained\ssdlite320_mobilenet_v3_large_coco-a79551df.pth`.
SHA256: `a79551df90c79834bcd3bb3845ef9d966b5449a3a9b2833ae8404778ca5d65d2`.
Keep batch 2, accumulation 2, FP32, seed 24023, original anchors, SGD lr 0.002 /
momentum 0.9 / decay 0.0005, the same cosine horizon 1200, loss/negative weight 1,
augmentations, AP50 early-stopping patience 4 and recovery interval 200.

The reference is `phone-convergence-20261024-01`, selected epoch 2, SHA256
`ec13da64a0632e9cad0020f23751cf69d541beec7ffda2d38814832b178a1855`.
Its merged AP50/F1 were 0.50161 / 51.79%, legacy-52 F1 68.57%, new-10 recall
5/35, and fixed small-area recall 0/21. Do not compare different-cohort scores as
if they were controlled measurements. One seed does not establish significance.

Config: `ml/configs/phone-resolution-v1.json`.
SHA256: `4038ed242261135b038c6de91787871c98c7fd783a940f3f6b2aa743778b514d`.
Only three fields differ from the reference config: input size 320 ->512, execution
profile `convergence_v1` ->`resolution_v1`, and wall ceiling 600 ->1200 seconds.
Resolution is the learned-model change; profile and wall ceiling authorize its
resource envelope. Actual completed update/epoch counts may differ due to stopping.

Select by maximum merged-62 development AP50, score 0.5 / IoU 0.5. Report merged
62, legacy 52 and new 10 separately. **Retain the fixed 320px area definition**
for the 21 small objects; do not move them into a larger-area bucket at 512px and
claim improved small-phone recall. Native-512 area statistics, if included, must
be separate and explicitly labeled. This is diagnostic recall, not small-object AP.

Frozen IDs/object indices and source-box bindings:
`ml/configs/phone-development-cohorts-v1.json`, SHA256
`b6f4b9fbfdadacc6e74ac435bf9776478c51e499ad0ea7fea4b0e77ab395baa4`.
It contains development IDs only, no test IDs or media. Verify this manifest and
dataset binding before launch and analysis.

Preserve all completed epoch predictions, failed cases and checkpoint generations.
No post-training label/threshold/cohort/selection changes. Keep the preferred
expanded weight1 model unless all existing preference checks pass: legacy F1
>0.6875, FP <=13, recall >=22/29, and new-10 recall >=0.5. Report fixed-small recall
even if those checks pass. No independent >=90% acceptance, registry promotion,
accepted bundle, production export or real-video claim is included.

## Proposed resource envelope and stopping

| Resource | Limit |
|---|---|
| Additional downloads / new images | Zero |
| Runs | One |
| GPU wall time | 1,200 seconds (20 minutes) |
| Epochs / optimizer updates | At most 20 / 1,200 |
| Allocated VRAM | 2 GiB |
| Additional disk | 1 GiB |
| Expected full-schedule updates | 1,180 |
| Recovery generations | At most 27, all retained |

At the previous observed per-update rate scaled by 2.56x input pixels, a full
schedule is roughly 854 seconds. This is a rough load-dependent estimate, not a
512px GPU benchmark. Early stopping may finish sooner. Reserve 29 MiB per
generation plus 128 MiB for predictions, best weights and other output: 911 MiB
estimated within 1 GiB. Parameter/state sizes stay compatible; no pruning.

Before launch, verify no other trainer, GPU >=2304 MiB free, RAM >=4 GiB free,
disk >=20 GiB free, and all source/config/data/weight/cohort/protected-run hashes.
Do not stop the user's applications. Stop at the first wall/update/epoch bound,
four AP50 non-improving validation epochs, OOM, nonfinite loss/gradient or integrity/
resource failure. No automatic restart, different seed or resolution search.
Resume retains the original deadline/update count and exact authorization.

Budget: `ml/configs/phone-resolution-budget-proposal.json`,
records the user's approval as `APPROVED`; the single run is now consumed.
Completed run: `D:\NeuroProctorML\runs\phone-resolution-20261024-01`.
`execution_budget.py` preserves existing pilot/convergence limits and requires a
separate resolution-purpose approval bound to one run and exact input hashes.
Actual unapproved CLI execution refused before creating a run directory or using
GPU. Preparation includes the additional real CPU inference probe above; that
preparation created no trained weights. The approved run above later created
experimental weights; none is accepted.

Executed command after approval and successful launch preflight (do not rerun):

```powershell
$env:PYTHONPATH = 'ml'
D:\NeuroProctorML\.venv\Scripts\python.exe -X utf8 -u -m phone_training.pilot `
  --budget ml/configs/phone-resolution-budget-proposal.json `
  --config ml/configs/phone-resolution-v1.json `
  --dataset D:\NeuroProctorML\datasets\phone-openimages-v1\small-phone-v1\reviewed-dataset-v1.json `
  --root D:\NeuroProctorML\datasets\phone-openimages-v1 `
  --weights D:\NeuroProctorML\pretrained\ssdlite320_mobilenet_v3_large_coco-a79551df.pth `
  --weights-sha256 a79551df90c79834bcd3bb3845ef9d966b5449a3a9b2833ae8404778ca5d65d2 `
  --run D:\NeuroProctorML\runs\phone-resolution-20261024-01
```

The [controlling ML prompt, Part 12](AI_ML_OWNERSHIP_PROMPT.md) states:
"Request separate approval when exceeding a known limit." Previous single-run
approvals were consumed, and this run raised the wall ceiling. The user supplied
the new bounded approval for the completed run above. That
one-run authorization is consumed; unused time does not authorize another run.
