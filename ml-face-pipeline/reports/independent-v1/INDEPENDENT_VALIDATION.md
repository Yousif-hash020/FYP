# Independent facial AI validation

Actual machine: ASUS TUF Gaming F15 FX506LI, i5-10300H, ~32 GiB RAM, GTX 1650 Ti 4 GiB, driver 617.42, torch 2.9.1+cu126. Neural weights were not trained or modified. All application flags remain unchanged.

| Module | Independent evidence | Result | Disposition |
| --- | --- | --- | --- |
| Face, general WIDER subset | 196 images / 1,635 valid faces | F1 68.31%, AP50 59.00% | Below 80% |
| Face, predeclared controlled subset | 49 images / one sufficiently large clear face each | P 95.83%, R 93.88%, F1 94.85% | Scoped accuracy screen met; no automatic enablement |
| Native 68 landmarks | 507 COFW tests | NME 11.36%; failure 43.39% | Below declared screen |
| Head pose | 460 held-out probes / 5 people, references excluded | Macro F1 41.39% | Below 80% |
| Eye heuristic vs camera gaze proxy | 120 held-out images / 4 people | Macro F1 5.33%; UNKNOWN 67.50% | Diagnostic only; anatomical pupil accuracy unmeasured |
| SFace verification | 449 genuine / 1796 impostor scored pairs | TAR 99.11%; FAR 5.57%; empirical EER 1.11% | Fails declared 1% FAR screen |
| PAD | Actual CPU/CUDA inference only | APCER/BPCER/ACER unmeasured | Disabled, unqualified |

[WIDER FACE publisher](https://huggingface.co/datasets/CUHK-CSE/wider_face), CC BY-NC-ND 4.0: publisher validation annotations; 36 development images from 12 event groups, 196 holdout images from the other 49 groups. No publisher training image is used. Event disjointness is not subject disjointness.

[Pointing04 publisher](http://crowley-coutaz.fr/Head%20Pose%20Image%20Database.html): terms permit use with Gourier, Hall and Crowley (2004) citation. Series 2, development people 01–04 and held-out people 11–15; 837 image records. Same-person neutral references are excluded from the primary probe scores (368 development/460 holdout probes). Targets are instructed nominal pan/tilt, not precise instrumented rotation measurements. Publisher HTTP transport and absence of an independent publisher checksum remain provenance limitations.

[COFW publisher](https://data.caltech.edu/records/bc0bf-nc666), CC BY 4.0 per publisher API, and [author COFW68 annotations](https://github.com/g0lnaz/cofw68-benchmark), revision `f9af958ce1cf7ce81bd254f4c9180405edbf3fb9`: all 507 test images with manually annotated native 68 points and visibility. The annotation author expressly offers this benchmark for 300-W-trained models; the annotation repository has no separate license file. No training/threshold selection used these test images. Subject IDs are unavailable, so subject-disjointness cannot be independently certified.

[MPIIFaceGaze publisher](https://www.collaborative-ai.org/research/datasets/MPIIFaceGaze/), CC BY-NC-SA 4.0: 30 frozen images each from p00/p01 for development and p11–p14 for holdout (60/120). The linked university dataset host supplied the ZIP after the current landing-page download URL returned 404. Gaze labels derive from calibrated fixation targets and publisher face-center geometry, not this pipeline's predictions. They are a camera-relative gaze proxy, not anatomical pupil-position truth or a screen-location benchmark.

Sources are cited as Yang et al., WIDER FACE (CVPR 2016); Gourier et al. (2004); Burgos-Artizzu et al., COFW (ICCV 2013); Ghiasi and Fowlkes, Occlusion Coherence (2015); Zhang et al., Full-Face Appearance-Based Gaze Estimation (CVPRW 2017). Raw media remain ignored; no redistribution of images/embeddings is included. Historical pretrained image overlap cannot be exhaustively ruled out. Public dataset terms do not authorize real student biometric processing.

All 95 regression tests pass, including the original 83 cases, actual CUDA/CPU resolution parity, model loading, failure handling, isolation and the real SFace adapter. Technical tests and independent accuracy are distinct. No fully qualified examination model is declared. See the failure analysis, GPU measurements and owning integration handoff.
