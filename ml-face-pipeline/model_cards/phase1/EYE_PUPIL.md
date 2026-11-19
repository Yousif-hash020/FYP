# Eye/pupil heuristic diagnostic model card

Masked contrast/connected-component pupil approximation using independent left/right eye-local rotated coordinates, binocular agreement, quality/closed-eye/head-angle checks and per-scope five-frame smoothing. CPU only, no pretrained gaze neural network. LEFT/RIGHT/UP/DOWN/CENTER/UNKNOWN with null confidence. No precise screen-gaze claim.

15 generated direction/roll cases and negative/crop/quality tests passed. Real demos have high UNKNOWN coverage; glasses/glints/natural blinks and independent directional metrics are unvalidated. A valid software heuristic is not a qualified gaze classifier. Default eye-dependent application alerts remain off. No training. FUNCTIONAL_TEST_PASSED, EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED. [Details](../reports/EYE_PUPIL_EVALUATION.md).
