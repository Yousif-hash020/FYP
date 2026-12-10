# Mobile phone detector

Status: **EXPERIMENTAL, NOT ACCEPTED**. Seven real fine-tuning experiments have
completed. None has independent image/video acceptance evidence or production
integration. The latest approved one-run budget is consumed. The weight1 expanded
checkpoint remains the preferred experimental candidate; it is not accepted.

## CPU crop inference - latest development result, 2026-10-24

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

[Full crop report](../reports/phone-tiled-cpu-20261024.json).

## 512px fine-tuning - latest experiment, 2026-10-24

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

[Full resolution report](../reports/phone-resolution-20261024.json).

## CPU-only inference resolution probe - 2026-10-24

Two development inference passes used the existing convergence checkpoint at 320
and 512px, without training or GPU use (124 image forwards, 33.969 seconds). CPU 320
reproduced the saved GPU metrics. CPU 512 regressed merged AP50 0.50161 ->0.06012,
F1 51.79% ->17.54%, with 10 TP / 40 FP / 54 FN and still 0/21 fixed-small matches. Keep
existing inference settings. This is not another fine-tuning experiment and does
not establish how a separately trained 512px model would perform; the later
fine-tuning result is reported above. No accepted or
deployed configuration changed; test images stay sealed.
[Probe report](../reports/phone-resolution-cpu-probe-20261024.json).

## Longer original-anchor optimization - previous experiment, 2026-10-24

The approved convergence run stopped after 7 epochs / 413 updates in 116.769
seconds, following four completed validation epochs without improved merged AP50.
Peak allocation 260.40 MiB, retained run output 299.08 MiB; no downloads. Same
reviewed 234 train / 62 validation, original COCO weights, original anchors and
320px detector. Duration/cosine horizon/stopping patience changed as planned.
Merged AP50 selected epoch 2; fixed score 0.5 / IoU 0.5.

| Development cohort | Accuracy | Box precision | Box recall | Box F1 | TP / FP / FN | AP50 |
|---|---|---|---|---|---|---|
| Legacy 52 | 63.46% | 58.54% | 82.76% | 68.57% | 24 / 17 / 5 | 0.69708 |
| New 10 | 50.00% | 71.43% | 14.29% | 23.81% | 5 / 2 / 30 | 0.37436 |
| Merged 62 | 61.29% | 60.42% | 45.31% | 51.79% | 29 / 19 / 35 | 0.50161 |

The same-data short run had merged AP50 0.43716 / F1 50.49%, legacy F1 71.88%
and new-subset recall 3/35. New AP50 and medium-phone recall improve, but FP rise
and three frozen preference checks fail. Small-area recall remains 0/21; all five
new-subset hits are medium-area. Keep the earlier expanded weight1 model preferred.

Selected epoch 2 is followed by falling augmented loss and worse validation AP50;
the final LR was still 73.51% of initial. Possible overfitting or optimization/
domain limitations require investigation; absolute convergence or a unique cause
is not established. Gains by epoch 2 cannot be assigned to extra epochs alone,
because the learning-rate horizon changed. No continuation with leftover budget.

Best SHA256: `ec13da64a0632e9cad0020f23751cf69d541beec7ffda2d38814832b178a1855`.
All 11 generations and 42 artifact hashes, selected-epoch equality, actual
optimizer/scheduler step 413, 27 source snapshots and authorization/config/data
bindings verified. All 231 protected prior-run files unchanged. No additional
training/inference, test-media access, export, independent acceptance or registry
promotion. The approved one-run budget is consumed.

[Experiment report](../reports/phone-convergence-20261024.json),
[plan and outcome](../../docs/ml/PHONE_CONVERGENCE_EXPERIMENT.md).

## Controlled first-anchor scale - earlier experiment, 2026-10-24

The approved first-scale change 0.2 to 0.05 completed 3 epochs / 177 updates in
63.960 seconds, with 259.93 MiB peak tensor allocation and 321.41 MiB run output.
Same reviewed 234 train / 62 validation, official starting weights, seed, 320px,
optimizer, loss and augmentations. No downloads. Merged AP50 selected epoch 2.

