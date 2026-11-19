# Independent facial landmark evaluation

Actual machine: ASUS TUF Gaming F15 FX506LI, i5-10300H, ~32 GiB RAM, GTX 1650 Ti 4 GiB, driver 617.42, torch 2.9.1+cu126. Neural weights were not trained or modified. All application flags remain unchanged.

Existing dlib 68 predictor SHA `fbdc2cb80eb9aa7a758672cbfdda32ba6300efe9b6e6c7a299ff7e736b11b92f`, CPU only. COFW has 507 native manually annotated 68-point test faces with visibility labels. MATLAB coordinates are converted from one-based to zero-based. The publisher's standardized detection boxes initialize the standalone diagnostic; they are not claimed to be human face-box truth. No test image trained or calibrated the predictor.

The primary normalizer is the distance between the means of GT points 36:42 and 42:48, matching the author evaluation. Measurement protocol v2 was frozen **before any COFW inference** after inspecting the author's Main.m. The earlier outer-corner definition is retained as a secondary metric; it must not be confused with eye-center-normalized COFW results. Failure means NME>0.10 or unavailable prediction. Declared screening targets are mean NME<=0.08 and failure rate<=0.10, not an official approval standard.

| Initialization/pipeline | Available /507 | Available-only mean NME | Failure rate incl. unavailable |
| --- | ---: | ---: | ---: |
| Original 320/.7 complete diagnostic pipeline | 475 | 0.1047 | 38.66% |
| Frozen 960/.5 complete diagnostic pipeline | 459 | 0.1136 | 43.39% |
| Predictor with provided standardized boxes | 499 | 0.1305 | 40.63% |

For the 960px candidate, 48 inputs lack accepted landmarks. Mean NME is conditional on the available outputs; the failure denominator remains all 507. Occlusion strata and per-sample errors are preserved in `independent-v1/cofw-holdout.json`. Native predictor output, not a remapped 98/106-point model, is evaluated. Neither variant meets the declared screen. The higher-resolution face candidate does not establish a landmark improvement. No post-test crop/threshold tuning is performed. Reference/predictor/media rights remain separate from accuracy, and a real glasses-specific benchmark is absent. CPU landmark latency is measured in the independent-video module timings.
