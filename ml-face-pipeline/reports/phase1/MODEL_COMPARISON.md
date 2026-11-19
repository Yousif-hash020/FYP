# Model comparison and retained choices

Client date: 2026-10-30. Hardware: ASUS TUF Gaming F15 FX506LI, i5-10300H (4C/8T), ~32 GiB RAM, GTX 1650 Ti 4 GiB, driver 617.42, torch 2.9.1+cu126. Artifacts/hashes: [manifest](../model_cards/artifacts.json). No training or application promotion was performed.

Actual face comparison uses identical 11 source frames, fixed 320 input and final measured timings:

| Configuration | P50 ms | P95 ms | Inverse-mean FPS | Qualification |
| --- | ---: | ---: | ---: | --- |
| opencv_cpu | 9.984 | 10.799 | 98.07 | Incomplete |
| torch_cpu | 15.850 | 16.562 | 62.92 | Incomplete |
| torch_cuda | 8.527 | 9.030 | 117.41 | Incomplete |
| script_cuda | 7.638 | 7.775 | 131.51 | Incomplete |
| script_cuda_fp16 | 10.140 | 12.221 | 95.69 | Incomplete |
| dlib_hog_cpu | 71.903 | 72.793 | 13.88 | Incomplete |

Retain FP32 CUDA TorchScript for diagnostic detector throughput with verified CPU fallback. Reject FP16 as the default here because it is slower and exhibits larger box differences; its lower allocation alone is insufficient evidence. All face-count matches concern one reused subject and no reviewed multi-face support, so no accuracy winner is selected. Retain dlib 68 as the verified available landmark baseline; MediaPipe was researched, not compared experimentally.

Pose uses calibrated geometric deltas and pupil direction remains a conservative CPU heuristic. There is no evaluated learned-gaze replacement, independent angle benchmark or screen-gaze model. Do not describe these as GPU-trained models. PAD CPU/CUDA final inverse-mean rates are 107.12/106.94 FPS, effectively tied; prior CPU advantage and zero GPU need favor CPU for optional batch-one PAD diagnostics. Neither PAD backend is security-qualified.

SFace is a researched, unacquired candidate, not a verified model. InsightFace/SCRFD/RetinaFace/ArcFace, MediaPipe and ptgaze alternatives remain research candidates with model-specific dependency/rights/calibration work. Publisher headline scores are not local evaluation results. No training/fine-tuning was performed because reliable independent training/development data was not admitted. Existing phone/person training and models were untouched.