| Development cohort | Accuracy | Box precision | Box recall | Box F1 | TP / FP / FN | AP50 |
|---|---|---|---|---|---|---|
| Legacy 52 | 63.46% | 61.11% | 75.86% | 67.69% | 22 / 14 / 7 | 0.66328 |
| New 10 | 0.00% | 0.00% | 0.00% | 0.00% | 0 / 0 / 35 | 0.14605 |
| Merged 62 | 53.23% | 61.11% | 34.38% | 44.00% | 22 / 14 / 42 | 0.39731 |

At fixed score 0.5 / IoU 0.5, legacy F1 regressed from the same-data control's
71.88% to 67.69%; new-subset recall fell from 3/35 to 0/35. Small-area matches
remain 0/21, medium matches fell 4/17 to 0/17, large matches remained 22/26.
Improved training-anchor overlap did not establish improved detection. AP includes
lower scored predictions; new-subset AP50 0.14605 is not thresholded recall.

Three of four predeclared preference checks failed; only legacy recall >=22/29
passed. Keep the earlier expanded weight1 model preferred. This comparison is
retained as unsuccessful; it is not accepted or promoted. One short same-seed run
does not prove whether head/anchor adaptation, optimization or domain mismatch
caused the regression. Do not repeat the same short anchor-only run by default.

Best SHA256: `cc150d0ce69e75b731b42565e5b450cec013eb5fc02bda93153323e7f80a1af9`.
All 12 generation hashes, selected-epoch equality, latest optimizer/scheduler step
177, 25 source snapshots and config/data bindings verified; all 167 protected
previous-run files unchanged. All 14 FP / 42 FN retained in the error ledger.
No test inference, threshold/label edits, additional training, independent
acceptance, export or registry promotion. The approved single run is consumed.

[Experiment report](../reports/phone-small-anchor-20261024.json),
[plan and outcome](../../docs/ml/SMALL_PHONE_ANCHOR_EXPERIMENT.md).

## Targeted small-phone data - earlier experiment, 2026-10-24

The approved fixed 52-image acquisition used 15.63 MiB; operator review quarantined 12
images, retaining 30 new train / 10 new development validation. The merged corpus is 234
train / 62 validation; original 8 test records/media remain sealed. New validation has
35 phone boxes, including 21 with resized 320px area<32^2. Author groups are disjoint
proxies, not verified independent subjects/sessions or webcam footage.

One run from official COCO weights completed 3 epochs / 177 updates in 59.233 seconds,
259.93 MiB peak tensor allocation. Merged AP50 selected epoch 2; fixed score / IoU 0.5.

| Development cohort | Accuracy | Box precision | Box recall | Box F1 | TP / FP / FN | AP50 |
|---|---|---|---|---|---|---|
| Legacy 52, new checkpoint | 71.15% | 65.71% | 79.31% | 71.88% | 23 /12 /6 | 0.66562 |
| New 10, new checkpoint | 30.00% | 75.00% | 8.57% | 15.38% | 3 /1 /32 | 0.23654 |
| Merged 62, new checkpoint | 64.52% | 66.67% | 40.63% | 50.49% | 26 /13 /38 | 0.43716 |

Legacy 52 F1 increased from 68.75% by 3.125 percentage points and its three preference
checks passed. The fourth check,new-subset recall >=0.5,failed. None of 21 small-area
phone boxes matched; all 3 new-subset hits were medium-area. This is diagnostic
recall, not COCO small-object AP. Keep the expanded weight1 baseline as preferred.
No baseline predictions exist on New 10; do not invent a small-phone improvement
claim or compare different-cohort merged scores as a controlled comparison.

Best SHA256: `02ec81836cc8d734bfe33418538025f010aaa865e2228e454389ac8a6ff4c1b7`.
All 12 checkpoint generations, selected-epoch equality, optimizer/scheduler step 177
and exact source/config snapshots verified. The 105 protected previous-run files
remain unchanged. Failed cases are retained; labels, thresholds and cohort
membership were not changed after training. No extra GPU run or test inference.
No independent acceptance, ONNX export or registry promotion.

[Experiment report](../reports/phone-small-data-20261024.json),
[data review](../reports/small-phone-data-20261024.json),
[frozen plan and result](../../docs/ml/SMALL_PHONE_DATA_EXPERIMENT.md).
This single-run approval is consumed. Further training requires a separately
bounded plan; higher spatial resolution or a detector suited to small instances
needs a controlled comparison rather than more repetitions of this short run.

