# Controlled small-phone anchor experiment

Status: **COMPLETED; EXPERIMENTAL, NOT ACCEPTED**, 2026-10-24.

User approval: "Approve this bounded anchor comparison." Resource preflight,
all 296 development-image hashes, dataset/config/weight bindings and protected
prior-run artifacts passed before launch. No test media was accessed.

## Executed result

The single approved run completed 3 epochs / 177 optimizer updates in 63.960
seconds, with 259.93 MiB peak tensor allocation and 321.41 MiB retained run output.
No downloads, new media or extra training/inference runs. Merged AP50 selected
epoch 2; the fixed score 0.5 / IoU 0.5 settings were preserved.

| Development cohort | Default-anchor control F1 | Small-first F1 | Small-first precision / recall | TP / FP / FN | AP50 |
|---|---|---|---|---|---|
| Legacy 52 | 71.88% | 67.69% | 61.11% / 75.86% | 22 / 14 / 7 | 0.66328 |
| New 10 | 15.38% | 0.00% | 0.00% / 0.00% | 0 / 0 / 35 | 0.14605 |
| Merged 62 | 50.49% | 44.00% | 61.11% / 34.38% | 22 / 14 / 42 | 0.39731 |

New-subset box recall fell from 3/35 to 0/35. Small-area recall remains 0/21;
merged medium-area matches fell from 4/17 to 0/17, while large-area matches stayed
22/26. The training-label geometry improvement did not translate to improved
detection under this fine-tuning budget. Changed anchor semantics, short
optimization and appearance/domain mismatch are possible explanations, not
verified causes. Do not present anchor geometry as model-quality evidence.

Three of four frozen preference checks failed: legacy F1 <=0.6875, legacy FP >13,
and new-subset recall <0.5. Only legacy recall >=22/29 passed. Decision:
**DO_NOT_REPLACE_BASELINE**. Keep the expanded weight1 experimental checkpoint
preferred. The candidate is retained as a failed development comparison.
AP uses all retained scored predictions; its nonzero new-subset value does not
contradict zero recall at the fixed score threshold. No thresholds were changed.

Best SHA256: `cc150d0ce69e75b731b42565e5b450cec013eb5fc02bda93153323e7f80a1af9`.
All 12 checkpoint-generation hashes, actual optimizer/scheduler step 177, selected
epoch weight equality, 25 source snapshots and exact config/data bindings pass.
All 167 protected previous-run files remain unchanged. The saved error ledger
accounts for all 14 FP / 42 FN, with nine paired image-level error changes versus
the same-data control. No post-training label/cohort/checkpoint-selection edits.

Five actual fine-tuning experiments have completed; none is independently
accepted. Test media remains sealed; no export or registry promotion. No trainer
remains running and this one-run approval is consumed. Do not repeat this short
anchor-only recipe or begin an unapproved additional experiment.

Evidence: [experiment and comparison](../../ml/reports/phone-small-anchor-20261024.json),
[saved-prediction diagnostics](../../ml/reports/small-anchor-diagnostics-20261024.json),
[launch preflight](../../ml/reports/small-anchor-preflight-20261024.json).

## Evidence and hypothesis

The previous small-phone run missed all 21 small-area development-validation
boxes at score 0.5 / IoU 0.5. A CPU analysis of **training labels only** found that
the installed SSDLite detector's default anchor geometry poorly covers small
phones. No validation/test labels selected the proposed scale; no media was
opened, no pretrained model inference or GPU training was performed for this
analysis. A zero synthetic tensor supplied backbone feature-grid dimensions.

The installed torchvision 0.24.1 implementation uses six feature maps and scales
`[0.2, 0.35, 0.5, 0.65, 0.8, 0.95, 1.0]`. At 320px, the smallest square anchor
is 64px wide. The proposed profile changes only the first scale, 0.2 to 0.05,
giving a 16px square anchor and correspondingly smaller aspect-ratio anchors.
Its geometric-mean square anchor also changes, from sqrt(0.2*0.35) to
sqrt(0.05*0.35). Aspect ratios, head dimensions, grids and all later scales remain
the same: 3,234 anchors and 3,440,060 parameters.

