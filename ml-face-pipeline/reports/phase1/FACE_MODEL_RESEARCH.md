# Face model research and selection

Client date: 2026-10-30. Hardware: ASUS TUF Gaming F15 FX506LI, i5-10300H (4C/8T), ~32 GiB RAM, GTX 1650 Ti 4 GiB, driver 617.42, torch 2.9.1+cu126. Artifacts/hashes: [manifest](../model_cards/artifacts.json). No training or application promotion was performed.

| Capability | Candidate and source | Decision from actual evidence |
| --- | --- | --- |
| Face detection | [YuNet](https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet) | Official 232,589-byte MIT model; exact pinned weights run on OpenCV CPU and torch CPU/CUDA; selected diagnostic candidate. |
| Detection baseline | Existing dlib HOG | Actual measured CPU baseline; decision margin is not a probability. |
| Face/landmark alternative | [MediaPipe Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker/python) | Dense learned landmark alternative; package/model absent here. No claim about this machine's CUDA support, latency or relative accuracy. |
| Lightweight learned detection/verification | [InsightFace SCRFD/RetinaFace/ArcFace families](https://github.com/deepinsight/insightface) | Research/training weight rights and deployment access need model-specific review. Not downloaded or benchmarked; not ranked below YuNet on unmeasured accuracy. |
| Landmark baseline | [dlib 68-point predictor](https://github.com/davisking/dlib-models) | Existing verified 99,693,937-byte file reused; CPU inference works. Training-data terms remain a deployment blocker. |
| Learned gaze candidate | [ptgaze implementation](https://github.com/hysts/pytorch_mpiigaze_demo) | Supports pretrained gaze approaches and camera normalization. Not installed/acquired; weights, calibration conventions and training overlap require review. Repository support does not prove Windows speed or independent accuracy. |
| Verification | [OpenCV SFace](https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_recognition_sface) | Official Apache-2.0 candidate. Bounded acquisition timed out; no real embedding test or model ranking. |
| PAD | [MiniFASNetV2](https://github.com/minivision-ai/Silent-Face-Anti-Spoofing/tree/b6d5f04ad78778917853b25c778acef6d5626d15) | Exact official Apache-2.0 checkpoint executes CPU/CUDA. Attack detection remains unqualified. |

The selected YuNet executor implements only the hash-pinned 106-node graph's eight operator kinds, with embedded numeric tensors. It does not install an ONNX framework or load arbitrary models. FP32 parity and latency are measured, not inherited from published WIDER results. An optional ONNX parser-wheel fetch stalled and was abandoned; no parser wheel was installed. Stronger model selection requires representative independent data, not comparisons of publisher headline scores.

The pinned [Sania repository](https://github.com/Sania-hasann/Cheating-Surveillance-System) was reviewed locally. Hardcoded 640x480 intrinsics, shared calibration/history, optimistic missing-face defaults and brittle eye-threshold geometry were replaced with independently written adapters. Original code, predictor and videos are preserved. No phone model was inspected for this task. Scope retains verification/PAD through existing Sprint 13/14 foundations, whose private runtime/reference ports are currently metadata-only.

Dataset access findings are in [dataset-sources.json](../evaluation/dataset-sources.json). EYEDIAP's official linked Zenodo record is restricted; OULU-NPU has an institutional EULA procedure. Columbia and BIWI did not yield an admitted local subset. No inaccessible candidate is counted as evaluated. No reliable independent training data is admitted, so training is not justified.
