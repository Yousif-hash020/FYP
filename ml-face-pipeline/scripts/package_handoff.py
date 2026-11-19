# ruff: noqa: E501
"""Build owned textual handoff artifacts from preserved real measurements.

No downloads, model promotion, application edits or Git writes.
Long Markdown paragraphs and pinned URLs intentionally exceed the code line limit.
"""

import hashlib
import importlib.metadata
import json

from bootstrap import ROOT


def write(relative, value):
    path = ROOT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value.strip() + "\n", encoding="utf-8")


def write_json(relative, value):
    write(relative, json.dumps(value, indent=2, ensure_ascii=False))


def main():
    if (ROOT / "reports/independent-v1/validation-summary.json").exists():
        raise RuntimeError("Phase1 generator is historical; use report_independent.py")
    measured = json.loads((ROOT / "reports/evaluation-v2.json").read_text(encoding="utf-8"))
    earlier = json.loads((ROOT / "reports/evaluation-v1.json").read_text(encoding="utf-8"))
    hardware = json.loads((ROOT / "reports/hardware-preflight.json").read_text(encoding="utf-8"))
    perturbations = json.loads(
        (ROOT / "reports/controlled-perturbations.json").read_text(encoding="utf-8")
    )
    modes = measured["models"]
    head, gaze = measured["videos"]
    pad = measured["pad_functional"]
    cv_revision = "48b10fa505aeb51fbd127fc60a5c660040e823b7"
    pad_revision = "b6d5f04ad78778917853b25c778acef6d5626d15"
    yunet_sha = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
    landmark_sha = "fbdc2cb80eb9aa7a758672cbfdda32ba6300efe9b6e6c7a299ff7e736b11b92f"
    pad_sha = "a5eb02e1843f19b5386b953cc4c9f011c3f985d0ee2bb9819eea9a142099bec0"
    sface_sha = "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79"
    base = f"https://github.com/opencv/opencv_zoo/tree/{cv_revision}/models"
    sources = [
        {
            "id": "SANIA_LOCAL_DEMOS",
            "url": "https://github.com/Sania-hasann/Cheating-Surveillance-System",
            "revision": "9da40d98785234db98fe16889844514afd564400",
            "access": "EXISTING_LOCAL_SNAPSHOT",
            "admitted_for_independent_acceptance": False,
            "reason": "Screen recordings, one apparent subject, no head/eye/identity/PAD truth, unresolved media rights",
            "media": measured["media"],
        },
        {
            "id": "EYEDIAP",
            "url": "https://www.idiap.ch/en/dataset/eyediap",
            "download_record": "https://zenodo.org/records/4467455",
            "access": "RESTRICTED_EULA_INSTITUTIONAL_SIGNATORY",
            "downloaded": False,
            "admitted_for_independent_acceptance": False,
            "reason": "Official linked record requires permanent-position signatory and institutional email; no access request sent",
        },
        {
            "id": "COLUMBIA_GAZE",
            "url": "https://www.cs.columbia.edu/CAVE/databases/columbia_gaze/",
            "access": "OFFICIAL_PAGE_DOWNLOAD_LINK_MISSING_IN_PARSED_SECTION",
            "downloaded": False,
            "declared_terms": "Non-commercial use with citation",
            "admitted_for_independent_acceptance": False,
            "reason": "Download section says here but exposes no dataset link; no verified local dataset",
        },
        {
            "id": "BIWI",
            "url": "https://data.vision.ee.ethz.ch/cvl/gfanelli/head_pose/head_forest.html",
            "access": "OFFICIAL_PAGE_HTTP_403",
            "downloaded": False,
            "publisher_loader": "https://huggingface.co/datasets/ETHZurich/biwi_kinect_head_pose/blob/main/biwi_kinect_head_pose.py",
            "admitted_for_independent_acceptance": False,
            "reason": "No bounded, rights-reviewed local image/pose subset; sequences must be grouped by person, not treated as independent subjects",
        },
        {
            "id": "OULU_NPU",
            "url": "https://sites.google.com/site/oulunpudatabase/welcome",
            "access": "EULA_AND_INSTITUTIONAL_REQUEST_REQUIRED",
            "downloaded": False,
            "admitted_for_independent_acceptance": False,
            "reason": "Official procedure requires permanent institutional signatory and academic email; no request sent",
        },
    ]
    write_json(
        "evaluation/dataset-sources.json",
        {
            "client_date": "2026-10-30",
            "sources": sources,
            "independent_acceptance_samples": 0,
            "training_samples": 0,
        },
    )
    write_json(
        "evaluation/admission-template.json",
        {
            "status": "TEMPLATE_ONLY_NO_REAL_DATA_ADMITTED",
            "root": ".local/independent-data",
            "records": [
                {
                    "id": "replace-with-real-sample-id",
                    "relative_path": "image.png",
                    "sha256": "replace-with-verified-file-hash",
                    "source_url": "https://publisher.example/dataset",
                    "license": "replace-with-reviewed-permitted-terms",
                    "rights_reviewed": False,
                    "labels_reviewed": False,
                    "label_origin": "human_or_publisher_ground_truth",
                    "subject_id": "real-subject",
                    "session_id": "real-session",
                    "split": "validation",
                    "face_boxes": [],
                    "head_direction": "UNKNOWN",
                    "eye_direction": "UNKNOWN",
                }
            ],
            "instructions": "Call data_audit.audit_samples on admitted local records. Freeze subjects/sessions and reviewed task labels before evaluation; never relabel from predictions.",
        },
    )
    artifacts = [
        {
            "id": "yunet-2023mar-fp32",
            "path": ".local/yunet.onnx",
            "bytes": 232589,
            "sha256": yunet_sha,
            "revision": cv_revision,
            "source": f"{base}/face_detection_yunet",
            "license": "MIT",
            "present_and_executed": True,
            "devices_executed": ["opencv_cpu", "torch_cpu", "cuda"],
            "input": "RGB uint8 HWC -> BGR letterbox 320x320 -> NCHW float32 0..255",
            "output": "pixel xyxy boxes, five pixel keypoints, uncalibrated model detection scores",
            "qualified": False,
        },
        {
            "id": "dlib-68",
            "path": "../.local_ai_staging/sania_surveillance/original_models/shape_predictor_68_face_landmarks.dat",
            "bytes": 99693937,
            "sha256": landmark_sha,
            "source": "Verified existing Sania snapshot; model guidance https://github.com/davisking/dlib-models",
            "license": "Predictor training-data restrictions require review; not redistributed",
            "present_and_executed": True,
            "devices_executed": ["cpu"],
            "output": "68 finite in-frame original-pixel xy points",
            "qualified": False,
        },
        {
            "id": "MiniFASNetV2-2.7-80x80",
            "path": ".local/minifas-v2.pth",
            "bytes": 1849453,
            "sha256": pad_sha,
            "revision": pad_revision,
            "source": f"https://github.com/minivision-ai/Silent-Face-Anti-Spoofing/tree/{pad_revision}",
            "git_blob": "47c4af2023fb072c0f5b0e0ade4824053a0558e1",
            "license": "Apache-2.0",
            "present_and_executed": True,
            "devices_executed": ["cpu", "cuda"],
            "input": "face crop scale 2.7, edge-shifted, BGR 80x80 NCHW float32 0..255 (no /255)",
            "output": "three raw softmax scores; class 1 publisher bona-fide; no decision or calibrated confidence",
            "qualified": False,
            "application_enabled": False,
        },
        {
            "id": "SFace-2021dec",
            "path": ".local/sface.onnx",
            "expected_bytes": 38696353,
            "expected_sha256": sface_sha,
            "revision": cv_revision,
            "source": f"{base}/face_recognition_sface",
            "license": "Apache-2.0 per official publisher",
            "present_and_executed": False,
            "status": "BOUNDED_DOWNLOAD_TIMED_OUT_NO_ARTIFACT",
            "qualified": False,
            "application_enabled": False,
        },
    ]
    artifacts.extend(
        {"id": "yunet-export-v2", **v, "qualified": False} for v in measured["exports"]
    )
    for item in artifacts:
        path = ROOT / item["path"]
        if item.get("present_and_executed") or item["id"] == "yunet-export-v2":
            assert (
                path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"]
            )
    write_json(
        "model_cards/artifacts.json",
        {
            "artifacts": artifacts,
            "all_models_production_accepted": False,
            "training_performed": False,
            "default_biometric_features_enabled": False,
        },
    )
    dependencies = {}
    for name in (
        "torch",
        "torchvision",
        "numpy",
        "opencv-python",
        "dlib-bin",
        "protobuf",
        "Pillow",
        "psutil",
        "nvidia-ml-py",
        "pytest",
        "pydantic",
        "httpx",
        "setuptools",
    ):
        dependencies[name] = importlib.metadata.version(name)
    write_json(
        "model_cards/dependencies.json",
        {
            "python": hardware["python"],
            "versions": dependencies,
            "cuda_runtime": "12.6",
            "driver": "617.42",
            "existing_environment_reused": True,
            "framework_or_driver_installations": False,
            "dlib_cuda": False,
            "opencv_cuda_devices": 0,
        },
    )
    licenses = ROOT / "model_cards/licenses"
    licenses.mkdir(exist_ok=True)
    (licenses / "YUNET_LICENSE").write_bytes((ROOT / ".local/yunet-LICENSE").read_bytes())
    (licenses / "MINIFAS_LICENSE").write_bytes(
        (ROOT / "src/neuroproctor_face/third_party/MINIFAS_LICENSE").read_bytes()
    )

    common = "Client date: 2026-10-30. Hardware: ASUS TUF Gaming F15 FX506LI, i5-10300H (4C/8T), ~32 GiB RAM, GTX 1650 Ti 4 GiB, driver 617.42, torch 2.9.1+cu126. Artifacts/hashes: [manifest](../model_cards/artifacts.json). No training or application promotion was performed."
    detector_rows = "\n".join(
        f"| {name} | {v['actual_device']} | {v['latency']['p50_ms']:.3f} | {v['latency']['p95_ms']:.3f} | {v['latency']['fps_inverse_mean']:.2f} | {v['startup_ms']:.2f} | {v['peak_torch_allocated_bytes']:,} |"
        for name, v in modes.items()
    )
    count_metrics = modes["script_cuda"]["face_count_classification_only"]
    resources = measured["resources"]
    perturb_rows = "\n".join(
        f"| {name} | {r['face']['count']} | {r['face']['quality']} | {r['eye_direction']['direction']} |"
        for name, r in perturbations["cases"].items()
    )

    reports = {}
    reports["HARDWARE_GPU_PREFLIGHT"] = f"""
# Hardware and GPU preflight

{common}

Windows 11 build 26300; Python 3.12.14 in the existing isolated staging runtime. Total system RAM is {hardware["ram_bytes"]:,} bytes. NVIDIA reports 4096 MiB dedicated VRAM; torch reports {hardware["gpu_total_bytes"]:,} usable device bytes. At initial preflight 3935 MiB was free and utilization was 0%; before the final bounded run 3926 MiB was free and utilization was 0%. The existing CUDA 12.6 PyTorch executed real tensor/model operations successfully on driver 617.42. A standalone CUDA toolkit is not required by this measured wheel runtime.

Initial free storage: C: {hardware["disk_free_bytes"]["C:/"] / 1024**3:.2f} GiB, D: {hardware["disk_free_bytes"]["D:/"] / 1024**3:.2f} GiB. Exact observations are in [hardware-preflight.json](hardware-preflight.json). Existing API and model environments were inspected without modification; the API environment was used only for its Ruff tool. No framework, GPU driver or production dependency was installed.

dlib CUDA is false and OpenCV reports zero CUDA devices. Landmark prediction, geometric pose and pupil operations are CPU tasks. YuNet's exact pinned graph executes with torch on CUDA, with independently checked OpenCV numerical parity. PAD also executed on CUDA; neither a class name nor successful import is used as acceleration evidence.

Each benchmark is batch one, uses two CPU/OpenCV threads, checks at least 512 MiB free VRAM, limits torch allocation to 25% of this device and has a three-minute internal time cap. Startup and inference OOM use verified CPU reconstruction. The preflight did not detect another GPU job; no other process, service or application was stopped. No substantial training run was started.

Final benchmark resource samples: peak process RSS {resources["process_peak_sampled_rss_bytes"]:,} bytes; peak whole-device NVML used memory {resources["whole_device_peak_sampled_used_bytes"]:,} bytes; peak device utilization {resources["whole_device_peak_sampled_gpu_percent"]}%. This is sampled process RAM and whole-device memory, not exclusive model VRAM. Post-run GPU utilization returned to 0%. Old ThinkPad hardware assumptions are not used.
"""
    reports["FACE_MODEL_RESEARCH"] = f"""
# Face model research and selection

{common}

| Capability | Candidate and source | Decision from actual evidence |
| --- | --- | --- |
| Face detection | [YuNet](https://github.com/opencv/opencv_zoo/tree/{cv_revision}/models/face_detection_yunet) | Official 232,589-byte MIT model; exact pinned weights run on OpenCV CPU and torch CPU/CUDA; selected diagnostic candidate. |
| Detection baseline | Existing dlib HOG | Actual measured CPU baseline; decision margin is not a probability. |
| Face/landmark alternative | [MediaPipe Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker/python) | Dense learned landmark alternative; package/model absent here. No claim about this machine's CUDA support, latency or relative accuracy. |
| Lightweight learned detection/verification | [InsightFace SCRFD/RetinaFace/ArcFace families](https://github.com/deepinsight/insightface) | Research/training weight rights and deployment access need model-specific review. Not downloaded or benchmarked; not ranked below YuNet on unmeasured accuracy. |
| Landmark baseline | [dlib 68-point predictor](https://github.com/davisking/dlib-models) | Existing verified 99,693,937-byte file reused; CPU inference works. Training-data terms remain a deployment blocker. |
| Learned gaze candidate | [ptgaze implementation](https://github.com/hysts/pytorch_mpiigaze_demo) | Supports pretrained gaze approaches and camera normalization. Not installed/acquired; weights, calibration conventions and training overlap require review. Repository support does not prove Windows speed or independent accuracy. |
| Verification | [OpenCV SFace](https://github.com/opencv/opencv_zoo/tree/{cv_revision}/models/face_recognition_sface) | Official Apache-2.0 candidate. Bounded acquisition timed out; no real embedding test or model ranking. |
| PAD | [MiniFASNetV2](https://github.com/minivision-ai/Silent-Face-Anti-Spoofing/tree/{pad_revision}) | Exact official Apache-2.0 checkpoint executes CPU/CUDA. Attack detection remains unqualified. |

The selected YuNet executor implements only the hash-pinned 106-node graph's eight operator kinds, with embedded numeric tensors. It does not install an ONNX framework or load arbitrary models. FP32 parity and latency are measured, not inherited from published WIDER results. An optional ONNX parser-wheel fetch stalled and was abandoned; no parser wheel was installed. Stronger model selection requires representative independent data, not comparisons of publisher headline scores.

The pinned [Sania repository](https://github.com/Sania-hasann/Cheating-Surveillance-System) was reviewed locally. Hardcoded 640x480 intrinsics, shared calibration/history, optimistic missing-face defaults and brittle eye-threshold geometry were replaced with independently written adapters. Original code, predictor and videos are preserved. No phone model was inspected for this task. Scope retains verification/PAD through existing Sprint 13/14 foundations, whose private runtime/reference ports are currently metadata-only.

Dataset access findings are in [dataset-sources.json](../evaluation/dataset-sources.json). EYEDIAP's official linked Zenodo record is restricted; OULU-NPU has an institutional EULA procedure. Columbia and BIWI did not yield an admitted local subset. No inaccessible candidate is counted as evaluated. No reliable independent training data is admitted, so training is not justified.
"""
    reports["FACE_DETECTION_EVALUATION"] = f"""
# Face detection evaluation

{common}

Selected YuNet 2023mar FP32 SHA-256 `{yunet_sha}`, pinned Zoo revision `{cv_revision}`. GPU preprocessing is BGR letterbox 320x320, float 0..255; inverse mapping returns original pixel coordinates. Score threshold 0.7 and NMS 0.3 are fixed diagnostic settings, not calibrated operating points.

The visually reviewed local demo manifest has 11 frames: two no-face and nine one-face; zero independently reviewed multi-face frames. One no-face prediction had been seen before review and is marked in the manifest. All six tested configurations returned the expected face counts. Count-only confusion matrix (truth rows/prediction columns; NO_FACE, ONE_FACE, MULTIPLE_FACES): `{count_metrics["confusion_matrix"]}`. Supported count-class P/R/F1 are 1.0 in this tiny reused sample; multi-face support is zero and its metric is null. **These are not face-box detection precision/recall/F1/AP and do not meet independent acceptance.** No IoU ground-truth boxes or independent face test set exists.

Actual integration cases also execute blank/no-face, one face, and a synthetic two-face composite. The two-face composite duplicates one crop and does not demonstrate independent multi-person robustness. Invalid frames, unavailable model files and hash mismatch are tested. A controlled eight-case perturbation run evaluates resolution, darkness, blur and eye occlusion as functional diagnostics only; see [video report](VIDEO_VALIDATION_REPORT.md).

FP32 CUDA vs OpenCV maximum box difference is {modes["script_cuda"]["max_box_difference_from_opencv_pixels"]:.8f} pixels and score difference {modes["script_cuda"]["max_score_difference_from_opencv"]:.10f} on the selected frames. Final detector P50/P95 {modes["script_cuda"]["latency"]["p50_ms"]:.3f}/{modes["script_cuda"]["latency"]["p95_ms"]:.3f} ms, inverse-mean {modes["script_cuda"]["latency"]["fps_inverse_mean"]:.2f} FPS. Actual device CUDA; zero fallback. Peak torch allocation {modes["script_cuda"]["peak_torch_allocated_bytes"]:,} bytes, excluding CUDA context/other allocations.

Small/side-facing/partially obscured/dark faces across independent subjects remain unqualified. A valid no-face detection is count zero; runtime failure is null count, never an observed absence. No body/person conclusion is inferred. Status: FUNCTIONAL_TEST_PASSED; CUDA execution optimized for this candidate; independent EVALUATION_INCOMPLETE; PRODUCTION_NOT_ACCEPTED.
"""
    reports["FACIAL_LANDMARK_EVALUATION"] = f"""
# Facial landmark evaluation

{common}

Existing dlib 68 predictor SHA-256 `{landmark_sha}` loads with dlib 20.0.1. It remains at its original staging path and is not duplicated in the wheel. The predictor is CPU-only in this environment. One face detector result is reused by one predictor pass; head pose and pupils reuse the same original-pixel coordinates. No redetection per downstream core module occurs.

Actual model tests check shape (68,2), finite values and original-frame bounds. Missing/multiple faces bypass prediction; unavailable/invalid landmarks clear downstream pose and eye histories. There are {head["landmark_frames"]} and {gaze["landmark_frames"]} successful landmark frames in the two 70-frame samples. These counts indicate available outputs, not landmark accuracy. Conventional groups are available: jaw 0..16, brows 17..26, nose 27..35, eyes 36..47, mouth 48..67.

Head clip landmark P50/P95 {head["module_latency"]["landmarks"]["p50_ms"]:.3f}/{head["module_latency"]["landmarks"]["p95_ms"]:.3f} ms; gaze clip {gaze["module_latency"]["landmarks"]["p50_ms"]:.3f}/{gaze["module_latency"]["landmarks"]["p95_ms"]:.3f} ms. Actual one-time predictor startup is {measured["landmark_startup_ms"]:.2f} ms. No separate exclusive landmark RAM/VRAM figure is available; dlib uses CPU, and whole-process resources are reported in the benchmark.

No independently annotated landmark coordinates were acquired; normalized landmark error, occlusion accuracy and contour quality are unmeasured. Visual presence/format checks do not certify anatomical precision. MediaPipe was researched but not run; there is no evidence to replace this existing baseline or claim it is more accurate. Predictor training-data rights and extreme-pose/glasses/occlusion weaknesses remain. Status: FUNCTIONAL_TEST_PASSED, EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED; no training.
"""
    reports["HEAD_POSE_EVALUATION"] = f"""
# Head pose evaluation

{common}

Independent geometric adapter, OpenCV solvePnP, six dlib correspondences (nose, chin, eye corners, mouth corners) and a generic 3D reference. Uses actual frame dimensions and approximate focal length max(width,height). The helper accepts known camera intrinsics/distortion, but the unified pipeline currently uses the approximate default. Camera axes: x right, y down, z forward, following [OpenCV PnP conventions](https://docs.opencv.org/4.13.0/d5/d1f/calib3d_solvePnP.html). Output angles are pitch/yaw/roll; LEFT/RIGHT are image-axis labels.

Per-scope neutral calibration explicitly requests five stable valid samples (maximum angle standard deviation 3 degrees). Five-frame smoothing; yaw 20, pitch 15, roll 20 degree thresholds. Degenerate landmarks, bad reprojection, unstable calibration, missing/multiple faces or expired state abstain or clear calibration. Thresholds are not evidence of 80% F1. Calibration state cannot cross tenant/attempt/session/generation.

Twenty-one analytic projection tests cover forward, left, right, up, down and both tilt signs across 320x240, 640x480 and 1280x720. They recover supplied geometric angles within 0.01 degree. This is synthetic coordinate/sign correctness with the same generic geometry, not human pose accuracy or an independent benchmark. Missing/invalid/unstable calibration and state isolation are separately exercised.

Final head-video distribution: `{head["head_direction_distribution"]}`; gaze-video distribution: `{gaze["head_direction_distribution"]}`. Both sessions end calibrated after one explicit offline request, not an inferred ground-truth neutral label. Head known-to-known transitions decrease from {head["head_stability"]["raw_direction"]["known_to_known_transitions"]} raw to {head["head_stability"]["direction"]["known_to_known_transitions"]} smoothed. This stability measure cannot establish correct direction and may include smoothing lag. v1's gaze clip remained UNKNOWN because its calibration request preceded a visible face; v2 corrects only the offline trigger timing.

Head computation P50/P95 is {head["module_latency"]["head_pose"]["p50_ms"]:.3f}/{head["module_latency"]["head_pose"]["p95_ms"]:.3f} ms on the head clip and {gaze["module_latency"]["head_pose"]["p50_ms"]:.3f}/{gaze["module_latency"]["head_pose"]["p95_ms"]:.3f} on gaze, CPU only. Human directional precision/recall/F1/confusion matrix, mean angle error, neutral stability across subjects and lighting are **unmeasured**. EYEDIAP/BIWI were not acquired. Status: FUNCTIONAL_TEST_PASSED, EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED. No fine-tuning; label/data acquisition must precede it.
"""
    reports["EYE_PUPIL_EVALUATION"] = f"""
# Eye and pupil approximation evaluation

{common}

The CPU heuristic masks each eye independently, rejects closed/tiny/invalid crops, requires adequate contrast and exactly one plausible dark connected component, uses eye-local rotated axes and requires binocular consistency. Absolute pitch/yaw over 35 degrees abstains. Valid estimates use per-scope five-frame smoothing; unavailable landmarks, a missing face, gap or failed pupil immediately clears the relevant history. Confidence is null. This is approximate image-direction estimation, not calibrated screen gaze or a learned gaze model.

Fifteen generated-eye tests cover center/left/right/up/down at 0 and +/-25-degree eye roll. Negative tests cover closed-eye/blink-like geometry, flat low contrast, conflicting binocular positions, out-of-frame/tiny crops and large head rotation. These are labeled synthetic geometry/software tests, not independently representative eye accuracy. Eight actual-frame perturbations additionally check darkness, eye-band occlusion and multiple resolutions. Artificial eye occlusion is not a real glasses test.

The head and gaze clips produce `{head["eye_direction_distribution"]}` and `{gaze["eye_direction_distribution"]}` respectively. UNKNOWN coverage is {(head["eye_direction_distribution"].get("UNKNOWN", 0) + gaze["eye_direction_distribution"].get("UNKNOWN", 0)) / 140:.1%} across the 140 samples. Gaze known-to-known transitions change from {gaze["eye_stability"]["raw_direction"]["known_to_known_transitions"]} raw to {gaze["eye_stability"]["direction"]["known_to_known_transitions"]} smoothed; this is not a correctness improvement claim. CPU P50/P95: {head["module_latency"]["eyes"]["p50_ms"]:.3f}/{head["module_latency"]["eyes"]["p95_ms"]:.3f} ms head clip, {gaze["module_latency"]["eyes"]["p50_ms"]:.3f}/{gaze["module_latency"]["eyes"]["p95_ms"]:.3f} ms gaze clip.

Independent per-class precision/recall/F1, directional accuracy and confusion matrices are absent. Real glasses, glints, natural blink timing, distance variation and partial occlusion across people are not validated. [MediaPipe](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker/python) and [pretrained gaze alternatives](https://github.com/hysts/pytorch_mpiigaze_demo) were researched but not installed; no comparative quality or GPU claim is made. EYEDIAP is restricted and Columbia's official parsed download section exposes no dataset link. Keep eye-dependent alerts off. Status: FUNCTIONAL_TEST_PASSED, EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED; stronger learned replacement is a candidate, not a measured necessity or completed training run.
"""
    reports["FACE_VERIFICATION_EVALUATION"] = f"""
# Face verification evaluation

{common}

Face verification remains in approved Sprint 13 scope. Actual owning ReferencePort and RuntimePort contracts explicitly expose metadata-only references/receipts, not authorized reference images or embeddings. The isolated adapter does not reinterpret these objects or introduce a second enrollment/authentication service.

Candidate [OpenCV SFace 2021dec](https://github.com/opencv/opencv_zoo/tree/{cv_revision}/models/face_recognition_sface), expected SHA-256 `{sface_sha}`, 38,696,353 bytes, Apache-2.0 per publisher. The bounded official fetch exceeded its 120-second cap; no valid local SFace artifact exists and no real embedding inference occurred. Transferred bytes on the failed attempt were not persisted and are unknown. No successful GPU/CPU latency, memory, export or pretrained verification accuracy is claimed.

`SFaceEmbedding` implements a checksum-first OpenCV loader, one-face detection, five-point alignment to 112x112 and embedding extraction, but the real-weight path is unexecuted. `FaceVerification` checks owning scope before reference access and after processing, validates transient arrays, normalizes embeddings and returns similarity only with null threshold/decision. It clears its own temporary embedding copies; input images and backend internal buffers remain caller/backend responsibilities. It never performs open-set identification.

Five verification unit cases use explicit fake embedding backends to test genuine-like/impostor-like separation, invalid vectors, missing model and authorization behavior. Their software results are not genuine/impostor model evidence. No model threshold has been calibrated. TAR, FAR, FRR, EER, pose/lighting robustness and subject-disjoint holdout results are **unmeasured**. The utility calculates threshold-specific TAR/FAR/FRR when supplied valid labeled scores; EER estimation/calibration is not implemented.

Default status MODEL_NOT_CONFIGURED / application disabled. Required next work: valid artifact acquisition, independently authorized enrollment reference port, quality validation, rights-reviewed genuine/impostor pairs, development-only threshold selection and separate holdout security acceptance. No training or biometric decision is justified now. Functional adapter tests passed; pretrained verification EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED.
"""
    reports["ANTI_SPOOFING_EVALUATION"] = f"""
# Presentation attack detection evaluation

{common}

PAD remains in approved Sprint 14 scope. Selected offline research checkpoint: MiniFASNetV2 `2.7_80x80_MiniFASNetV2.pth`, pinned revision `{pad_revision}`, SHA-256 `{pad_sha}`, 1,849,453 bytes. [Official source](https://github.com/minivision-ai/Silent-Face-Anti-Spoofing/tree/{pad_revision}), Apache-2.0; unmodified architecture and full license are retained. Exact Git blob, file size and SHA are checked before restricted `torch.load(weights_only=True)`, then strict state-dict loading. No arbitrary checkpoint or executable model code is fetched at runtime.

Preprocessing matches the inspected source: BGR, crop scale 2.7 with boundary shifts, 80x80, float 0..255 **without dividing by 255**, three logits/softmax, publisher class 1 bona-fide. Output is raw `1 - score[class1]`, not a calibrated attack probability or liveness verdict. Invalid/tiny crops reject. CUDA unavailable/OOM has CPU fallback; optional pipeline failure preserves core face analysis.

Real checkpoint inference passed on CPU and CUDA. Ten timed calls/device after two warmups: CPU P50/P95 {pad["cpu"]["latency"]["p50_ms"]:.3f}/{pad["cpu"]["latency"]["p95_ms"]:.3f} ms, {pad["cpu"]["latency"]["fps_inverse_mean"]:.2f} FPS; CUDA {pad["cuda"]["latency"]["p50_ms"]:.3f}/{pad["cuda"]["latency"]["p95_ms"]:.3f} ms, {pad["cuda"]["latency"]["fps_inverse_mean"]:.2f} FPS. CPU remains the conservative batch-one recommendation: v1 was faster on CPU and v2 is effectively tied. GPU compatibility is measured, not automatic speed superiority.

One screen-demo crop gives raw score {pad["cpu"]["output"]["raw_non_bona_fide_score"]:.6f} on CPU and {pad["cuda"]["output"]["raw_non_bona_fide_score"]:.6f} on GPU. This is not a labeled physical replay trial. No genuine/print/phone-display/monitor-display/replay protocol has been executed, so tested attack types is empty and APCER/BPCER/ACER/calibration/cross-device generalization are null. No mask/3D/deepfake capability is inferred from the checkpoint name.

[OULU-NPU](https://sites.google.com/site/oulunpudatabase/welcome) offers subject-disjoint print/replay protocols but requires institutional EULA processing. No request or email was sent. No dataset was substituted with upstream predictions. PAD is disabled by default and returns UNQUALIFIED in explicit offline diagnostics, with decision null. Status: FUNCTIONAL_TEST_PASSED, EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED. No training or threshold selection.
"""
    reports["GPU_PERFORMANCE_BENCHMARK"] = f"""
# GPU and CPU performance benchmark

{common}

Source: [final v2 JSON](evaluation-v2.json); [earlier v1](evaluation-v1.json) is preserved. Single laptop, batch one, two CPU/OpenCV threads, 11 selected 1024x656 source frames, 320x320 detector input, fixed score/NMS. Two warmups per detector are excluded. Latency includes resize/color conversion, device transfer, inference, output transfer and decoding/NMS. GPU output `.cpu()` synchronizes work. OpenCV's forward stage includes its internal NMS; PyTorch's decoding/NMS is in Python postprocessing, so stage times have different boundaries.

| Detector/backend | Actual device | P50 ms | P95 ms | 1000 / mean ms FPS | Startup ms | Peak process torch CUDA bytes |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
{detector_rows}

GPU FP32 TorchScript improves inverse-mean detector throughput by {modes["script_cuda"]["latency"]["fps_inverse_mean"] / modes["opencv_cpu"]["latency"]["fps_inverse_mean"]:.2f}x over OpenCV CPU in v2; v1 improvement was {earlier["models"]["script_cuda"]["latency"]["fps_inverse_mean"] / earlier["models"]["opencv_cpu"]["latency"]["fps_inverse_mean"]:.2f}x. Absolute rates vary materially between runs and are not a service SLA. v1 FP32 GPU/CPU rates were {earlier["models"]["script_cuda"]["latency"]["fps_inverse_mean"]:.2f}/{earlier["models"]["opencv_cpu"]["latency"]["fps_inverse_mean"]:.2f} FPS. Every v2 CUDA mode and video reports actual CUDA with zero fallback. FP16 is slower and moves boxes up to {modes["script_cuda_fp16"]["max_box_difference_from_opencv_pixels"]:.3f} pixels; retain FP32. FP32 maximum OpenCV box difference is <0.00005 pixels on these samples. This is numerical parity, not independent accuracy parity across a representative set.

FP32 CUDA stage P50: preprocessing {modes["script_cuda"]["stage_latency"]["preprocessing"]["p50_ms"]:.3f} ms; inference plus transfers {modes["script_cuda"]["stage_latency"]["inference_and_device_transfer"]["p50_ms"]:.3f}; Python postprocessing {modes["script_cuda"]["stage_latency"]["python_postprocessing"]["p50_ms"]:.3f}. Startup omits the first actual model invocation; the video path includes its first cold/JIT invocation. Do not combine warm detector latency with cold video timing without this distinction.

Combined face/landmarks/head/eye pipeline, 70 sampled frames per clip: head P50/P95 {head["module_latency"]["combined"]["p50_ms"]:.3f}/{head["module_latency"]["combined"]["p95_ms"]:.3f} ms, inverse-mean {head["module_latency"]["combined"]["fps_inverse_mean"]:.2f} FPS; gaze {gaze["module_latency"]["combined"]["p50_ms"]:.3f}/{gaze["module_latency"]["combined"]["p95_ms"]:.3f} ms, {gaze["module_latency"]["combined"]["fps_inverse_mean"]:.2f} FPS. File seek/decode/JSON overhead is outside these timings. Whole per-clip processing wall time gives only {70 / head["wall_seconds"]:.2f} and {70 / gaze["wall_seconds"]:.2f} sampled frames/sec including repeated file seeks. These are prerecorded samples, not paced full-frame live streams or multi-student capacity tests.

Landmark, pose, eye and actual PAD timings are in their module reports. Face embedding latency is unmeasured because its weights are absent. Whole benchmark wall time {measured["elapsed_seconds"]:.2f} sec; process CPU usage {measured["process_cpu_percent_of_one_core"]:.1f}% of one logical CPU (~{measured["process_cpu_percent_of_one_core"] / 8:.1f}% of eight logical CPUs). Peak sampled process RSS {resources["process_peak_sampled_rss_bytes"]:,} bytes; whole-device NVML used memory {resources["whole_device_peak_sampled_used_bytes"]:,} bytes and GPU utilization {resources["whole_device_peak_sampled_gpu_percent"]}%, sampled every 100 ms. Torch's allocation counter excludes context/reserved/other-library memory. The HOG row's residual CUDA bytes belong to the process from previous modes; HOG itself is CPU-only.

RSS after head/gaze video: {head["process_rss_after_video_bytes"]:,}/{gaze["process_rss_after_video_bytes"]:,} bytes. Model loading/JIT/caches affect first/last/peak readings; this short sequential run cannot establish long-duration leak freedom. Session/model cleanup and bounded capacity have automated tests. No 30-stream, TensorRT, ONNX Runtime CUDA, deployment throughput or long soak result is claimed. No driver/framework changes or training.
"""
    reports["VIDEO_VALIDATION_REPORT"] = f"""
# Video and controlled-perturbation validation

{common}

Only the existing Sania `headpose-detection.mp4` and `gaze-detection.mp4` were used. Hashes and sizes are in [evaluation-v2.json](evaluation-v2.json). They are 1024x656 screen recordings with one apparent subject and existing model overlays; overlays were never labels. Original terminal head frame 487 failed decode in the initial extraction. v2 samples frame indices 32..446, step six, and all requested 70+70 frames decode. Excluding the known failed terminal frame is explicit; no claim of full-file integrity is made.

At each source's own FPS, media timestamps are preserved. This is sparse prerecorded processing with repeated seeks and no real-time pacing. Separate session scopes have separate calibration/smoothing/timers. Image count review preceded these video runs. Two absent-face and nine one-face selected images have manually reviewed count-only labels; no head/eye/angle/identity/PAD truth exists. Upstream media cannot establish independent acceptance or security accuracy.

Head clip: {head["landmark_frames"]}/70 landmark frames, head distribution `{head["head_direction_distribution"]}`, eye distribution `{head["eye_direction_distribution"]}`. Gaze clip: {gaze["landmark_frames"]}/70, head `{gaze["head_direction_distribution"]}`, eye `{gaze["eye_direction_distribution"]}`. Head known-to-known changes reduce from {head["head_stability"]["raw_direction"]["known_to_known_transitions"]} raw to {head["head_stability"]["direction"]["known_to_known_transitions"]} smoothed; gaze-eye from {gaze["eye_stability"]["raw_direction"]["known_to_known_transitions"]} to {gaze["eye_stability"]["direction"]["known_to_known_transitions"]}. Unknowns remain in coverage reporting. Lower changes can mean lag and do not establish accuracy.

Both v2 clips finish explicitly calibrated. v1 gaze calibration was canceled by early no-face samples, correctly remaining UNKNOWN. The revised offline trigger begins at frame >=97, not a human-certified neutral pose. Camera-facing calibration still requires an authorized neutral action in any future real integration. Metadata-only results, interval START/END events and timings are preserved in `video-v2-0.json` and `video-v2-1.json`; no crops or embeddings are exported.

Eight additional controlled cases from head frame 97 executed successfully. They are transformations of reused media, not eight independent people or representative video tests. Every uncalibrated head result is UNKNOWN; darkness, artificial eye occlusion and the flat no-face frame keep eye UNKNOWN.

| Transformation | Detected face count | Quality | Eye direction |
| --- | ---: | --- | --- |
{perturb_rows}

Actual glasses, labeled natural blinks, cross-person lighting, physical print/replay attacks, multiple people in natural video and independent pose/gaze labels remain untested. Synthetic eye masking is not glasses validation. [controlled-perturbations.json](controlled-perturbations.json) and [video metrics](evaluation-v2.json) make these limits explicit. No live student, webcam or audio capture occurred. Status: functional diagnostic video execution passed; independent video accuracy EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED.
"""
    reports["MODEL_COMPARISON"] = (
        f"""
# Model comparison and retained choices

{common}

Actual face comparison uses identical 11 source frames, fixed 320 input and final measured timings:

| Configuration | P50 ms | P95 ms | Inverse-mean FPS | Qualification |
| --- | ---: | ---: | ---: | --- |
"""
        + "\n".join(
            f"| {name} | {v['latency']['p50_ms']:.3f} | {v['latency']['p95_ms']:.3f} | {v['latency']['fps_inverse_mean']:.2f} | Incomplete |"
            for name, v in modes.items()
        )
        + f"""

Retain FP32 CUDA TorchScript for diagnostic detector throughput with verified CPU fallback. Reject FP16 as the default here because it is slower and exhibits larger box differences; its lower allocation alone is insufficient evidence. All face-count matches concern one reused subject and no reviewed multi-face support, so no accuracy winner is selected. Retain dlib 68 as the verified available landmark baseline; MediaPipe was researched, not compared experimentally.

Pose uses calibrated geometric deltas and pupil direction remains a conservative CPU heuristic. There is no evaluated learned-gaze replacement, independent angle benchmark or screen-gaze model. Do not describe these as GPU-trained models. PAD CPU/CUDA final inverse-mean rates are {pad["cpu"]["latency"]["fps_inverse_mean"]:.2f}/{pad["cuda"]["latency"]["fps_inverse_mean"]:.2f} FPS, effectively tied; prior CPU advantage and zero GPU need favor CPU for optional batch-one PAD diagnostics. Neither PAD backend is security-qualified.

SFace is a researched, unacquired candidate, not a verified model. InsightFace/SCRFD/RetinaFace/ArcFace, MediaPipe and ptgaze alternatives remain research candidates with model-specific dependency/rights/calibration work. Publisher headline scores are not local evaluation results. No training/fine-tuning was performed because reliable independent training/development data was not admitted. Existing phone/person training and models were untouched.
"""
    )
    exported = measured["exports"][0]
    reports["MODEL_EXPORT_MANIFEST"] = f"""
# Model export and package manifest

{common}

The native YuNet ONNX is retained intact at `.local/yunet.onnx`, SHA `{yunet_sha}`. The CUDA adapter reconstructs only that exact graph. FP32 CUDA TorchScript export `{exported["path"]}` is {exported["bytes"]:,} bytes, SHA `{exported["sha256"]}`. It accepts fixed 1x3x320x320 BGR float32 0..255 and returns the original cls/obj/bbox/kps heads at strides 8,16,32. Wrapper preprocessing/decoding/NMS are Python code in detection.py, not embedded in this export.

The file was saved, independently reloaded with torch.jit.load on CUDA and compared to the in-memory graph on a seeded input: maximum absolute output error {exported["max_reload_error"]}. FP32 decoded boxes additionally match OpenCV within 0.00005 pixels over nine detected face frames. This validates measured numerical equivalence, not independent accuracy. CPU portability of this frozen CUDA export is **not tested**; CPU fallback reconstructs from native ONNX instead of transferring frozen CUDA constants. Regenerate the export on a different GPU/runtime. v1 export remains separately preserved at `.local/yunet-cuda-fp32.pt`; v2 has a unique path and does not overwrite it.

Original dlib `.dat` and PAD `.pth` checkpoints remain unmodified with exact hashes in [artifacts.json](../model_cards/artifacts.json). No landmark ONNX, head-pose neural export, gaze neural export, PAD ONNX/TensorRT export or SFace artifact is claimed. Geometry/pupil modules are source algorithms with source checksums, not invented trained weights. FP16 was investigated but not selected or packaged as a promoted model.

The source wheel `.local/package/neuroproctor_face_pipeline-0.1.0-py3-none-any.whl` was built using existing setuptools with no index/dependency installation. A clean temporary wheel extraction imported the package and model classes without the source tree. The MiniFASNet Apache license is included. No model binary, dataset, image, video or embedding is included. Exact wheel hash/size/import result: [package-build.json](package-build.json). Dependencies and model cards accompany it; absent framework/platform dependencies must be provisioned by the integration owner in a separate environment.

Model and media paths remain ignored. The source checksum manifest covers owned deliverable text without self-hashing. No staged commit or remote upload was performed. Deployment remains disabled pending independent acceptance, rights and owning integration changes.
"""
    reports["FACIAL_PIPELINE_TEST_RESULTS"] = f"""
# Facial pipeline automated test results

{common}

Final scoped pytest run: **83 passed in 5.72 seconds**, no failures/skips. Preserved output [core-tests-final.log](core-tests-final.log), JUnit [core-tests-final.xml](core-tests-final.xml). Earlier 61- and 75-case results remain as history, not additional independent sample counts. The final run covers 73 unit cases and 10 real-model/backend integration cases. Ruff lint/format checks passed. Only owned code was changed; no broad repeated shared-app suite was run.

| Area | Executed evidence | Limit |
| --- | --- | --- |
| Detection | Real YuNet CPU/eager CUDA/compiled CUDA vs OpenCV; blank/one-face/synthetic two-face; invalid frames; wrong hashes | Not independent IoU accuracy; no real crowd benchmark |
| Landmarks | Actual dlib model returns 68 finite in-frame points; missing/multiple bypass; history reset on landmark loss | No human landmark-error labels |
| Pose | 21 analytic angle/direction projections, three resolutions; unstable/uncalibrated/invalid tests | Same synthetic geometry; not human directional F1 |
| Pupils | 15 generated eye directions/roll cases, six failure modes | No real glasses or labeled eye-gaze benchmark |
| State/security | Scope authorization before/after inference; tenant isolation; threads/capacity, expiry, cleanup, replay, sampling, timers | Model execution serialized; no 30-stream claim |
| Verification | Five explicit fake-backend cases incl. similarity/no-decision and unauthorized reference access | SFace absent; no real genuine/impostor accuracy |
| PAD | Real checkpoint CPU/CUDA execution, invalid crop, optional failure isolation | No bona-fide/attack protocol; security metrics absent |
| GPU failures | Injected CUDA OOM at startup and inference reconstructs a real CPU model | No destructive hardware exhaustion test |
| Existing contract | Real FrameObservation validates honest NOT_ANALYZED mapping | Positive pose publication blocked by current confidence/schema mismatch |
| Data preparation | Rights/labels gate before image read, hash/image checks, grouped/duplicate/near-duplicate leakage and path escape tests | Synthetic fixtures; no dataset or legal/model acceptance |

Additional executed script: eight actual-frame controlled transformations, passed conservative no-calibration/darkness/occlusion assertions. Separate final benchmark: six detector modes x11 face-count frames, two x70 sampled video frames, 12 PAD calls/device (two excluded warmups). None of these is an independent accuracy acceptance set. Real glasses, natural blink labels, physical print/replay, real SFace pairs, side/occlusion/lighting performance across independent people remain unexecuted and are not marked PASS.

The wheel was built without dependencies and imports from its extracted directory; [package evidence](package-build.json). Protected-file integrity check: 86 hashes unchanged, [ownership-check.json](ownership-check.json). No Git write operations or owner service restarts. No face training performed. Functional tests pass, independent model validation is incomplete, production acceptance false.
"""
    reports["FACIAL_PIPELINE_INTEGRATION_HANDOFF"] = f"""
# Facial pipeline integration contract findings

{common}

Canonical, complete instructions: [CODEX_FACE_PIPELINE_HANDOFF.md](../handover/CODEX_FACE_PIPELINE_HANDOFF.md). The package is independently loadable and ready for an owner-reviewed **private diagnostic** integration. It is not enabled in the application and is not qualified for real examinations.

The actual existing `neuroproctor.modules.observations.contracts.FrameObservation` is imported lazily by compatibility.py and validated in an actual integration test. Because its `HeadPoseObservation.confidence` requires a numeric value, geometric output with null confidence cannot truthfully map to positive pose observations. Its schema also has no face-count/box or separate approximate-eye fields. The current adapter therefore returns NOT_ANALYZED, pose null, uncertainty 1.0 and head capability NOT_ANALYZED. person_count zero in this standalone unavailable envelope is not an observed absence; never overwrite the phone/person owner's observed result with it.

Only Antigravity should patch shared contracts/consumers, register accepted model hashes, merge independent capabilities, connect existing authorized RGB frames and handle retention. Exact proposed confidence change and field/mapping requirements are in the canonical handoff. No duplicate API, database, identity system, inference service or LiveKit connection is created. Face count never represents body/person count.

The package requires an injected current-authority callback and scopes state by institution/attempt/session/generation. It authorizes before/after inference, bounds sessions/sampling, rejects replay and resets calibration on loss/gaps. Authenticated model callers must also enforce existing consent/policy, lease ownership and publication checks. A UUID is not an authorization token. No permissive fallback or independent reference lookup exists.

Optional verification/PAD stay disabled. Verification's real owning reference/runtime ports are metadata-only; a reference-byte capability needs explicit owning work and cannot be bypassed. PAD scores remain unqualified; no presentation-attack observation is published. Default temporal observations are off. When enabled privately they carry UNVALIDATED_DIAGNOSTIC and HUMAN_REVIEW_ONLY, never discipline/severity.

Tests and commands are in the canonical handoff. Model/license/source/dependency manifests accompany the local wheel. Independent face/head/eye F1, verification security metrics, PAD attack metrics, source/data rights and long-duration/multi-stream capacity remain unresolved. Scope: FUNCTIONAL_TEST_PASSED and technical handoff complete; exam acceptance and positive backend integration are not complete.
"""
    reports["FINAL_CODEX_AI_STATUS"] = f"""
# Final Codex facial AI status

{common}

Working code, real local inference, GPU optimization, focused tests, video evidence, source wheel and owner integration handoff are delivered. Independent model qualification and application rollout are incomplete. This status does not mark unfinished ML acceptance as complete.

| Module | Functional status | Independent qualification | Application use |
| --- | --- | --- | --- |
| YuNet face detection | FUNCTIONAL_TEST_PASSED; measured FP32 CUDA optimization and export | EVALUATION_INCOMPLETE: no independent IoU-labeled holdout | Disabled / owner integration pending |
| dlib 68 landmarks | FUNCTIONAL_TEST_PASSED, CPU | EVALUATION_INCOMPLETE: no human coordinate ground truth; rights review | Disabled / owner integration pending |
| Geometric head pose | FUNCTIONAL_TEST_PASSED, calibration/state/synthetic geometry | EVALUATION_INCOMPLETE: independent directional F1 and angle error absent | Private diagnostic only |
| Eye/pupil approximation | FUNCTIONAL_TEST_PASSED, conservative UNKNOWN | EVALUATION_INCOMPLETE: no independent labels; high demo UNKNOWN coverage | Private diagnostic only |
| Face verification | Adapter software tests passed; real SFace acquisition blocked | EVALUATION_INCOMPLETE: TAR/FAR/FRR/EER unmeasured | Disabled / MODEL_NOT_CONFIGURED |
| MiniFASNetV2 PAD | MODEL_AVAILABLE; FUNCTIONAL_TEST_PASSED on CPU/CUDA | EVALUATION_INCOMPLETE: APCER/BPCER/ACER and attack protocols absent | Disabled / UNQUALIFIED offline only |

83 pytest cases pass, eight controlled perturbations pass, 140 video frames execute, all six detector modes match reviewed count labels on 11 reused frames. Final FP32 CUDA detector {modes["script_cuda"]["latency"]["fps_inverse_mean"]:.2f} FPS vs OpenCV CPU {modes["opencv_cpu"]["latency"]["fps_inverse_mean"]:.2f}; combined sampled core pipeline {head["module_latency"]["combined"]["fps_inverse_mean"]:.2f} / {gaze["module_latency"]["combined"]["fps_inverse_mean"]:.2f} inverse-mean FPS. Not 30-stream capacity or a live-service SLA. FP16 was slower and not selected. CPU remains reasonable for optional PAD batch one.

No independent face/head/eye F1>=0.80 claim is made. Count-only demo correctness, synthetic sign tests, publisher scores and numerical parity do not satisfy that gate. No model is EXPERIMENTAL_READY or PRODUCTION_ACCEPTED on accuracy/security evidence. PRODUCTION_NOT_ACCEPTED applies to every module. Model hashes, current hardware, timings, unknown coverage and limitations are recorded in the module reports and JSON evidence.

No training/fine-tuning ran. Pretrained inference is working for face/landmarks/PAD; pose/eye are deterministic algorithms. Qualified development/holdout data must be admitted before deciding whether training is warranted. Independent data preparation code is ready, but EYEDIAP/OULU access is restricted, Columbia's parsed official download section lacks a dataset link, and BIWI official page returned 403. SFace's bounded official download timed out. Source/media/predictor permissions remain explicit. No access request/email, large archive, framework/driver reinstall or cloud job occurred.

All implementation edits stay in ml-face-pipeline; 86 protected owner files match the baseline. Shared phone/person/tracking/LiveKit/backend/frontend/migrations and Git ownership are preserved. Precise owning integration changes are proposed, not silently applied. Next gates: rights-cleared independent data; subject/session/device-aware evaluation; threshold calibration for identity/PAD; shared schema/authorized reference work by Antigravity; then a separate controlled integration decision. [Canonical handoff](../handover/CODEX_FACE_PIPELINE_HANDOFF.md).
"""
    for name, value in reports.items():
        write(f"reports/{name}.md", value)
    assert len(reports) == 15
    cards = {
        "YUNET": f"""# YuNet 2023mar diagnostic model card

Official OpenCV Zoo revision `{cv_revision}`, SHA `{yunet_sha}`, MIT weights. Native model and exact-weight CUDA executor use BGR letterbox 320, float 0..255; score .7/NMS .3; outputs original pixel xyxy/5-keypoint coordinates and uncalibrated detection score. One pass is shared by core downstream modules. Face count is not person count.

Real CPU/eager CUDA/TorchScript CUDA inference and selected-frame numerical parity passed. FP32 CUDA v2 P50/P95 {modes["script_cuda"]["latency"]["p50_ms"]:.3f}/{modes["script_cuda"]["latency"]["p95_ms"]:.3f} ms; {modes["script_cuda"]["latency"]["fps_inverse_mean"]:.2f} inverse-mean FPS. FP16 was slower and not selected. Frozen export reload parity passed on CUDA; CPU uses native reconstruction. No neural training here.

Only 11 reused count-labeled frames and 140 unlabeled demo video frames are available. No IoU ground truth/AP/independent F1 or demographic/small/occlusion validation. Status FUNCTIONAL_TEST_PASSED, EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED. Follow the [evaluation](../reports/FACE_DETECTION_EVALUATION.md) and [manifest](artifacts.json).""",
        "DLIB_LANDMARKS": f"""# dlib 68 landmark diagnostic model card

Original predictor SHA `{landmark_sha}`, 99,693,937 bytes, dlib 20.0.1 CPU. Input is one detected face in original unmirrored RGB coordinates; returns 68 xy points or unavailable. Per-frame landmarks are reused by head/eyes, never cached across students. Predictor and media not redistributed; 300-W training-data restrictions/source rights need resolution.

Actual model loading/finite/shape/bounds tests and 124 valid sampled video outputs passed. CPU-only, no landmark GPU claim. No independent coordinate labels, normalized landmark error or anatomical accuracy measured; no alternative model benchmark. No retraining. FUNCTIONAL_TEST_PASSED, EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED. [Details](../reports/FACIAL_LANDMARK_EVALUATION.md).""",
        "HEAD_POSE": """# Geometric head pose diagnostic model card

Independently written OpenCV solvePnP adapter; no learned checkpoint. Generic 3D correspondence model, approximate actual-frame intrinsics, explicit per-scope five-stable-frame calibration, five-frame smoothing. Angles pitch/yaw/roll, null confidence. Image axes x right/y down; no screen-gaze or misconduct conclusion. Invalid/ambiguous input returns UNKNOWN.

21 analytic projection cases and failure/state tests passed; sampled demo stability and CPU latency recorded. The same synthetic projection geometry cannot establish human accuracy. Independent directional F1/confusion/angle error, camera calibration and representative variation are pending. No training. FUNCTIONAL_TEST_PASSED, EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED. [Details](../reports/HEAD_POSE_EVALUATION.md).""",
        "EYE_PUPIL": """# Eye/pupil heuristic diagnostic model card

Masked contrast/connected-component pupil approximation using independent left/right eye-local rotated coordinates, binocular agreement, quality/closed-eye/head-angle checks and per-scope five-frame smoothing. CPU only, no pretrained gaze neural network. LEFT/RIGHT/UP/DOWN/CENTER/UNKNOWN with null confidence. No precise screen-gaze claim.

15 generated direction/roll cases and negative/crop/quality tests passed. Real demos have high UNKNOWN coverage; glasses/glints/natural blinks and independent directional metrics are unvalidated. A valid software heuristic is not a qualified gaze classifier. Default eye-dependent application alerts remain off. No training. FUNCTIONAL_TEST_PASSED, EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED. [Details](../reports/EYE_PUPIL_EVALUATION.md).""",
        "SFACE_VERIFICATION": f"""# SFace verification candidate card

Expected official SFace 2021dec, Zoo `{cv_revision}`, 38,696,353 bytes, SHA `{sface_sha}`, Apache-2.0 per publisher. Artifact absent after bounded timeout. No real model inference/latency/export or genuine/impostor benchmark. OpenCV CPU loader/alignment code exists; verification utility tests use explicit fake embeddings.

Only authorized one-to-one reference/probe comparison is in scope, no unrestricted identification. Existing owner reference/runtime ports are metadata-only. Default MODEL_NOT_CONFIGURED; no calibrated threshold, match decision, TAR/FAR/FRR/EER or production permission. No training. EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED. [Details](../reports/FACE_VERIFICATION_EVALUATION.md).""",
        "MINIFAS_PAD": f"""# MiniFASNetV2 PAD research model card

Pinned publisher `{pad_revision}`, SHA `{pad_sha}`, 1,849,453 bytes, Apache-2.0, exact architecture source and license retained. Restricted weights-only loading. Crop scale 2.7, BGR 80x80, float 0..255 without /255; class 1 publisher bona-fide. Returns raw non-bona-fide score, never calibrated confidence or liveness/impersonation decision.

Actual CPU/CUDA execution passed; v2 CPU/CUDA P50 {pad["cpu"]["latency"]["p50_ms"]:.3f}/{pad["cuda"]["latency"]["p50_ms"]:.3f} ms. CPU recommended for batch-one diagnostics based on both runs. No bona-fide/print/display/replay ground truth was acquired, no tested attack types or APCER/BPCER/ACER. A crop from a screen demo is not a verified physical attack trial. No training. FUNCTIONAL_TEST_PASSED, EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED, application disabled. [Details](../reports/ANTI_SPOOFING_EVALUATION.md).""",
    }
    for name, content in cards.items():
        write(f"model_cards/{name}.md", content)
    write_json(
        "reports/qualification-status.json",
        {
            "client_date": "2026-10-30",
            "pytest_passed": 83,
            "controlled_perturbations_executed": 8,
            "sampled_video_frames": 140,
            "reviewed_demo_count_images": 11,
            "independent_acceptance_samples": 0,
            "training_performed": False,
            "functional_core_modules": ["face_detection", "landmarks", "head_pose", "eye_pupil"],
            "functional_optional_model": "MiniFASNetV2_OFFLINE_ONLY_UNQUALIFIED",
            "verification": "ARTIFACT_ABSENT_ADAPTER_TESTS_ONLY",
            "accuracy_status": "EVALUATION_INCOMPLETE",
            "production_status": "PRODUCTION_NOT_ACCEPTED",
            "shared_application_integrated": False,
            "all_application_feature_flags_changed": False,
            "owner_handoff": "handover/CODEX_FACE_PIPELINE_HANDOFF.md",
        },
    )
    print(
        json.dumps(
            {"reports": len(reports), "model_cards": len(cards), "production_accepted": False}
        )
    )


if __name__ == "__main__":
    main()