| Training geometry | Default | Proposed small-first |
|---|---|---|
| Small boxes with best-anchor IoU >=0.25 | 0 / 38 | 35 / 38 |
| Small boxes with best-anchor IoU >=0.5 | 0 / 38 | 6 / 38 |
| Mean best-anchor IoU, small boxes | 0.14046 | 0.38212 |
| Medium boxes with best-anchor IoU >=0.5 | 32 / 40 | 23 / 40 |
| Large boxes with best-anchor IoU >=0.5 | 76 / 76 | 76 / 76 |

This is **geometry coverage, not measured detector recall or AP**. SSD can regress
from poor overlap and forces a ground-truth match. Medium-box coverage worsens,
so an observed small-phone gain may come with a tradeoff. Spatial sampling,
appearance, domain coverage and the short optimization budget may still limit
performance. A changed anchor profile preserves tensor shapes but changes the
pretrained head's coordinate semantics; it requires actual fine-tuning before
any quality claim. Higher input resolution alone also changes spatial sampling
and is a separate experiment, not part of this comparison.

Evidence: [training geometry](../../ml/reports/phone-anchor-geometry-20261024.json).
Implementation comes from the pinned local torchvision source, not an assumption
about a newer upstream release. The geometry report records installed versions.

## Frozen comparison

Use the exact reviewed 234-train / 62-validation dataset from the preceding run:
`D:\NeuroProctorML\datasets\phone-openimages-v1\small-phone-v1\reviewed-dataset-v1.json`.
SHA256: `2d105780f9be0771cbae2003b4d1c93b7fc8945dc8a311c2c9003b468406741d`.
The same publisher attribution, rights limitations and author-group proxies apply.
No new images, altered labels, replacements or extra downloads. Original eight
test records/media stay sealed. This remains development data, not independent
exam/webcam evidence.

Config: `ml/configs/phone-small-anchor-v1.json`.
SHA256: `66507df24f7e18dfa1bfcfa42182592725dcfdfaceb7476c3e522728a68cef70`.
It differs from `phone-small-data-v1.json` only by the explicit
`anchor_profile: small_first_v1` setting. The previous profile was implicitly
`torchvision_default`. The factory preserves the old default behavior.

Start from the same official COCO checkpoint, not a previously fine-tuned model:
`D:\NeuroProctorML\pretrained\ssdlite320_mobilenet_v3_large_coco-a79551df.pth`.
SHA256: `a79551df90c79834bcd3bb3845ef9d966b5449a3a9b2833ae8404778ca5d65d2`.
Keep 320px, batch 2, accumulation 2, FP32, seed 24023, SGD lr 0.002, momentum 0.9,
weight decay 0.0005, cosine schedule, negative-loss weight 1 and existing flips/
brightness jitter. Do not reset the head, change thresholds or add another loss.
Keep checkpoint selection by **maximum AP50 on merged 62 validation images**.

The controlled reference is `phone-small-data-20261024-01`, selected epoch 2,
best SHA256 `02ec81836cc8d734bfe33418538025f010aaa865e2228e454389ac8a6ff4c1b7`.
Its merged AP50 / F1 were 0.43716 / 50.49%; legacy-52 F1 was 71.88%; new-subset
box recall was 3/35 and small-area recall 0/21. Compare the same cohort IDs, fixed
score 0.5 / IoU 0.5, and the same area definitions. Preserve all saved predictions
and failures. Report merged 62, legacy 52 and new 10 separately; report the 21
small-area boxes separately from all 35 new-subset boxes. No per-cohort checkpoint
selection or post-training label/threshold changes.

The preferred experimental model remains the earlier expanded weight1 checkpoint
`757743df8a1a8c9e24bcdc3875824d825d7d0303875b0bc58a2ba8970853284c`.
Retain it unless all four previously frozen development-preference checks pass:

