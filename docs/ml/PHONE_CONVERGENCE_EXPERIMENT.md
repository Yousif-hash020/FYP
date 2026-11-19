# Longer default-anchor phone training experiment

Status: **COMPLETED; EXPERIMENTAL, NOT ACCEPTED**, 2026-10-24.

User approval: "Approve this bounded convergence run." The prepared source,
configuration, dataset and weights passed integrity checks. All 296 development
image hashes and 231 protected previous-run files were verified before launch;
resources passed, with no other trainer running. Test media was not accessed.

The preceding five short experiments had not produced an accepted model. This
experiment tested a longer optimization recipe with the original anchors and
the same reviewed data. It did not repeat the unsuccessful small-anchor run.

## Executed result

The approved run ended by its predeclared early-stopping rule after 7 completed
epochs / 413 optimizer updates in 116.769 seconds. Four consecutive validation
epochs failed to exceed the best merged AP50. Peak allocation was 260.40 MiB;
retained run output is 313,603,545 bytes (299.08 MiB), within the 1 GiB budget.
No downloads, extra model runs or test-media access. No checkpoint was deleted.

Merged AP50 selected epoch 2, with unchanged score 0.5 / IoU 0.5:

| Development cohort | Control F1 | New F1 | New precision / recall | TP / FP / FN | AP50 |
|---|---|---|---|---|---|
| Legacy 52 | 71.88% | 68.57% | 58.54% / 82.76% | 24 / 17 / 5 | 0.69708 |
| New 10 | 15.38% | 23.81% | 71.43% / 14.29% | 5 / 2 / 30 | 0.37436 |
| Merged 62 | 50.49% | 51.79% | 60.42% / 45.31% | 29 / 19 / 35 | 0.50161 |

Compared with the same-data short run, merged AP50 rose 0.43716 ->0.50161 and
new-subset box recall rose 3/35 ->5/35. All five new-subset hits were medium-area;
small-area recall remains 0/21. Legacy false-positive boxes increased 12 ->17.
Three preference conditions failed: legacy F1 did not exceed 0.6875, FP exceeded
13 and new-subset recall stayed below 0.5. Only legacy recall >=22/29 passed.
Decision: **DO_NOT_REPLACE_BASELINE**. Keep the earlier expanded weight1 model
preferred; preserve this candidate as development evidence.

After selected epoch 2, mean augmented training loss fell 2.28855 ->1.62537,
while merged validation AP50 ended at 0.38001. The final actual learning rate was
0.00147024 (73.51% of the starting value). This is consistent with overfitting or
optimization/domain limitations, not proof of a unique cause or absolute
convergence. Improvement by epoch 2 cannot be attributed to extra epochs alone:
the cosine horizon changed. Spending the unused budget on more of the same run
is unsupported and not authorized by the one-run approval.

Best SHA256: `ec13da64a0632e9cad0020f23751cf69d541beec7ffda2d38814832b178a1855`.
Verified all 11 generation hashes and 42 artifact hashes, selected-epoch weight
equality, actual optimizer/scheduler step 413, 266 optimizer state entries, 27
source snapshots and exact config/data/authorization bindings. All 231 protected
previous-run files are unchanged. Error ledger accounts for all 19 FP / 35 FN;
11 paired image-level error changes versus the same-data control are retained.

Six real fine-tuning experiments have completed; none is independently accepted.
Original eight test images remain sealed. No export or registry promotion. No
trainer remains running, and this approved run is consumed. No extra seed,
threshold tuning, label changes or automatic continuation was performed.

[Experiment report](../../ml/reports/phone-convergence-20261024.json),
[diagnostics](../../ml/reports/convergence-diagnostics-20261024.json),
[actual optimizer/curve audit](../../ml/reports/phone-convergence-result-audit-20261024.json).

## Saved evidence

Verified actual latest checkpoint scheduler state against the saved training
reports and cosine formula. Both recent 234-train / 62-validation runs stopped
at the three-epoch ceiling, with their highest AP50 at the final observed epoch.
After 177 updates, the learning rate was 0.000064556 from an initial 0.002, or
3.23% of the starting value. The cosine horizon was only 200 updates.

