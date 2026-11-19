Next concrete task: admit a genuinely new, representative labeled head/gaze cohort. Pointing04 has no unused identities after subject08; the existing video never clears the neutral-reference variance gate and has no independent direction labels. Do not rerun either new gaze candidate: ETH-XGaze ResNet18 scored54.72%, Gaze360 ResNet18 scored50.57% on development, and constant-bias correction failed cross-person validation. Do not tune on any opened final set.

From the repository root:

```powershell
Get-Content ml-face-pipeline/reports/optimization_progress.json
Get-Content ml-face-pipeline/model_cards/OPTIMIZATION_PASS_02.md
& .local_ai_staging/sania_surveillance/runtime/Scripts/python.exe ml-face-pipeline/scripts/verify_bundle.py
```

Before further inference, freeze subject/session-disjoint data admission with actual camera calibration, independently measured directional labels and a valid neutral-reference video interval. Keep UP/UNKNOWN and TILTED coverage explicit. BIWI/UPNA access blockers are already recorded; repeat an access probe only when its cause or source changes. A new train/validation/final split is required before any justified fine-tuning. The current125-test baseline and v0.3.0 wheel remain intact. Face needs separate development improvement in small-face recall; verification needs an independent single-person security cohort; PAD needs approved criteria and broader attack data. No application feature is authorized for automatic enablement.
