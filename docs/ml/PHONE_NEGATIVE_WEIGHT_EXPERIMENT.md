# Phone detector: controlled negative-loss weight comparison

Status: **COMPLETED; IMPROVEMENT RULE FAILED**, 2026-10-24.

The user explicitly approved: "Approve this bounded comparison." Resource,
config, data, original-test equality and starting-weight checks passed before
launch; evidence is `ml/reports/phone-negative-weight-preflight-20261024.json`.

The expanded run's selected checkpoint has 22 TP, 13 FP and 7 FN at score0.5 /
IoU0.5. Box precision62.86%, recall75.86%, F1 68.75%; all below the90% target.
Saved validation predictions show 12/25 negative images trigger a phone detection.
The image presence confusion is TP22/TN13/FP12/FN5, distinct from box counts.

## Evidence and hypothesis

The CPU-only report `ml/reports/phone-expansion-diagnostics-20261024.json` recomputes
the recorded scores and binds the saved predictions to exactly the current52
validation IDs and box coordinates. It opens no media, runs no model and rejects
test IDs, incomplete/duplicate IDs, changed labels or inconsistent saved metrics.

| Score threshold | Box precision | Box recall | Box F1 | FP boxes |
|---|---:|---:|---:|---:|
| 0.25 | 61.54% | 82.76% | 70.59% | 15 |
| 0.50 | 62.86% | 75.86% | 68.75% | 13 |
| 0.75 | 62.96% | 58.62% | 60.71% | 10 |
| 0.90 | 65.22% | 51.72% | 57.69% | 8 |

These are descriptive development-validation diagnostics. No threshold was selected
or changed; score0.5 / IoU0.5 remain fixed. The four inspected operating points do
not meet the target. Raising confidence substantially reduces recall.

At square320px input, the corpus has zero boxes below32x32 pixels of area,
three medium boxes (one matched) and26 large boxes (21 matched). This is recall
by resized area, not COCO area evaluation or small-object AP. It cannot establish
small-phone performance. A later independently grouped webcam/video corpus must
cover smaller phones, occlusion, rear views and realistic non-phone devices.

The proposed single change doubles the existing explicit phone-absent-image
classification loss from1.0 to2.0. Hypothesis: stronger negative gradients reduce
phone confusions without unacceptable recall loss. This is unverified and may
make recall worse. The existing COCO91 head is retained, but training is scoped
only to phones; this experiment makes no person/other-class quality claim.

## Fixed comparison and proposed budget

- Reuse exactly204 reviewed training and52 validation images; no relabeling,
  substitutions, new images or dataset copies. Keep the original8 test images sealed.
- Start from the same official COCO checkpoint, not the prior best model.
- Preserve320px, batch2, accumulation2, FP32, seed24023, SGD/scheduler/augmentation,
  three epochs, AP50 checkpoint selection and fixed score0.5 / IoU0.5.
- One run, at most600 seconds /200 updates /3 epochs, capped at2GiB allocation.
- No downloads or package installs. Additional disk at most512MiB for checkpoints,
  logs and analysis; leave at least20GiB free. Require4GiB free RAM and2304MiB GPU
  memory before launch. Do not terminate other applications to obtain resources.
- Stop on data/weight/review mismatch, nonfinite loss/gradients, OOM or budget cap.
  Preserve failures and previous best artifacts. No automatic retry or second run.

Predeclared development improvement rule: selected-checkpoint F1 strictly greater
than0.6875, fewer than13 FP boxes, and recall at least22/29. Report all outcomes
whether the rule passes or fails. This rule does not replace independent90%
acceptance gates. No registry import, accepted bundle, export or deployment.

Concrete preparation:

- `ml/configs/phone-negative-weight-v1.json`: only training-setting change is the loss weight.
- `ml/configs/phone-negative-weight-budget-proposal.json`: limits, hashes, comparison and stop rules.
- `ml/reports/phone-negative-weight-preparation-20261024.json`: actual config/data checks.
- `ml/phone_training/negative_loss.py`: bounded finite weighting; legacy default1.0.
- `ml/phone_training/pilot.py`: passes the configured weight and rejects unsafe values.

The saved dataset SHA256 remains
`d2d92b8b613d13435d862173c9d591031fbd33d8128206a827dd975393b7d675`.
Starting weight SHA256 remains
`a79551df90c79834bcd3bb3845ef9d966b5449a3a9b2833ae8404778ca5d65d2`.
Exact source/config snapshots will be captured at the new launch. Existing run
snapshots/reports remain unchanged; current source changes must not be represented
as the source used for the completed expansion experiment.