| Original-anchor run, epoch | Mean augmented training loss | Validation AP50 | Validation box F1 |
|---|---|---|---|
| 0 | 4.31185 | 0.40895 | 45.10% |
| 1 | 2.83633 | 0.39616 | 47.52% |
| 2 | 2.15761 | 0.43716 | 50.49% |

This does not establish convergence or prove that more training will improve
generalization. Augmented minibatch loss is not a fixed training-set accuracy.
The original expanded corpus also had falling training loss while AP50 peaked
at epoch 1. Repeated use of the development set and the small corpus create a
real overfitting risk. Independent webcam/domain evidence remains missing.

[Saved scheduler/curve audit](../../ml/reports/phone-convergence-audit-20261024.json).
The audit opens no images and performs no model inference, training or GPU work.

## Frozen data, initialization and reporting

Same reviewed 234 training / 62 development-validation records, with all original
eight test records/media sealed. No downloads, new media, relabeling, replacements
or cohort changes. Cached Open Images attribution and image CC-BY-2.0 metadata /
annotation CC-BY-4.0 terms remain as recorded; original landing-page terms are
not independently rechecked. Publisher authors are grouping proxies, not verified
independent subjects/sessions or exam footage.

Dataset: `D:\NeuroProctorML\datasets\phone-openimages-v1\small-phone-v1\reviewed-dataset-v1.json`.
SHA256: `2d105780f9be0771cbae2003b4d1c93b7fc8945dc8a311c2c9003b468406741d`.

Start from the original official COCO weights, not a previously fine-tuned model:
`D:\NeuroProctorML\pretrained\ssdlite320_mobilenet_v3_large_coco-a79551df.pth`.
SHA256: `a79551df90c79834bcd3bb3845ef9d966b5449a3a9b2833ae8404778ca5d65d2`.
Use the original torchvision anchors. Retain 320px, batch 2, accumulation 2,
FP32, seed 24023, SGD lr 0.002 / momentum 0.9 / decay 0.0005, the existing loss
including negative weight 1, and the existing flip/brightness augmentation.

The reference is `phone-small-data-20261024-01`, selected epoch 2, best SHA256
`02ec81836cc8d734bfe33418538025f010aaa865e2228e454389ac8a6ff4c1b7`.
Its legacy-52 F1 was 71.88%, merged-62 F1 50.49%, new-10 recall 3/35 and small-area
recall 0/21. The small-first anchor recipe is excluded from this proposal.

Select the checkpoint by maximum **merged-62 development AP50**. Keep score 0.5 /
IoU 0.5; report merged 62, legacy 52, new 10 and the 21 small-area boxes separately.
Preserve every complete epoch's predictions and all failures. No alternate epoch
selection by cohort F1, threshold tuning or independent-test access.

Retain the currently preferred expanded weight1 model unless all existing
development-preference conditions pass: legacy-52 F1 >0.6875, FP <=13, recall
>=22/29, and new-10 recall >=0.5. Small-area recall must still be reported explicitly.
These are development preference checks, not independent >=90% acceptance.
No registry promotion, accepted bundle, production export or real-video claim.

## Approved optimization and resource envelope

| Setting | Previous same-data reference | Proposed |
|---|---|---|
| Epoch ceiling | 3 | 20 |
| Optimizer-update cap / cosine horizon | 200 | 1,200 |
| Early stopping on AP50 non-improvement | 2 validation epochs | 4 validation epochs |
| Recovery checkpoint interval | 25 updates | 200 updates, plus every completed epoch |
| Execution profile | Legacy pilot | Explicit `convergence_v1` |
| GPU wall limit | 600 seconds | 600 seconds |
| Allocated VRAM cap | 2 GiB | 2 GiB |
| Downloads / new images | None for this comparison | None |
| Additional disk budget | Consumed prior budget | 1 GiB for this run |

