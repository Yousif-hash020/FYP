# Video and controlled-perturbation validation

Client date: 2026-10-30. Hardware: ASUS TUF Gaming F15 FX506LI, i5-10300H (4C/8T), ~32 GiB RAM, GTX 1650 Ti 4 GiB, driver 617.42, torch 2.9.1+cu126. Artifacts/hashes: [manifest](../model_cards/artifacts.json). No training or application promotion was performed.

Only the existing Sania `headpose-detection.mp4` and `gaze-detection.mp4` were used. Hashes and sizes are in [evaluation-v2.json](evaluation-v2.json). They are 1024x656 screen recordings with one apparent subject and existing model overlays; overlays were never labels. Original terminal head frame 487 failed decode in the initial extraction. v2 samples frame indices 32..446, step six, and all requested 70+70 frames decode. Excluding the known failed terminal frame is explicit; no claim of full-file integrity is made.

At each source's own FPS, media timestamps are preserved. This is sparse prerecorded processing with repeated seeks and no real-time pacing. Separate session scopes have separate calibration/smoothing/timers. Image count review preceded these video runs. Two absent-face and nine one-face selected images have manually reviewed count-only labels; no head/eye/angle/identity/PAD truth exists. Upstream media cannot establish independent acceptance or security accuracy.

Head clip: 64/70 landmark frames, head distribution `{'UNKNOWN': 15, 'FORWARD': 37, 'LEFT': 9, 'RIGHT': 5, 'DOWN': 4}`, eye distribution `{'UNKNOWN': 37, 'CENTER': 31, 'RIGHT': 1, 'LEFT': 1}`. Gaze clip: 60/70, head `{'UNKNOWN': 17, 'FORWARD': 53}`, eye `{'UNKNOWN': 45, 'CENTER': 15, 'LEFT': 3, 'RIGHT': 7}`. Head known-to-known changes reduce from 10 raw to 6 smoothed; gaze-eye from 2 to 0. Unknowns remain in coverage reporting. Lower changes can mean lag and do not establish accuracy.

Both v2 clips finish explicitly calibrated. v1 gaze calibration was canceled by early no-face samples, correctly remaining UNKNOWN. The revised offline trigger begins at frame >=97, not a human-certified neutral pose. Camera-facing calibration still requires an authorized neutral action in any future real integration. Metadata-only results, interval START/END events and timings are preserved in `video-v2-0.json` and `video-v2-1.json`; no crops or embeddings are exported.

Eight additional controlled cases from head frame 97 executed successfully. They are transformations of reused media, not eight independent people or representative video tests. Every uncalibrated head result is UNKNOWN; darkness, artificial eye occlusion and the flat no-face frame keep eye UNKNOWN.

| Transformation | Detected face count | Quality | Eye direction |
| --- | ---: | --- | --- |
| original_1024x656 | 1 | HEURISTIC_QUALITY_PASSED | CENTER |
| resize_320x205 | 1 | HEURISTIC_QUALITY_PASSED | UNKNOWN |
| resize_640x410 | 1 | HEURISTIC_QUALITY_PASSED | CENTER |
| resize_1280x820 | 1 | HEURISTIC_QUALITY_PASSED | UNKNOWN |
| darken_to_15_percent | 1 | INSUFFICIENT | UNKNOWN |
| gaussian_blur_31 | 1 | INSUFFICIENT | UNKNOWN |
| synthetic_eye_occlusion | 1 | HEURISTIC_QUALITY_PASSED | UNKNOWN |
| uniform_no_face | 0 | NO_FACE | UNKNOWN |

Actual glasses, labeled natural blinks, cross-person lighting, physical print/replay attacks, multiple people in natural video and independent pose/gaze labels remain untested. Synthetic eye masking is not glasses validation. [controlled-perturbations.json](controlled-perturbations.json) and [video metrics](evaluation-v2.json) make these limits explicit. No live student, webcam or audio capture occurred. Status: functional diagnostic video execution passed; independent video accuracy EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED.
