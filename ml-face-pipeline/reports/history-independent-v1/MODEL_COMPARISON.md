# Measured model/profile comparison

| Module | Independent evidence | Result | Disposition |
| --- | --- | --- | --- |
| Face, general WIDER subset | 196 images / 1,635 valid faces | F1 68.31%, AP50 59.00% | Below 80% |
| Face, predeclared controlled subset | 49 images / one sufficiently large clear face each | P 95.83%, R 93.88%, F1 94.85% | Scoped accuracy screen met; no automatic enablement |
| Native 68 landmarks | 507 COFW tests | NME 11.36%; failure 43.39% | Below declared screen |
| Head pose | 460 held-out probes / 5 people, references excluded | Macro F1 41.39% | Below 80% |
| Eye heuristic vs camera gaze proxy | 120 held-out images / 4 people | Macro F1 5.33%; UNKNOWN 67.50% | Diagnostic only; anatomical pupil accuracy unmeasured |
| SFace verification | 449 genuine / 1796 impostor scored pairs | TAR 99.11%; FAR 5.57%; empirical EER 1.11% | Fails declared 1% FAR screen |
| PAD | Actual CPU/CUDA inference only | APCER/BPCER/ACER unmeasured | Disabled, unqualified |

Compared face profiles share exact weights; only supported input size and development-selected threshold differ. 320/.7 default is preserved; 640 was tested, 960/.5 improves face recall but costs latency and worsens COFW landmark NME. Do not promote a combined profile solely from detector F1. Head threshold calibration improves but fails independent accuracy; the pupil heuristic fails the camera-gaze proxy. No learned replacement was benchmarked, trained or selected using these holdouts. CPU SFace is newly available with real verification evidence but fails FAR. PAD CPU/CUDA works without attack qualification. Source/hashes and detailed metric definitions accompany each module report.