1. Legacy-52 box F1 >0.6875.
2. Legacy-52 FP <=13.
3. Legacy-52 box recall >=22/29.
4. New-10 box recall >=0.5.

These are preference checks, not independent acceptance. Actual small-area
recall, AP50/AP75/approximate mAP, legacy errors and any regressions must still be
reported. One seed/run cannot establish statistical significance. Independent
>=90% metric targets and real-video admission/evaluation gates remain unchanged;
no registry promotion, accepted bundle or production export is authorized.

## Approved resource envelope

| Resource | Limit |
|---|---|
| Downloads / additional images | Zero |
| Additional disk | 512 MiB; leave at least 20 GiB free on D: |
| Training runs | One |
| GPU training | At most 600 seconds, 3 epochs, 200 optimizer updates |
| Allocated GPU memory | 2 GiB |
| Expected updates on fixed data | 177 over three epochs |
| Launch prerequisites | GPU >=2304 MiB free; RAM >=4 GiB free; no other trainer |

Same head dimensions and checkpoint cadence imply approximately 12 checkpoint
generations and about 325 MiB of run output, bounded by 512 MiB. This is an
estimate, not a claimed resource measurement. Recheck resources and protected
artifact/data/config/weight hashes immediately before launching. Do not terminate
other applications. Stop on OOM, nonfinite loss/gradients, integrity errors or the
first budget limit. Do not restart with an enlarged budget or automatically run
another seed/profile. Resume, if needed, retains the original wall deadline and
optimizer-step budget.

Budget: `ml/configs/phone-small-anchor-budget-proposal.json`, now `APPROVED`.
Completed output:
`D:\NeuroProctorML\runs\phone-small-anchor-20261024-01`.

## Implementation and completed focused checks

- `model_factory.py` builds the pinned model and validates the explicit profile.
  Default behavior is preserved; unknown profiles and unplanned resolutions fail.
- `pilot.py` uses this factory. Future source/config snapshots bind the profile;
  previous snapshots/checkpoints are unchanged. Anchor scales must be reconstructed
  from config when restoring weights; a safetensors file alone does not encode them.
- `anchor_geometry.py` is CPU-only and refuses validation/test inputs to its
  coverage function. The actual experiment used training boxes only.
- Four focused checks passed in 6.79 seconds: default-model equality, retained
  head compatibility, invalid profile/resolution refusal and train-only geometry
  behavior, plus the existing pilot resource/test-access checks.
- Actual official checkpoint strict loading and finite parameters pass on CPU.
  Scoped Ruff and formatting pass. All 144 protected prior-run artifact files
  remain unchanged. No GPU use, new training or test-media access in preparation.

[Preparation report](../../ml/reports/small-anchor-preparation-20261024.json).
Test XML: `artifacts/test-results/ml-anchor-profile-preparation-20261024.xml`.

Executed command (preserve the completed output directory; do not repeat):

```powershell
$env:PYTHONPATH = 'ml'
D:\NeuroProctorML\.venv\Scripts\python.exe -X utf8 -u -m phone_training.pilot `
  --config ml/configs/phone-small-anchor-v1.json `
  --dataset D:\NeuroProctorML\datasets\phone-openimages-v1\small-phone-v1\reviewed-dataset-v1.json `
  --root D:\NeuroProctorML\datasets\phone-openimages-v1 `
  --weights D:\NeuroProctorML\pretrained\ssdlite320_mobilenet_v3_large_coco-a79551df.pth `
  --weights-sha256 a79551df90c79834bcd3bb3845ef9d966b5449a3a9b2833ae8404778ca5d65d2 `
  --run D:\NeuroProctorML\runs\phone-small-anchor-20261024-01
```

Part 12 of the [controlling ML prompt](AI_ML_OWNERSHIP_PROMPT.md) states:
"Request separate approval when exceeding a known limit." The prior approvals
each allowed one run and are consumed. The user has now separately approved this
single bounded anchor comparison, which is now complete and consumed. No further
run is included in that approval.
