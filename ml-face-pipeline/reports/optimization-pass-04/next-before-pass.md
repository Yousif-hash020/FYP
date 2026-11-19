# Pass03 checkpoint - measured; qualification unfinished

The bounded targeted pass is complete. Do not repeat its searches, acquisition, model runs or regression suite unchanged. Start with [qualification decisions](optimization-pass-03/qualification-decision.json) and the [current model/evidence card](../model_cards/OPTIMIZATION_PASS_03.md). All134 tests passed; package/runtime remain v0.3.0. No model was promoted or enabled.

1. **Small faces:** existing final F1 81.21%, lower95CI76.32% still fails. Development1280/1536/scale-switch gained only modestly (best86.33% versus85.29%), at additional compute/VRAM. Stop same-family resolution/tiling searches. A next experiment needs representative small-face development data and a justified different candidate; predeclare admission criteria before acquiring a new final cohort. Existing detector finals remain untouched this pass.
2. **Head:** new16-ID/400-probe BIWI final83.10% six-supported-class macro-F1, identity95CI68.02-90.83%; five common directions79.72%, onlyone TILTED and no UNKNOWN truth. Original pitch5 final59.26% is retained. Pitch10 was chosen onlybetween predeclared controls on four development IDs before final. All20 acquired BIWI identities are now opened: no threshold/ref/crop selection from final. Next work needs separate development footage with valid neutral calibration plus more roll/UNKNOWN and independent identities; diagnose availability using development, never by removing failing final references. Do not present the oldone-ID89.07% as cross-identity accuracy.
3. **Verification:** no missing-weight/input/download/runtime blocker remains. New frozen threshold failed FAR3.29% and end-to-endTAR78.75%;78/400 genuine attempts unavailable. Predeclared LFW threshold control still only77.75% end-to-end. Retain the300-ID LFW49.92% failure. A future experiment must establish a representative consented enrollment/device/attack protocol, separate development threshold cohort, sufficient independent identities and prespecified FAR/FRR/end-to-end criteria. Never bypass the single-authorized-face check or select a threshold from either opened final.
4. **Gaze:** coordinate/ground-truth/calibration audit complete. No UP/UNKNOWN truth, no anatomical pupil or per-session screen-gaze truth. Keep the57.29% diagnostic and prior rejected candidates; no further checkpoint download until representative calibrated directional labels support the intended task. Head-relative and camera-vector LEFT/RIGHT need explicit conversion.
5. **PAD:** weights and research data are present and executable. Mandate remains conditional/unconfirmed in retained approved scope; numerical gates absent. Do not invent them or repeat access searches. Print-only9-ID/97-scored/39-unavailable evidence does not qualify replay/masks/unseen devices. Disabled.

Review commands from `ml-face-pipeline/` (read-only; do not rerun final evaluators):

```powershell
Get-Content reports/optimization-pass-03/qualification-decision.json
Get-Content model_cards/OPTIMIZATION_PASS_03.md
../.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe scripts/verify_bundle.py
```

Keep all work inside this owned folder. No shared application/Git changes or new wheel are pending. No extra manual test or resource approval is requested by this checkpoint. New work should satisfy a missing evidence requirement before another GPU experiment.
