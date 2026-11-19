# Failure analysis and decisions

Face: the larger input improves WIDER F1 from 43.83% to 68.31%, but small-face/crowd recall remains insufficient. The controlled subset was defined before predictions; its 94.85% F1 must not be generalized. No holdout retuning follows these results.

Landmarks: higher face recall does not imply a compatible predictor initialization. The frozen 960px pipeline worsens eye-center-normalized NME (0.1047 -> 0.1136) and failures (38.66% -> 43.39%). Occlusion, out-of-frame landmark abstentions, face box conventions and detector quality policy are relevant limitations. No crop padding is optimized on this test set. Standalone provided-box results also miss the screen; there is no basis to declare the unchanged dlib model qualified.

Head: missing/invalid landmarks and generic-face/intrinsics assumptions cause abstentions and large nominal-angle errors. Pitch is strongly compressed; development-only lower thresholds improve directional macro F1 without fixing geometry. Reference self-tests are excluded from primary scores. A learned model merits a separately pinned, development-selected experiment; training from scratch is not justified by these data alone.

Eyes: shadows/iris component selection, head motion and eye-in-head versus camera-relative label semantics limit interpretation. The proxy F1 is 5.33%; it does not validate direct pupil-center accuracy. No independent blink/glasses class labels exist in this subset. Keep diagnostics separate from screen gaze and misconduct.

Identity: development-calibrated threshold generalizes poorly in FAR (5.57% >1%). Five held-out identities and correlated pairs cannot establish deployment security. Do not retune on this holdout or hide failure-to-extract. PAD lacks an admitted actual attack protocol; inference scores do not resolve that.

Acquisition issues were handled by bounded, cached range reads with CRC/size checks and artifact hashes. HDF5 reader installation was confined to `.local/deps`. The initial head metric format omitted the unsupported TILTED output class; the corrected confusion matrix retains it, and the failed attempt log is preserved. The COFW primary normalizer follows author eye centers, declared before its predictions, with outer-corner values retained as secondary. No failed format/read attempt is counted as a successful accuracy run.
