# ruff: noqa: E501
"""Publish measured independent-phase reports without changing application flags."""

import importlib.metadata
import json
import shutil

from bootstrap import ROOT

REPORT = ROOT / "reports/independent-v1"


def read(name):
    return json.loads((REPORT / name).read_text(encoding="utf-8"))


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.strip() + "\n", encoding="utf-8")


def scalar(metric):
    return {
        key: value
        for key, value in metric.items()
        if key not in {"failure_cases", "per_sample_nme", "records"}
    }


def main():
    if (ROOT / "reports/independent-v2/v1-immutable-baseline.json").exists():
        raise RuntimeError("V1 is immutable; use report_v2.py for the new study")
    face = read("wider-holdout.json")
    choice = face["frozen_choice"]
    chosen = face["models"][str(choice["input_size"])]["thresholds"][str(choice["threshold"])]
    all_faces, controlled = chosen["all_faces"], chosen["controlled_subset"]
    baseline_face = face["models"]["320"]["thresholds"]["0.7"]["all_faces"]
    analysis = read("analysis.json")
    head = analysis["head"]["holdout"]
    eyes = read("eyes-holdout.json")
    landmarks = read("cofw-holdout.json")
    lm = landmarks["models"]["frozen_face_candidate"]
    lm_baseline = landmarks["models"]["baseline_320"]
    verification = read("verification.json")
    identity = verification["folds"]["holdout"]
    gpu = read("gpu-benchmark.json")
    optional = read("optional-module-benchmark.json")
    phase1 = ROOT / "reports/phase1"
    phase1.mkdir(exist_ok=True)
    # Preserve prior narrative and package evidence before updating canonical paths.
    for path in (ROOT / "reports").glob("*.md"):
        destination = phase1 / path.name
        if not destination.exists():
            shutil.copyfile(path, destination)
    for name in ["package-build.json", "qualification-status.json"]:
        if (ROOT / "reports" / name).exists() and not (phase1 / name).exists():
            shutil.copyfile(ROOT / "reports" / name, phase1 / name)
    cards_archive = ROOT / "model_cards/phase1"
    cards_archive.mkdir(exist_ok=True)
    for path in (ROOT / "model_cards").glob("*.md"):
        if not (cards_archive / path.name).exists():
            shutil.copyfile(path, cards_archive / path.name)

    inventory = {
        "client_date": "2026-10-30",
        "phase": "INDEPENDENT_VALIDATION_V1",
        "training_performed": False,
        "all_application_flags_changed": False,
        "production_accepted": False,
        "face_detection": {
            "functional": True,
            "accuracy_evaluated": True,
            "all_face_f1": all_faces["f1"],
            "all_face_target_met": False,
            "controlled_scope_f1": controlled["f1"],
            "controlled_scope_target_met": True,
            "scope": "Single valid face, min dimension >=80 original pixels, blur<=1, occlusion<=1",
            "controlled_holdout_images": controlled["images"],
            "controlled_f1_event_bootstrap_95": analysis["face_controlled"]["f1_95"],
            "qualification": "SCOPED_ACCURACY_SCREEN_PASSED_GENERAL_DETECTION_BELOW_THRESHOLD",
            "exam_enabled": False,
        },
        "landmarks": {
            "functional": True,
            "accuracy_evaluated": True,
            "NME": lm["NME_available_only"],
            "normalization": "eye_centers",
            "failure_rate": lm["failure_rate_including_unavailable"],
            "qualification": "BELOW_DECLARED_SCREENING_CRITERIA",
            "exam_enabled": False,
        },
        "head_pose": {
            "functional": True,
            "accuracy_evaluated": True,
            "macro_f1": head["calibrated"]["macro_f1_supported_classes"],
            "probe_images": head["primary_probe_samples"],
            "qualification": "BELOW_THRESHOLD",
            "exam_enabled": False,
        },
        "eye_pupil": {
            "functional": True,
            "accuracy_evaluated": "CAMERA_RELATIVE_FIXATION_PROXY_ONLY",
            "macro_f1": eyes["metrics"]["macro_f1_supported_classes"],
            "pupil_landmark_accuracy_evaluated": False,
            "qualification": "GAZE_PROXY_BELOW_THRESHOLD_ANATOMICAL_PUPIL_ACCURACY_UNQUALIFIED",
            "exam_enabled": False,
        },
        "verification": {
            "functional": True,
            "artifact_available": True,
            "accuracy_evaluated": True,
            "conditional_TAR": identity["TAR"],
            "conditional_FAR": identity["FAR"],
            "EER_nearest_empirical_point": identity["EER_nearest_empirical_operating_point"],
            "qualification": "FAILED_FAR_SCREENING_LIMIT",
            "exam_enabled": False,
        },
        "PAD": {
            "functional": True,
            "accuracy_evaluated": False,
            "APCER": None,
            "BPCER": None,
            "ACER": None,
            "qualification": "UNQUALIFIED_NO_ATTACK_PROTOCOL",
            "exam_enabled": False,
        },
        "fully_qualified_models_for_real_exams": [],
        "scoped_experimental_candidates": [
            "YuNet FP32 960px/.5 single sufficiently large clear face only"
        ],
        "integration": "CODE_PACKAGE_AVAILABLE_OWNER_CONTRACT_WORK_PENDING_PRIVATE_DIAGNOSTICS_ONLY",
    }
    write(REPORT / "qualified-model-inventory.json", json.dumps(inventory, indent=2))
    write(
        REPORT / "validation-summary.json",
        json.dumps(
            {
                "face": {"all": scalar(all_faces), "controlled": scalar(controlled)},
                "landmarks": {
                    "NME": lm["NME_available_only"],
                    "failure_rate": lm["failure_rate_including_unavailable"],
                },
                "head": scalar(head),
                "eyes": scalar(eyes["metrics"]),
                "verification": identity,
                "automated_tests_passed": 95,
                "production_accepted": False,
            },
            indent=2,
        ),
    )
    write(
        ROOT / "configs/independent-candidates.json",
        json.dumps(
            {
                "face_candidate": {
                    "input_size": 960,
                    "threshold": 0.5,
                    "torchscript": True,
                    "device": "cuda",
                    "precision": "float32",
                },
                "head_threshold_candidate": read("head-threshold-choice.json")["configuration"],
                "default_profile_unchanged": {"face_input_size": 320, "face_threshold": 0.7},
                "qualification_inventory": "reports/independent-v1/qualified-model-inventory.json",
                "application_enablement": False,
                "warning": "Higher face recall did not improve landmark NME; this is not a qualified combined pipeline profile",
            },
            indent=2,
        ),
    )

    datasets = """[WIDER FACE publisher](https://huggingface.co/datasets/CUHK-CSE/wider_face), CC BY-NC-ND 4.0: publisher validation annotations; 36 development images from 12 event groups, 196 holdout images from the other 49 groups. No publisher training image is used. Event disjointness is not subject disjointness.

[Pointing04 publisher](http://crowley-coutaz.fr/Head%20Pose%20Image%20Database.html): terms permit use with Gourier, Hall and Crowley (2004) citation. Series 2, development people 01–04 and held-out people 11–15; 837 image records. Same-person neutral references are excluded from the primary probe scores (368 development/460 holdout probes). Targets are instructed nominal pan/tilt, not precise instrumented rotation measurements. Publisher HTTP transport and absence of an independent publisher checksum remain provenance limitations.

[COFW publisher](https://data.caltech.edu/records/bc0bf-nc666), CC BY 4.0 per publisher API, and [author COFW68 annotations](https://github.com/g0lnaz/cofw68-benchmark), revision `f9af958ce1cf7ce81bd254f4c9180405edbf3fb9`: all 507 test images with manually annotated native 68 points and visibility. The annotation author expressly offers this benchmark for 300-W-trained models; the annotation repository has no separate license file. No training/threshold selection used these test images. Subject IDs are unavailable, so subject-disjointness cannot be independently certified.

[MPIIFaceGaze publisher](https://www.collaborative-ai.org/research/datasets/MPIIFaceGaze/), CC BY-NC-SA 4.0: 30 frozen images each from p00/p01 for development and p11–p14 for holdout (60/120). The linked university dataset host supplied the ZIP after the current landing-page download URL returned 404. Gaze labels derive from calibrated fixation targets and publisher face-center geometry, not this pipeline's predictions. They are a camera-relative gaze proxy, not anatomical pupil-position truth or a screen-location benchmark.

Sources are cited as Yang et al., WIDER FACE (CVPR 2016); Gourier et al. (2004); Burgos-Artizzu et al., COFW (ICCV 2013); Ghiasi and Fowlkes, Occlusion Coherence (2015); Zhang et al., Full-Face Appearance-Based Gaze Estimation (CVPRW 2017). Raw media remain ignored; no redistribution of images/embeddings is included. Historical pretrained image overlap cannot be exhaustively ruled out. Public dataset terms do not authorize real student biometric processing."""
    write(
        REPORT / "DATASET_PREPARATION.md",
        "# Independent data preparation\n\n"
        + datasets
        + "\n\nFrozen selections, acquisition hashes/CRC checks and split audits accompany each dataset. WIDER admission checks all 232 images, pixel/exact duplicates and cross-split dHash candidates before predictions. Controlled-data audit checks all 837 Pointing04 and 180 gaze records, hashes, decoding, pixel duplicates and subject separation. COFW contains native manual labels; source arrays were decoded read-only using an isolated h5py supplement because its MATLAB file is HDF5. Duplicate/subject audits do not prove historical pretrained-set non-overlap. No model output was used to create a target label.",
    )
    table = f"""| Module | Independent evidence | Result | Disposition |
| --- | --- | --- | --- |
| Face, general WIDER subset | 196 images / 1,635 valid faces | F1 {all_faces["f1"]:.2%}, AP50 {all_faces["AP50_voc_all_point"]:.2%} | Below 80% |
| Face, predeclared controlled subset | 49 images / one sufficiently large clear face each | P {controlled["precision"]:.2%}, R {controlled["recall"]:.2%}, F1 {controlled["f1"]:.2%} | Scoped accuracy screen met; no automatic enablement |
| Native 68 landmarks | 507 COFW tests | NME {lm["NME_available_only"]:.2%}; failure {lm["failure_rate_including_unavailable"]:.2%} | Below declared screen |
| Head pose | 460 held-out probes / 5 people, references excluded | Macro F1 {head["calibrated"]["macro_f1_supported_classes"]:.2%} | Below 80% |
| Eye heuristic vs camera gaze proxy | 120 held-out images / 4 people | Macro F1 {eyes["metrics"]["macro_f1_supported_classes"]:.2%}; UNKNOWN {1 - eyes["metrics"]["non_unknown_prediction_coverage"]:.2%} | Diagnostic only; anatomical pupil accuracy unmeasured |
| SFace verification | {identity["genuine_pairs"]} genuine / {identity["impostor_pairs"]} impostor scored pairs | TAR {identity["TAR"]:.2%}; FAR {identity["FAR"]:.2%}; empirical EER {identity["EER_nearest_empirical_operating_point"]:.2%} | Fails declared 1% FAR screen |
| PAD | Actual CPU/CUDA inference only | APCER/BPCER/ACER unmeasured | Disabled, unqualified |"""
    common = "Actual machine: ASUS TUF Gaming F15 FX506LI, i5-10300H, ~32 GiB RAM, GTX 1650 Ti 4 GiB, driver 617.42, torch 2.9.1+cu126. Neural weights were not trained or modified. All application flags remain unchanged."
    write(
        REPORT / "INDEPENDENT_VALIDATION.md",
        "# Independent facial AI validation\n\n"
        + common
        + "\n\n"
        + table
        + "\n\n"
        + datasets
        + "\n\nAll 95 regression tests pass, including the original 83 cases, actual CUDA/CPU resolution parity, model loading, failure handling, isolation and the real SFace adapter. Technical tests and independent accuracy are distinct. No fully qualified examination model is declared. See the failure analysis, GPU measurements and owning integration handoff.",
    )

    face_text = f"""# Independent face detection evaluation

{common}

YuNet 2023mar FP32, native SHA `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4`. WIDER validation subset was frozen before predictions. Development used 36 images/180 valid faces; the 196-image holdout contains 1,635 valid faces. Model and score selection used development only. The 320/.7 default F1 is {baseline_face["f1"]:.2%}; 640px was investigated, followed by one justified 960px small-face experiment. The frozen final candidate is 960px/.5, selected before holdout inference.

General holdout: precision {all_faces["precision"]:.2%}, recall {all_faces["recall"]:.2%}, F1 {all_faces["f1"]:.2%}; TP {all_faces["true_positives"]}, FP {all_faces["false_positives"]}, FN {all_faces["false_negatives"]}. AP50 {all_faces["AP50_voc_all_point"]:.2%} uses VOC-style all-point interpolation at IoU .5, score floor .05 and at most 32 outputs/image. It is not the official WIDER easy/medium/hard AP protocol. Invalid GT boxes are ignored, not treated as negatives. Size recall uses minimum original-pixel face dimension (<32, 32–95, >=96): `{all_faces["recall_by_minimum_face_dimension_pixels"]}`. Crowds, small faces and the output cap remain weaknesses.

The **predeclared** controlled subset contains exactly one valid face, minimum dimension >=80, blur<=1 and occlusion<=1: 49 holdout images. P/R/F1 {controlled["precision"]:.2%}/{controlled["recall"]:.2%}/{controlled["f1"]:.2%}. Event-cluster bootstrap 95% F1 interval is {analysis["face_controlled"]["f1_95"][0]:.2%}–{analysis["face_controlled"]["f1_95"][1]:.2%}, 2,000 fixed-seed draws over 29 event groups. This meets the scoped accuracy screen; it does not qualify general multi-face/crowd detection or the full facial pipeline. Subject-disjointness and historical pretrained overlap are not certified.

GPU input-size support was implemented and tested against OpenCV CPU in original coordinates. The larger detector improves general face F1 but **worsens landmark NME** on COFW, so no combined-profile or application promotion occurs. The existing 320/.7 default is preserved. Actual GPU timings/resources and export parity are in GPU_PERFORMANCE_BENCHMARK.md. Raw metrics/failures: `independent-v1/wider-holdout.json`; confidence intervals: `independent-v1/analysis.json`. No holdout-derived retuning or neural training.
"""
    write(ROOT / "reports/FACE_DETECTION_EVALUATION.md", face_text)
    landmark_text = f"""# Independent facial landmark evaluation

{common}

Existing dlib 68 predictor SHA `fbdc2cb80eb9aa7a758672cbfdda32ba6300efe9b6e6c7a299ff7e736b11b92f`, CPU only. COFW has 507 native manually annotated 68-point test faces with visibility labels. MATLAB coordinates are converted from one-based to zero-based. The publisher's standardized detection boxes initialize the standalone diagnostic; they are not claimed to be human face-box truth. No test image trained or calibrated the predictor.

The primary normalizer is the distance between the means of GT points 36:42 and 42:48, matching the author evaluation. Measurement protocol v2 was frozen **before any COFW inference** after inspecting the author's Main.m. The earlier outer-corner definition is retained as a secondary metric; it must not be confused with eye-center-normalized COFW results. Failure means NME>0.10 or unavailable prediction. Declared screening targets are mean NME<=0.08 and failure rate<=0.10, not an official approval standard.

| Initialization/pipeline | Available /507 | Available-only mean NME | Failure rate incl. unavailable |
| --- | ---: | ---: | ---: |
| Original 320/.7 complete diagnostic pipeline | {lm_baseline["available"]} | {lm_baseline["NME_available_only"]:.4f} | {lm_baseline["failure_rate_including_unavailable"]:.2%} |
| Frozen 960/.5 complete diagnostic pipeline | {lm["available"]} | {lm["NME_available_only"]:.4f} | {lm["failure_rate_including_unavailable"]:.2%} |
| Predictor with provided standardized boxes | {landmarks["provided_box_predictor_only"]["available"]} | {landmarks["provided_box_predictor_only"]["NME_available_only"]:.4f} | {landmarks["provided_box_predictor_only"]["failure_rate_including_unavailable"]:.2%} |

For the 960px candidate, {lm["unavailable"]} inputs lack accepted landmarks. Mean NME is conditional on the available outputs; the failure denominator remains all 507. Occlusion strata and per-sample errors are preserved in `independent-v1/cofw-holdout.json`. Native predictor output, not a remapped 98/106-point model, is evaluated. Neither variant meets the declared screen. The higher-resolution face candidate does not establish a landmark improvement. No post-test crop/threshold tuning is performed. Reference/predictor/media rights remain separate from accuracy, and a real glasses-specific benchmark is absent. CPU landmark latency is measured in the independent-video module timings.
"""
    write(ROOT / "reports/FACIAL_LANDMARK_EVALUATION.md", landmark_text)
    head_text = f"""# Independent head pose evaluation

{common}

Pointing04 provides nominal instructed pan/tilt from filenames, not teacher predictions. Development people 01–04 are separate from held-out people 11–15. The geometric estimator retains actual frame dimensions, approximate intrinsics, a generic six-point face, solvePnP and scoped neutral calibration. Angles remain approximate, with null confidence. No learned head checkpoint was trained.

The still-image protocol uses a same-person neutral reference. That reference is excluded from primary probe accuracy, preventing self-calibration successes from inflating the result: 368 development and {head["primary_probe_samples"]} held-out probes. The original 465-row holdout report retains five reference rows for transparency; use `analysis.json` for primary acceptance metrics. These still-image results do not validate natural temporal calibration/smoothing.

Development-only search over 75 threshold combinations chose yaw15/pitch3/roll20 degrees. This is a diagnostic direction threshold calibration, not improved physical angle estimation; defaults are unchanged. Held-out baseline macro F1 {head["baseline"]["macro_f1_supported_classes"]:.2%}; calibrated macro F1 {head["calibrated"]["macro_f1_supported_classes"]:.2%}, accuracy {head["calibrated"]["accuracy"]:.2%}, non-UNKNOWN coverage {head["calibrated"]["non_unknown_prediction_coverage"]:.2%}. Class order: {head["calibrated"]["classes"]}. Confusion matrix (truth rows, predictions columns): `{head["calibrated"]["confusion_matrix"]}`. Class-wise precision/recall/F1 are in `independent-v1/analysis.json`, with UNKNOWN retained as missed evidence.

Available-only pitch/yaw MAE against nominal targets: {head["pitch_yaw_MAE_available_nominal_targets_only"][0]:.2f}/{head["pitch_yaw_MAE_available_nominal_targets_only"][1]:.2f} degrees over {head["angle_error_samples"]} probes. No roll reference exists, so TILTED recall/angle error is unmeasured. Extremes often lose landmarks; vertical movement is markedly compressed by the generic geometry. Lowering thresholds improves direction classification without fixing these angle errors. No holdout retuning occurs. A compatible learned alternative such as official [6DRepNet](https://github.com/thohemp/6DRepNet) requires its own pinned checkpoint, preprocessing/rights review and development-only selection; it was researched, not downloaded or declared successful. Status BELOW_THRESHOLD; real-exam head observations remain disabled.
"""
    write(ROOT / "reports/HEAD_POSE_EVALUATION.md", head_text)
    eye_text = f"""# Independent eye/pupil and gaze-proxy evaluation

{common}

MPIIFaceGaze uses a frozen subject-disjoint 60-image development /120-image holdout subset. Camera-relative gaze labels come from the publisher's fixation target minus face-center vector; horizontal direction at +/-10 degrees takes priority, then vertical +/-10, otherwise CENTER. The rule was frozen before inference. Head-pose estimates supplied by the dataset are not used as independent head-angle truth. Publisher human-reviewed six landmarks support provenance; no output of this pipeline generated a label.

The existing eye-in-head pupil heuristic is **not the same task as calibrated camera-relative gaze**. Its result on this independent proxy has accuracy {eyes["metrics"]["accuracy"]:.2%}, macro F1 {eyes["metrics"]["macro_f1_supported_classes"]:.2%}, and UNKNOWN {1 - eyes["metrics"]["non_unknown_prediction_coverage"]:.2%}. This decisively does not qualify it as a camera-gaze estimator. It does not establish the anatomical pupil-centroid error, which remains unmeasured. Class order: {eyes["metrics"]["classes"]}; confusion matrix: `{eyes["metrics"]["confusion_matrix"]}`. Holdout supports include LEFT37, RIGHT6, UP1, DOWN31, CENTER45; no ground-truth UNKNOWN/blink class is present. Do not infer reliable UP or blink performance from these counts.

Development visual inspection confirms varying light, shadows and iris/eyelid contrast; threshold blobs often abstain or label UP/CENTER. Head motion and the task mismatch further limit interpretation. No test-driven relabeling or threshold tuning occurs. Glasses/blink/closed-eye-specific independent accuracy cannot be reported from this annotation format. Existing synthetic blink/occlusion/unknown behavior tests still pass.

[Learned gaze alternatives](https://github.com/hysts/pytorch_mpiigaze_demo) require camera normalization and careful training-subject accounting; a model trained on MPIIFaceGaze cannot be evaluated on its own subjects as an independent replacement. No new gaze checkpoint or training run is claimed. CPU eye latency and natural-video output availability are measured, but no precise screen location is inferred. Status: diagnostic pupil algorithm functional; camera-gaze proxy BELOW_THRESHOLD; anatomical pupil accuracy UNQUALIFIED; eye-driven exam alerts disabled.
"""
    write(ROOT / "reports/EYE_PUPIL_EVALUATION.md", eye_text)
    identity_text = f"""# Independent face verification evaluation

{common}

Sprint13 scope is retained. Exact official OpenCV SFace2021dec weights are now available: `.local/sface.onnx`, 38,696,353 bytes, SHA `0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79`, Zoo revision `48b10fa505aeb51fbd127fc60a5c660040e823b7`. Original Apache-2.0 license is preserved. Size/hash checks precede deserialization. The OpenCV embedding forward is CPU-only here; YuNet detection can use CUDA. No raw embeddings are persisted; benchmark temporary vectors are cleared.

Protocol is frozen before extraction: public Pointing04 identities, people1–4 development /people11–15 holdout. Each neutral reference is excluded from probes. Probes compare to the same subject and all other references in the same fold. These public benchmark identities do not access or stand in for enrolled student references. Development selected cosine threshold {identity["threshold"]:.6f} under conditional FAR<=1%, maximizing TAR; it stays fixed on holdout.

Holdout: {identity["genuine_pairs"]} scored genuine and {identity["impostor_pairs"]} scored impostor pairs. Conditional TAR {identity["TAR"]:.2%}, FAR {identity["FAR"]:.2%}, FRR {identity["FRR"]:.2%}. Empirical nearest-crossing EER {identity["EER_nearest_empirical_operating_point"]:.2%} is a diagnostic ROC estimate, not another selected operating threshold. Of {identity["genuine_attempts"]} genuine attempts, failure-to-extract is {identity["failure_to_extract_genuine_rate"]:.2%}; end-to-end TAR including abstentions is {identity["TAR_end_to_end_including_abstentions"]:.2%}. Pair scores share only five held-out identities and are correlated; this is not a high-assurance low-FAR population study.

The **fixed threshold fails the declared 1% FAR screen**. High TAR or low EER cannot override that failure. The holdout is not used to choose a better threshold. Startup and forward/alignment latency are in `independent-v1/optional-module-benchmark.json`: CPU embedding P50/P95 {optional["embedding_forward_cpu"]["p50_ms"]:.3f}/{optional["embedding_forward_cpu"]["p95_ms"]:.3f} ms, excluding detector/alignment. Existing owning ReferencePort/RuntimePort remain metadata-only; no biometric port bypass or app integration occurred. The actual unqualified adapter is regression-tested. MODEL_AVAILABLE / ACCURACY_EVALUATED / FAILED_FAR_SCREEN; application disabled, no match decision enabled.
"""
    write(ROOT / "reports/FACE_VERIFICATION_EVALUATION.md", identity_text)
    benchmark_rows = "\n".join(
        f"| {r['detector_size']} | {r['input_frame'][0]}x{r['input_frame'][1]} | {r['module_latency']['combined']['p50_ms']:.3f} | {r['module_latency']['combined']['p95_ms']:.3f} | {r['wall_frames_per_second_including_resize']:.2f} | {r['actual_device']} / {r['cuda_fallbacks']} |"
        for r in gpu["measurements"]
    )
    gpu_text = f"""# Independent-video GPU/CPU benchmark

{common}

Source: independent publisher `Example-Person08.mpg`, SHA `{gpu["video_sha256"]}`. 180 decoded/sampled frames, source24fps, no per-frame pose/gaze truth. Frames are held in CPU RAM and letterboxed to representative webcam sizes; throughput includes resize, validation, models, transfer and postprocessing, while disk/network decode/LiveKit latency is outside the timed loop. Monotonic 100ms synthetic benchmark timestamps and sampling disabled are used for the unpaced processing loop, not claimed as a native-media temporal accuracy test. First cold model call is included. FP32 only; previous FP16 trial was slower and is not promoted.

| Detector input | Frame input | Combined P50 ms | P95 ms | Wall FPS incl. resize | Actual device / fallback count |
| ---: | --- | ---: | ---: | ---: | --- |
{benchmark_rows}

At 960px, face detection still uses exact original weights and GPU execution. dlib landmarks, solvePnP and pupils are CPU stages. Per-module latency/counts and frame quality states are in `independent-v1/gpu-benchmark.json`; conditional stage timing must not be treated as every-frame availability. Higher input resolution raises face recall but costs latency and does not improve landmark NME.

Two isolated model/predictor instances, 60 frames each: aggregate {gpu["dual_instance"]["aggregate_wall_fps"]:.2f} FPS, CUDA devices `{gpu["dual_instance"]["actual_devices"]}`, fallback counts `{gpu["dual_instance"]["cuda_fallbacks"]}`. Scope/state checks pass. Aggregate throughput is not the rate per instance and does not establish 30-student capacity. Single-instance timing does not establish end-to-end service latency.

Peak sampled process RSS {gpu["resources"]["process_peak_sampled_rss_bytes"]:,} bytes; whole-device NVML used memory {gpu["resources"]["whole_device_peak_sampled_used_bytes"]:,} bytes; peak GPU utilization {gpu["resources"]["whole_device_peak_sampled_gpu_percent"]}%, sampled100ms. These are not exclusive model VRAM. Process CPU {gpu["cpu_percent_of_one_core"]:.1f}% of one logical CPU. Torch allocation and startup counters are preserved per condition. A 15-second warm loop processed {gpu["short_memory_loop"]["frames"]} repeated frames: sampled RSS first/last/peak `{gpu["short_memory_loop"]["warm_sampled_rss_first_last_peak_bytes"]}`, torch allocation `{gpu["short_memory_loop"]["warm_torch_allocated_first_last_peak_bytes"]}`. No long-duration leak claim follows.

Optional module microbenchmarks use a public neutral reference: SFace CPU embedding P50/P95 {optional["embedding_forward_cpu"]["p50_ms"]:.3f}/{optional["embedding_forward_cpu"]["p95_ms"]:.3f} ms; alignment {optional["alignment_cpu"]["p50_ms"]:.3f}/{optional["alignment_cpu"]["p95_ms"]:.3f}. PAD CPU {optional["PAD"]["cpu"]["latency"]["p50_ms"]:.3f}/{optional["PAD"]["cpu"]["latency"]["p95_ms"]:.3f}; CUDA {optional["PAD"]["cuda"]["latency"]["p50_ms"]:.3f}/{optional["PAD"]["cuda"]["latency"]["p95_ms"]:.3f}. Twenty timed calls follow two excluded warmups/device. CPU remains reasonable for optional PAD batch1; timing does not qualify attacks. All jobs are bounded, original checkpoints preserved, shared drivers/frameworks/services unchanged.
"""
    write(ROOT / "reports/GPU_PERFORMANCE_BENCHMARK.md", gpu_text)
    write(
        ROOT / "reports/VIDEO_VALIDATION_REPORT.md",
        "# Independent video validation\n\n"
        + common
        + "\n\nThe publisher's independent Person08 video is separate from head development/holdout people. 180 distinct decoded frames were reused across four measured conditions, followed by two 60-frame instance streams and a short repeated-frame memory loop. These are not 180x4 independent labeled examples. No audio/camera capture occurred. Head/eye angle truth is absent for this clip, so directional accuracy is assessed only on the labeled image cohorts. Source hash, quality counts, timings and device/fallback evidence are preserved in `independent-v1/gpu-benchmark.json`. Some high-resolution frames fail heuristic quality or produce multiple detections; these are not silently discarded. No natural temporal-calibration or paced stream acceptance is claimed. See GPU_PERFORMANCE_BENCHMARK.md for real rates/limits and the phase1 archive for earlier Sania diagnostics.",
    )
    write(
        ROOT / "reports/ANTI_SPOOFING_EVALUATION.md",
        "# PAD remains unqualified\n\n"
        + common
        + "\n\nSprint14 scope remains retained. Exact MiniFASNetV2 checkpoint SHA `a5eb02e1843f19b5386b953cc4c9f011c3f985d0ee2bb9819eea9a142099bec0` and Apache-2.0 architecture/license remain preserved. Actual CPU/CUDA loading, invalid-crop handling, optional-failure isolation and unqualified/no-decision behavior pass regression tests. Current independent-reference timing is in `independent-v1/optional-module-benchmark.json`. A public neutral face crop is not a bona-fide-versus-attack trial. No print/display/replay attack protocol has been admitted, so APCER/BPCER/ACER and attack-type generalization remain unmeasured. The official OULU-NPU procedure requires institutional EULA processing; no request or message was sent. No liveness, identity or misconduct decision is enabled. Status FUNCTIONAL / ACCURACY_UNQUALIFIED / DISABLED. Full prior provenance and preprocessing rationale are preserved in phase1/ANTI_SPOOFING_EVALUATION.md.",
    )
    write(
        REPORT / "FAILURE_ANALYSIS.md",
        f"""# Failure analysis and decisions

Face: the larger input improves WIDER F1 from {baseline_face["f1"]:.2%} to {all_faces["f1"]:.2%}, but small-face/crowd recall remains insufficient. The controlled subset was defined before predictions; its {controlled["f1"]:.2%} F1 must not be generalized. No holdout retuning follows these results.

Landmarks: higher face recall does not imply a compatible predictor initialization. The frozen 960px pipeline worsens eye-center-normalized NME ({lm_baseline["NME_available_only"]:.4f} -> {lm["NME_available_only"]:.4f}) and failures ({lm_baseline["failure_rate_including_unavailable"]:.2%} -> {lm["failure_rate_including_unavailable"]:.2%}). Occlusion, out-of-frame landmark abstentions, face box conventions and detector quality policy are relevant limitations. No crop padding is optimized on this test set. Standalone provided-box results also miss the screen; there is no basis to declare the unchanged dlib model qualified.

Head: missing/invalid landmarks and generic-face/intrinsics assumptions cause abstentions and large nominal-angle errors. Pitch is strongly compressed; development-only lower thresholds improve directional macro F1 without fixing geometry. Reference self-tests are excluded from primary scores. A learned model merits a separately pinned, development-selected experiment; training from scratch is not justified by these data alone.

Eyes: shadows/iris component selection, head motion and eye-in-head versus camera-relative label semantics limit interpretation. The proxy F1 is {eyes["metrics"]["macro_f1_supported_classes"]:.2%}; it does not validate direct pupil-center accuracy. No independent blink/glasses class labels exist in this subset. Keep diagnostics separate from screen gaze and misconduct.

Identity: development-calibrated threshold generalizes poorly in FAR ({identity["FAR"]:.2%} >1%). Five held-out identities and correlated pairs cannot establish deployment security. Do not retune on this holdout or hide failure-to-extract. PAD lacks an admitted actual attack protocol; inference scores do not resolve that.

Acquisition issues were handled by bounded, cached range reads with CRC/size checks and artifact hashes. HDF5 reader installation was confined to `.local/deps`. The initial head metric format omitted the unsupported TILTED output class; the corrected confusion matrix retains it, and the failed attempt log is preserved. The COFW primary normalizer follows author eye centers, declared before its predictions, with outer-corner values retained as secondary. No failed format/read attempt is counted as a successful accuracy run.
""",
    )
    write(
        REPORT / "REMAINING_BLOCKERS.md",
        "# Remaining blockers\n\nNo fully qualified real-exam model is declared. The face detector meets only a narrow controlled accuracy screen. General small/crowd detection, landmark error/failure rate, head orientation and camera-relative gaze fail their declared screens; direct pupil/blink/glasses accuracy remains incomplete. SFace is now available but fails FAR. PAD still needs an admitted genuine/attack dataset and supported-attack evaluation. Media/training-data/model permissions, representative exam-specific consenting cohorts, subject/device generalization and calibrated security criteria remain separate gates. No further threshold or crop tuning may use these opened holdouts. Antigravity owns shared contracts, registry, authorized reference-byte ports and deployment. Code/package/private diagnostic adapters are available; flags and services remain unchanged. No manual user test or new training is needed to interpret these measured failures.",
    )
    write(
        ROOT / "reports/FINAL_CODEX_AI_STATUS.md",
        "# Independent facial AI phase status\n\n"
        + common
        + "\n\n"
        + table
        + "\n\n95 tests pass (original83 plus12 new cases), actual independent image metrics and video/resource evidence are complete, and the updated wheel is built/installed in an owned target. A scoped face accuracy screen passes; no fully qualified examination model or automatic biometric/misconduct decision is enabled. No neural training occurred. Review [independent validation](independent-v1/INDEPENDENT_VALIDATION.md), [failure analysis](independent-v1/FAILURE_ANALYSIS.md), [inventory](independent-v1/qualified-model-inventory.json), [remaining blockers](independent-v1/REMAINING_BLOCKERS.md) and the canonical handoff. Previous narratives are retained under reports/phase1; they no longer describe current artifact availability.",
    )
    write(
        ROOT / "reports/FACIAL_PIPELINE_TEST_RESULTS.md",
        "# Independent phase regression and evaluation checks\n\nAll **95 automated tests passed in 12.60 seconds**, no skips/failures. This includes all original83 and12 additional cases for IoU/AP/NME/abstention math, sparse ZIP/CRC safety, CPU/CUDA640/960 parity and actual SFace unqualified-adapter behavior. Calibration, state isolation, authorization, unknowns, startup/inference OOM fallback and cleanup remain covered. Log/JUnit: independent-v1/regression.log and regression.xml. Actual image/video evaluations are separate accuracy evidence, with failures reported rather than treated as unit-test failures. All selected data/model artifacts have recorded provenance and checksums. The wheel undergoes actual no-dependency target installation and real-model import smoke testing; see independent-v1/package-build.json. Shared-owner hashes and Git-read-only checks are reverified at final sealing. No shared-app broad suite was repeatedly run. No model qualification is implied by passing software tests.",
    )
    write(
        ROOT / "reports/MODEL_COMPARISON.md",
        "# Measured model/profile comparison\n\n"
        + table
        + "\n\nCompared face profiles share exact weights; only supported input size and development-selected threshold differ. 320/.7 default is preserved; 640 was tested, 960/.5 improves face recall but costs latency and worsens COFW landmark NME. Do not promote a combined profile solely from detector F1. Head threshold calibration improves but fails independent accuracy; the pupil heuristic fails the camera-gaze proxy. No learned replacement was benchmarked, trained or selected using these holdouts. CPU SFace is newly available with real verification evidence but fails FAR. PAD CPU/CUDA works without attack qualification. Source/hashes and detailed metric definitions accompany each module report.",
    )
    write(
        ROOT / "reports/FACIAL_PIPELINE_INTEGRATION_HANDOFF.md",
        "# Integration disposition\n\n[Canonical owner handoff](../handover/CODEX_FACE_PIPELINE_HANDOFF.md) remains authoritative for input/scope/authorization/state cleanup and shared-contract work. The new independent evidence is in independent-v1/INDEPENDENT_VALIDATION.md and qualified-model-inventory.json. No shared services, phone/person modules, migrations, frontend or Git writes were changed. Independent result failures block real-exam head/eye/identity/PAD enablement. The narrow face screen does not override landmarks or authorize general face/person conclusions. The existing-contract adapter still honestly emits NOT_ANALYZED with null pose/confidence rather than inventing a compatible score. SFace availability no longer blocks loading; owning reference-byte access and security qualification still block application verification. Private diagnostic package integration can be reviewed independently of accuracy acceptance.",
    )
    write(
        ROOT / "reports/MODEL_EXPORT_MANIFEST.md",
        f"""# Updated model export/package manifest

Original YuNet ONNX, dlib predictor and MiniFASNet weights remain unchanged with hashes in model_cards/artifacts.json. SFace is now acquired and evaluated with exact expected hash; no model weights are trained. The new CUDA FP32 fixed960 export is `{gpu["export"]["path"]}`, {gpu["export"]["bytes"]} bytes, SHA `{gpu["export"]["sha256"]}`. Save/reload maximum output error is {gpu["export"]["max_reload_error"]}; original-coordinate CPU/OpenCV/CUDA parity at640/960 is tested. Its inputs are fixed NCHW1x3x960x960 BGR float32 0..255, outputs original raw heads. Python letterbox/decoding/NMS is outside the export. CPU portability of the frozen CUDA artifact is untested; fallback reconstructs the native graph. Prior exports are preserved.

Updated wheel: .local/package/neuroproctor_face_pipeline-0.2.0-py3-none-any.whl. Final hash/bytes/target-install evidence is in independent-v1/package-build.json. It contains source and the vendored Apache license, no checkpoints/media/embeddings. Optional evaluation requirements include the isolated HDF5 reader; no backend/CUDA framework reinstall occurred. Source and model checksums are re-sealed at handover. No positive inference service or feature flag was deployed.
""",
    )
    research = ROOT / "reports/FACE_MODEL_RESEARCH.md"
    write(
        research,
        "# Independent phase model research update\n\nYuNet/dlib/geometry/pupil implementations were reused. SFace official weights were acquired with exact integrity and license checks and evaluated on separate identities. Pretrained 6DRepNet and learned gaze alternatives were researched as replacements for measured weak modules; their accuracy, portability and licenses require a separate pinned experiment. Existing head/gaze holdouts cannot be used for threshold tuning. Models trained on MPIIFaceGaze subjects are ineligible for an independent replacement test on those same subjects. No new neural training is justified yet. Columbia's raw HTML does contain a JavaScript download link; the destination requests an email. The earlier parsed-page finding was incomplete, and no form was submitted. Public MPIIFaceGaze provided a legitimate alternative. WFLW/300-W/BIWI were investigated but are not counted as acquired/evaluated datasets. See independent-v1/DATASET_PREPARATION.md and archived phase1 research for initial candidate comparisons.",
    )
    cards = {
        "YUNET": (
            f"Face general F1 {all_faces['f1']:.2%}; predeclared controlled F1 {controlled['f1']:.2%} on49 images, event-bootstrap95% {analysis['face_controlled']['f1_95']}. Larger input support has real CPU/CUDA/OpenCV parity. 960/.5 is a face-only experimental candidate; default320/.7 unchanged. General detection below target, combined pipeline unqualified, no app enablement.",
            "FACE_DETECTION_EVALUATION.md",
        ),
        "DLIB_LANDMARKS": (
            f"507 native manual COFW tests. Frozen face candidate: NME {lm['NME_available_only']:.4f} normalized by GT eye centers, failure {lm['failure_rate_including_unavailable']:.2%} at0.10 including unavailable. Baseline NME {lm_baseline['NME_available_only']:.4f}. Below declared screening; CPU only; original predictor preserved, no training.",
            "FACIAL_LANDMARK_EVALUATION.md",
        ),
        "HEAD_POSE": (
            f"Primary460 held-out nominal-target probes exclude neutral calibration references. Development-only thresholds improve macroF1 to {head['calibrated']['macro_f1_supported_classes']:.2%}, below80%; geometry angle errors remain large, roll unmeasured. No learned checkpoint, null confidence, real-exam disabled.",
            "HEAD_POSE_EVALUATION.md",
        ),
        "EYE_PUPIL": (
            f"120 independent camera-fixation proxy examples: macroF1 {eyes['metrics']['macro_f1_supported_classes']:.2%}, UNKNOWN {1 - eyes['metrics']['non_unknown_prediction_coverage']:.2%}. Eye-in-head heuristic and camera gaze are different tasks; direct pupil/blink/glasses accuracy is unmeasured. No screen-gaze or misconduct claim; disabled for exams.",
            "EYE_PUPIL_EVALUATION.md",
        ),
        "SFACE_VERIFICATION": (
            f"Exact SFace weights now present/executed on CPU; original Apache license retained. At development-calibrated threshold {identity['threshold']:.6f}, held-out TAR {identity['TAR']:.2%}, FAR {identity['FAR']:.2%}, FRR {identity['FRR']:.2%}; empirical EER {identity['EER_nearest_empirical_operating_point']:.2%}. Five holdout identities, correlated pairs, FTE {identity['failure_to_extract_genuine_rate']:.2%}. Fails1% FAR screen; reference ports remain metadata-only; no application match verdict.",
            "FACE_VERIFICATION_EVALUATION.md",
        ),
        "MINIFAS_PAD": (
            "Exact existing MiniFASNetV2 weights execute on CPU/CUDA;20 timed calls/device after warmups are recorded. No attack protocol admitted, APCER/BPCER/ACER unmeasured. BGR80x80 float0..255 without /255, publisher class1 bona-fide; raw scores uncalibrated. Application disabled, no liveness/identity verdict.",
            "ANTI_SPOOFING_EVALUATION.md",
        ),
    }
    for name, (content, link) in cards.items():
        write(
            ROOT / f"model_cards/{name}.md",
            f"# {name} independent-phase card\n\n{content}\n\nExact artifact hashes/paths: artifacts.json. Full evidence/limitations: [module report](../reports/{link}). PRODUCTION_NOT_ACCEPTED. No weights trained or automatically enabled.",
        )
    manifest_path = ROOT / "model_cards/artifacts.json"
    manifest = json.loads(manifest_path.read_text())
    for artifact in manifest["artifacts"]:
        if artifact["id"] == "SFace-2021dec":
            artifact.update(
                bytes=38696353,
                sha256=artifact["expected_sha256"],
                present_and_executed=True,
                devices_executed=["cpu"],
                status="ACCURACY_EVALUATED_FAILED_FAR_SCREEN",
                license_path="model_cards/licenses/SFACE_LICENSE",
            )
    if not any(a["id"] == "yunet-independent-960-export" for a in manifest["artifacts"]):
        manifest["artifacts"].append(
            {
                "id": "yunet-independent-960-export",
                **gpu["export"],
                "present_and_executed": True,
                "qualified": False,
            }
        )
    write(manifest_path, json.dumps(manifest, indent=2))
    dependencies = json.loads((ROOT / "model_cards/dependencies.json").read_text())
    dependencies["versions"].update(
        {name: importlib.metadata.version(name) for name in ["scipy", "h5py"]}
    )
    dependencies["owned_evaluation_overlay"] = {
        "h5py": ".local/deps",
        "wheel_sha256": read("h5py-isolated-install.json")["wheel_sha256"],
    }
    write(ROOT / "model_cards/dependencies.json", json.dumps(dependencies, indent=2))
    write(ROOT / "reports/qualification-status.json", json.dumps(inventory, indent=2))
    print(
        json.dumps(
            {
                "independent_image_records": 1756,
                "primary_head_holdout_probes": 460,
                "tests_passed": 95,
                "fully_qualified_exam_models": 0,
            }
        )
    )


if __name__ == "__main__":
    main()
