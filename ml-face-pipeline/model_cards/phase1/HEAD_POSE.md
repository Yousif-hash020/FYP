# Geometric head pose diagnostic model card

Independently written OpenCV solvePnP adapter; no learned checkpoint. Generic 3D correspondence model, approximate actual-frame intrinsics, explicit per-scope five-stable-frame calibration, five-frame smoothing. Angles pitch/yaw/roll, null confidence. Image axes x right/y down; no screen-gaze or misconduct conclusion. Invalid/ambiguous input returns UNKNOWN.

21 analytic projection cases and failure/state tests passed; sampled demo stability and CPU latency recorded. The same synthetic projection geometry cannot establish human accuracy. Independent directional F1/confusion/angle error, camera calibration and representative variation are pending. No training. FUNCTIONAL_TEST_PASSED, EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED. [Details](../reports/HEAD_POSE_EVALUATION.md).