Command executed under the separate budget approval:

```powershell
$env:PYTHONPATH = 'ml'
D:\NeuroProctorML\.venv\Scripts\python.exe -X utf8 -u -m phone_training.pilot `
  --config ml/configs/phone-negative-weight-v1.json `
  --dataset D:\NeuroProctorML\datasets\phone-openimages-v1\expansion-v1\reviewed-dataset-v1.json `
  --root D:\NeuroProctorML\datasets\phone-openimages-v1 `
  --weights D:\NeuroProctorML\pretrained\ssdlite320_mobilenet_v3_large_coco-a79551df.pth `
  --weights-sha256 a79551df90c79834bcd3bb3845ef9d966b5449a3a9b2833ae8404778ca5d65d2 `
  --run D:\NeuroProctorML\runs\phone-negative-weight-20261024-01
```

Five focused cases pass: saved-score/size diagnostics, validation/test isolation
and evidence mismatch rejection, explicit-negative gradient behavior and weighting,
and existing bounded training configuration. Evidence:
`artifacts/test-results/ml-next-experiment-20261024.xml`. Actual prepared-config
validation additionally rejected six unsafe loss-weight values. No training or
GPU inference was performed in the preparation stage; the separately approved
comparison completed as recorded below.

Part12 of the controlling [ML prompt](AI_ML_OWNERSHIP_PROMPT.md) says:
"Request separate approval when exceeding a known limit." The two previous
single-run approvals were consumed. The new explicit comparison approval above
authorizes this one run; it does not authorize any subsequent run.

## Observed comparison

The run completed3epochs/153updates in57.104seconds and stopped after two epochs
without AP50 improvement. Peak allocatedGPUmemory was274,362,880bytes (261.7MiB).
The retained run uses308,282,582bytes (294.0MiB), below512MiB. No downloads or new
dataset images were needed. The approved one-run budget is consumed.

| Metric at fixed score0.5 / IoU0.5 | Baseline weight1 | Candidate weight2 |
|---|---:|---:|
| Selected epoch by AP50 | 1 | 0 |
| Image presence accuracy | 67.31% | 63.46% |
| Box precision | 62.86% | 60.61% |
| Box recall | 75.86% | 68.97% |
| Box F1 | 68.75% | 64.52% |
| TP / FP / FN | 22 /13 /7 | 20 /13 /9 |
| AP50 | 0.64265 | 0.65132 |
| AP75 | 0.59955 | 0.63002 |
| Approximate mAP50:95 | 0.52530 | 0.53027 |

All three predeclared improvement checks failed: F1 declined, FP did not decrease,
and recall fell below22/29. The modest AP increase does not override those checks.
Epoch1 has higher F1 than epoch0 in this candidate run, but it was not selected;
maximum AP50 remains the unchanged checkpoint selection rule.

The paired error ledger has eight changed images: four phone matches lost, two
recovered, one closed-laptop false detection removed and one extra tablet false
detection added. Other non-phone device confusions persist. Candidate image
presence confusion is TP19/TN14/FP11/FN8, distinct from box-level counts. No labels,
thresholds or sample lists were changed after training.

Decision: **DO NOT REPLACE THE EXPERIMENTAL BASELINE**. Retain the original
`D:\NeuroProctorML\runs\phone-expansion-20261024-01\best.safetensors`
(SHA256 `757743df8a1a8c9e24bcdc3875824d825d7d0303875b0bc58a2ba8970853284c`).
The candidate remains preserved as experimental evidence, not accepted or imported.
Its best weights SHA256 is
`b86ca962b0daa7357dc226463202f926bbce9722e910b034c5509d426c1f6712`.

Saved epoch0 equality, all11 checkpoint-generation tensor hashes, optimizer state
and scheduler step153, exact source/config snapshots and all11 prior baseline
artifact hashes pass verification. The same-seed comparison is not a multi-seed
study or a deterministic-CUDA guarantee. Latency differences reflect separate
runs/load conditions and do not establish a speed improvement.

No independent image/video acceptance evaluation, small-object AP, test inference,
model packaging, ONNX export or registry promotion occurred. No further run was
started. The next data priority remains independently grouped webcam coverage,
including smaller phones and realistic device hard negatives; repetition on these
same52 development images cannot provide that evidence.

Full evidence: `ml/reports/phone-negative-weight-20261024.json` and
`ml/reports/phone-negative-weight-diagnostics-20261024.json`.
