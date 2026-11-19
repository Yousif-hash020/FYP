# Frozen CPU crop inference experiment

Status: **COMPLETED; EXPLORATORY, NOT ACCEPTED**, 2026-10-24.

## Actual result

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

Evidence: `ml/reports/phone-tiled-cpu-20261024.json`.

## Retained rationale and frozen plan


The seven completed phone fine-tuning runs have not detected the fixed 21 small
development objects at score 0.5 / IoU 0.5. Whole-frame 512px training also failed
the frozen preference rule. This experiment changes how existing pixels are
presented to the 320px detector, without more training or downloads.

The [SAHI research paper](https://arxiv.org/abs/2202.06934) motivates sliced
inference for small objects. Its results on other detectors and aerial datasets
are not evidence of NeuroProctor phone accuracy. This implementation uses our
existing pinned dependencies; it does not install or reproduce the SAHI package.

## Frozen method before execution

Use the convergence epoch-2 checkpoint, the same controlled 320px reference used
for the resolution comparison. It is not the globally preferred expanded model.
All input hashes are pinned in `ml/configs/phone-tiled-cpu-probe-v1.json`.

For each of the 62 development images, run four overlapping crops at 320px.
Two tiles per axis span the whole original dimension, with approximately 25%
overlap relative to tile size, rounded up to pixels. Model outputs already refer
to original crop pixels: translate their coordinates without another resize.
Combine these with the previously verified CPU full-frame predictions. Apply
fixed, score-ordered single-class NMS at IoU 0.5, keeping at most 300 detections.

Report the unchanged cached baseline, baseline with the same external merge NMS,
and global plus four crops. This separates effects of additional NMS from the
added views. Preserve score 0.5, evaluation IoU 0.5, legacy52/new10 IDs and the same
21 small truth objects using 320px reference area. No tile, score or NMS sweep.

Limits: 240 seconds, 248 new forwards, two CPU threads, 64 MiB total output.
No optimizer updates, GPU use, downloads, test media, export or promotion.
Stop on integrity, time, forward-count or output-limit failure; incomplete runs
do not supply a complete quality score. Preserve partial evidence; no automatic
rerun. The original one-run GPU training approvals remain consumed.

Cached full-frame predictions avoid 62 unnecessary forwards. Actual timing is
for the four additional views plus decode/merge; a live pipeline would require
five forwards per image. Do not report this as end-to-end latency or webcam FPS.

## Decision

This is development evidence only. Keep the existing preferred experimental
checkpoint and application behavior regardless of this probe. A promising result
would require a separately frozen independent image/video evaluation and latency
measurement; repeated development results cannot satisfy acceptance.