## Controlled negative-loss comparison - earlier experiment

The approved weight2 comparison completed3epochs/153updates in57.104seconds,
with261.7MiB peak tensor allocation and294.0MiB retained run artifacts. It used the
same204train/52validation corpus, official starting weights, seed and other
settings as the expanded baseline. No new data or framework downloads.

Selectedepoch0 by AP50: validation accuracy63.46%, precision60.61%, recall68.97%,
F1 64.52%, AP50 0.65132, AP75 0.63002, approximate mAP50:95 0.53027;
20TP/13FP/9FN. All three predeclared improvement checks failed versus baseline:
F1>68.75%,FP<13,recall>=75.86%. Keep the weight1 baseline below. Do not substitute
another candidate epoch based on its F1 or change the fixed0.5/0.5 thresholds.

Candidate checkpoint SHA256:
`b86ca962b0daa7357dc226463202f926bbce9722e910b034c5509d426c1f6712`.
Best weights equal the saved selected-epoch generation. All11 generation tensor
hashes, latest optimizer/scheduler state153 and exact source/config snapshots
pass verification. The prior baseline artifacts remain unchanged. Saved failure
examples and all eight paired error changes are retained. This single same-seed
comparison does not establish statistical significance or deterministic GPU math.

Outputs: `D:\NeuroProctorML\runs\phone-negative-weight-20261024-01`.
[Comparison report](../reports/phone-negative-weight-20261024.json).
No test inference or independent real-video evaluation occurred. At320px input,
this validation corpus has zero boxes with area<32^2; no small-object AP or
small-phone quality claim is supported. State remains EXPERIMENTAL, NOT ACCEPTED.

## Expanded reviewed corpus - 2026-10-24

| Item | Recorded result |
|---|---|
| Architecture / initialization | SSDLite320 MobileNetV3 Large, COCO91 head; same official starting weights as first pilot |
| Reviewed corpus | 204 train (88 positive/116 negative), 52 validation (27/25); original 8 test sealed |
| Data cleaning | 308 acquired; 50 operator annotation quarantines and 2 near-duplicate exclusions; original labels/media retained |
| Settings | 320px, batch2, accumulation2, FP32, SGD lr0.002, same augmentation as first pilot |
| Execution | 3 epochs, 153 optimizer updates, 70.747 seconds; epoch limit |
| Peak tensor allocation | 274,362,880 bytes (261.7 MiB); 2 GiB cap |
| Selection | Epoch1 by validation AP50, score0.5 / IoU0.5 |
| Validation image accuracy | 67.31% |
| Validation box precision / recall / F1 | 62.86% / 75.86% / 68.75% |
| Box counts | 22 TP, 13 FP, 7 FN across 29 ground-truth boxes |
| Validation AP50 / AP75 / mAP50:95 | 0.643 / 0.600 / 0.525; single-class 101-point approximation |
| Small-object AP | Not implemented; full COCO crowd/area rules absent |
| Mean GPU forward latency | 82.7ms on52 validation images; decode/transport excluded |
| Checkpoint | SHA256 `757743df8a1a8c9e24bcdc3875824d825d7d0303875b0bc58a2ba8970853284c` |
| Integrity | Exact source/config snapshot, all checkpoint-generation tensor hashes, actual optimizer/scheduler restoration verified |
| Independent test / webcam video / registry promotion | Not performed |

False positives include iPods, e-readers, tablets/packaging, desk phones, a label
maker, a closed laptop, a Psion computer and an in-car display. Misses include
rear views, small/border-clipped phones and older-phone front views. All 13 FP
and 7 FN are accounted for in the saved error ledger; no post-training label or
sample changes were made. Different validation cohorts prevent a controlled
improvement claim against the first pilot.

The applicable accuracy, precision, recall and F1 remain below the >=90% target.
Operator review is not independent annotation/evaluation; author grouping is not
verified subject/session isolation. Still/product photographs do not establish
exam/webcam generalization, deployed FPS or false alerts per hour. No ONNX export
or equivalence claim is made. No additional run is authorized by remaining time.

Outputs: `D:\NeuroProctorML\runs\phone-expansion-20261024-01`.
Reports: [experiment](../reports/phone-expansion-20261024.json),
[data review](../reports/phone-expansion-data-20261024.json).

