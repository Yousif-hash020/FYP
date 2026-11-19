Next: implement development-only metric camera normalization for the ETH-XGaze-trained ResNet18 gaze candidate. Inspect its pinned author preprocessing and acquire the original MPIIFaceGaze camera calibration before downloading weights. Inference must estimate geometry from images; never supply gaze targets or ground-truth head pose. Verify inverse rotation to camera axes, then compare on p02/p03 only. Reserve new identities and UP/UNKNOWN coverage for a separately frozen final cohort. Do not rerun opened final evaluations.

From the repository root:

```powershell
Get-Content ml-face-pipeline/reports/optimization_progress.json
Get-Content ml-face-pipeline/reports/optimization-pass-01/runtime-limitations.json
Get-Content ml-face-pipeline/scripts/prepare_gaze_v2.py
Get-Content ml-face-pipeline/scripts/evaluate_gaze_landmarks_v2.py
& .local_ai_staging/sania_surveillance/runtime/Scripts/python.exe ml-face-pipeline/scripts/verify_bundle.py
```

Candidate author: https://huggingface.co/hysts/ptgaze-eth-xgaze-resnet18 . Fetch/pin normalization code first; raw-crop inference would invalidate this comparison. Head pose retains priority when a legitimate fresh measured-direction cohort becomes accessible; the BIWI/UPNA probes are already recorded and must not be repeated unchanged.