This changes the optimization duration, cosine decay horizon and early-stopping
patience together; it is not a pure one-variable epoch ablation. The checkpoint
interval is an operational disk change, not a learned model setting.

There are 59 updates per full epoch, so 20 epochs imply 1,180 updates. At the
previous run's observed rate, proportional duration is approximately 395 seconds;
this is a load-dependent estimate, not a guarantee. The first time/step/epoch or
early-stopping limit ends the run. A partial validation cannot become a full score.
Do not restart automatically with a larger budget or another seed/profile.

At most 27 checkpoint generations are expected: initial + 5 periodic + 20 epoch
+ final. Reserve 29 MiB per generation plus 32 MiB for best weights, validation
predictions and other output: a conservative 815 MiB estimate within 1 GiB.
All generations are retained; no previous checkpoint deletion or pruning.

Before launching, recheck no other trainer, at least 2304 MiB GPU free, 4 GiB RAM
free and 20 GiB disk free. Reverify all input/source and protected prior-run hashes.
Stop on OOM, nonfinite losses/gradients, integrity errors or approved budget limits.
Do not terminate the user's applications. Resume retains the original wall
deadline and optimizer-update count; it cannot replenish the budget.

Config: `ml/configs/phone-convergence-v1.json`.
SHA256: `b2910408405c30fa6ebeafbfd6d3e9987cbe7a6b49899caea04566645c7877fa`.
Budget: `ml/configs/phone-convergence-budget-proposal.json`,
now `APPROVED`.
Run: `D:\NeuroProctorML\runs\phone-convergence-20261024-01`.

## Completed implementation and focused checks

`execution_budget.py` preserves the old three-epoch / 200-update limits for all
legacy configs. The named convergence profile permits the longer bounds only
with original anchors and sparse checkpoints. The real training CLI requires an
explicit approved budget, exact config/dataset/weight hashes and one bound run
directory **before** dataset audit, run creation, torch import or GPU use.
The authorization is saved and bound into checkpoints, including resume checks.

Four focused CPU tests pass in 2.75 seconds: profile limits and legacy refusal,
exact authorization/run/hash/envelope binding, real-format scheduler-state audit
and mismatch refusal, plus existing pilot resource/test-access checks. Actual
unapproved CLI execution also refused before creating a run directory. Scoped
Ruff/formatting pass. All 231 checked prior-run files remain unchanged.

No new training, media inference, download, GPU use, test-media access, shared app
edits or Git writes occurred in preparation. Five completed experiments remain
experimental; the expanded weight1 checkpoint remains preferred.

[Preparation report](../../ml/reports/convergence-preparation-20261024.json).
Test XML: `artifacts/test-results/ml-convergence-preparation-20261024.xml`.
Refusal log: `artifacts/test-results/ml-convergence-approval-refusal-20261024.log`.

Executed command (preserve completed outputs; do not repeat):

```powershell
$env:PYTHONPATH = 'ml'
D:\NeuroProctorML\.venv\Scripts\python.exe -X utf8 -u -m phone_training.pilot `
  --budget ml/configs/phone-convergence-budget-proposal.json `
  --config ml/configs/phone-convergence-v1.json `
  --dataset D:\NeuroProctorML\datasets\phone-openimages-v1\small-phone-v1\reviewed-dataset-v1.json `
  --root D:\NeuroProctorML\datasets\phone-openimages-v1 `
  --weights D:\NeuroProctorML\pretrained\ssdlite320_mobilenet_v3_large_coco-a79551df.pth `
  --weights-sha256 a79551df90c79834bcd3bb3845ef9d966b5449a3a9b2833ae8404778ca5d65d2 `
  --run D:\NeuroProctorML\runs\phone-convergence-20261024-01
```

The [controlling ML prompt, Part 12](AI_ML_OWNERSHIP_PROMPT.md) states:
"Request separate approval when exceeding a known limit." Every prior single-run
approval is consumed; this proposal also exceeds the old update, epoch and disk
limits. The user separately approved this one bounded convergence run, which is
now complete and consumed. It does not authorize another run or an automatic
retraining loop.