## First pilot - historical evidence

Status: **EXPERIMENTAL, NOT ACCEPTED**. One real fine-tuning pilot completed;
independent image/video evaluation and production integration remain unperformed.

| Item | Recorded result |
|---|---|
| Architecture | SSDLite320 MobileNetV3 Large, 3,440,060 parameters, retained COCO91 head |
| Starting weights | Official PyTorch COCO checkpoint; SHA256 `a79551df90c79834bcd3bb3845ef9d966b5449a3a9b2833ae8404778ca5d65d2` |
| Framework | Python3.12.14, torch2.9.1+cu126, torchvision0.24.1+cu126 |
| Hardware | GTX1650Ti, 4 GiB dedicated VRAM |
| Dataset | Fresh Open Images subset; 14train/8validation/8sealedtest |
| Class counts | Train8positive/6negative; validation4/4; test4/4 |
| Configuration | 320px, batch2, accumulation2, FP32, SGD lr0.002/momentum0.9/decay0.0005, cosine schedule |
| Augmentation | Training-only horizontal flip0.5 and brightness jitter0.15 |
| Execution | 3epochs,12optimizersteps,12.162seconds; early stopping |
| Peak tensor allocation | 266,936,320bytes; 2GiB process cap |
| Selected epoch | 0 by validationAP50; thresholds score0.5/IoU0.5 |
| Validation image accuracy | 62.5% |
| Validation box precision/recall/F1 | 42.86% / 60% / 50% |
| Validation AP50/AP75/mAP50:95 | 0.714 / 0.653 / 0.613; single-class101point approximation, incomplete COCO area/crowd rules |
| Small-object AP | Not implemented/reported |
| Mean GPU forward latency | 70.3ms on8validation images; excludes decoding/transport; not an exam-load benchmark |
| Independent test / real webcam video | Not run; no eventF1,falsealerts/hour or deployed FPS claim |
| Registry state | No candidate import/promotion or accepted revision |

These scores are against publisher labels, which include documented disputes.
A GPS device is labeled phone-positive. Training review excluded an obvious phone
from a publisher-negative example and quarantined an ambiguous device; both
originals remain preserved. Phone cases and a cordless landline caused false
positives; two phones in a mirror scene were missed. See the full experiment
report for sample IDs. No test results were used for tuning.

The highest AP50 was at epoch0, then declined. Fourteen training images and eight
validation images cannot establish robust generalization or a reliable overfitting
assessment. Subject/session identity is unknown; author grouping and duplicate
screening are conservative proxies. This subset is not representative exam footage.

Annotation source/license: official Open Images V7 catalog with V6boxes/V5human
labels; annotations CC-BY-4.0, image records list CC-BY-2.0 with attribution retained.
Code BSD-3-Clause; pretrained data-derived rights are recorded separately and do
not constitute production redistribution clearance. No real student collection.

Checkpoints: safetensors+JSON under
`D:\NeuroProctorML\runs\phone-pilot-20261024-02`, including selected
`best.safetensors` and atomic recovery generations. Artifact hashes and integrity
proof are in `../reports/phone-pilot-20261024.json`. These are experimental training
outputs, not an accepted registry bundle. ONNX export/equivalence remains pending.

Required acceptance remains >=90% applicable independently measured accuracy,
precision,recall,F1 plus defined real-video gates. The pilot falls below targets.
Further training requires a separately bounded next experiment; no retraining
loop or model promotion was initiated.


## Imported detector comparison - 2026-10-28

Sania YOLO12s, SHA256 c9edee36f87fb8d450c1608f9e2bd88a7c3f16e5351c1cbdc7079de5ff470d2a,
ran GPU first and CPU second. On the existing 62-image development cohort (64 GT
boxes), validation-selected confidence0.5 produced TP26/FP42/FN38, P0.382353,
R0.406250, F1=0.393939, AP50=0.315398, mAP50:95=0.227527, small-phone matches0/21.
This is reused development data and not fresh independent acceptance. The checkpoint
is not enabled, exported or promoted. Earlier experimental preference remains
unchanged. No training updates or original test image access. New experimental
F1 gate is0.80 independently measured; final desired P/R/F1 remains0.90.
See docs/ai/PHONE_DETECTION_RESULTS.md for methodology and limitations.
