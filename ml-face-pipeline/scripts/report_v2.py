# ruff: noqa: E501
"""Publish v2 measured evidence, retaining immutable v1 and owning app boundaries."""

import json
import shutil

import numpy as np
from study_v2 import LOCAL, REPORT, ROOT, assert_v1, load, save, sha

from neuroproctor_face.evaluation import directional_metrics


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.strip() + "\n", encoding="utf-8")


def archive(path, folder):
    target = folder / path.name
    if path.exists() and not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)


def main():
    assert_v1()
    if (REPORT / "validation-summary.json").exists():
        raise ValueError("Preserve completed study")
    face = load("face-final.json")
    fm = face["results"][0]["thresholds"]["0.3"]
    head = load("head-final.json")["results"][0]
    gaze = load("gaze-landmarks-final.json")
    verify = load("verification-final.json")["metrics"]
    cofw = load("cofw-comparison.json")["metrics"]
    bench = load("gpu-benchmark.json")
    # Subject-cluster intervals retain dependent frames together.
    intervals = {}
    rng = np.random.default_rng(20261031)
    for name, records, actual, predicted, classes in [
        ("head", head["records"], "reference", "predicted", head["metrics"]["classes"]),
        (
            "gaze",
            gaze["records"],
            "gaze_reference",
            "gaze_predicted",
            gaze["gaze_metrics"]["classes"],
        ),
    ]:
        subjects = sorted({r["subject"] for r in records})
        groups = [[r for r in records if r["subject"] == s] for s in subjects]
        values = []
        for draw in rng.integers(0, len(groups), (2000, len(groups))):
            rows = [r for i in draw for r in groups[i]]
            values.append(
                directional_metrics(
                    [r[actual] for r in rows], [r[predicted] for r in rows], classes
                )["macro_f1_supported_classes"]
            )
        intervals[name] = {
            "subject_clusters": len(subjects),
            "macro_F1_95": np.quantile(values, [0.025, 0.975]).tolist(),
            "method": "2000 whole-subject bootstrap draws, seed20261031; three clusters give weak uncertainty evidence",
        }
    save("cluster-intervals.json", intervals)
    performance = "\n".join(
        f"| {r['profile']} | {r['resolution'][0]}x{r['resolution'][1]} | {r['wall_fps_including_resize']:.2f} | {r['stage_latency_ms']['combined']['p50_ms']:.2f} | {r['stage_latency_ms']['combined']['p95_ms']:.2f} | {r['quality_states']} |"
        for r in bench["results"]
    )
    inventory = {
        "face": {
            "model": "SCRFD10G v0.7",
            "samples": 196,
            "faces": 1667,
            "metric": "microF1@IoU.5, all valid publisher boxes",
            "value": fm["f1"],
            "interval": face["event_bootstrap_f1_95"],
            "status": "EVALUATION_INCOMPLETE",
            "point_target_met": True,
            "reason": "Predeclared lower95 F1>=.80 gate missed; NC research weights, WIDER not exam-domain qualification",
        },
        "landmarks": {
            "model": "2DFAN4 native68",
            "samples": 507,
            "metric": "GT-eye-center NME; NME>.1 or unavailable failure",
            "value": cofw["FAN"]["NME_available_only"],
            "failure_rate": cofw["FAN"]["failure_rate_including_unavailable"],
            "status": "BELOW_THRESHOLD",
            "fresh_six_point_only": gaze["six_point_landmarks"]["FAN"],
        },
        "head": {
            "model": "6DRepNet300WLP/AFLW2000 deploy",
            "samples": 276,
            "metric": "macroF1 over supported nominal directions, neutral references excluded",
            "value": head["metrics"]["macro_f1_supported_classes"],
            "interval": intervals["head"]["macro_F1_95"],
            "status": "BELOW_THRESHOLD",
            "missing_ground_truth_classes": ["TILTED", "UNKNOWN"],
        },
        "gaze": {
            "model": "L2CS Gaze360 mirror, provenance not author-verified",
            "samples": 90,
            "metric": "supported-class macroF1, controlled fixation camera axes; not pupil-center accuracy",
            "value": gaze["gaze_metrics"]["macro_f1_supported_classes"],
            "interval": intervals["gaze"]["macro_F1_95"],
            "status": "BELOW_THRESHOLD",
            "missing_ground_truth_classes": ["UP", "UNKNOWN"],
        },
        "verification": {
            "model": "SFace2021dec + SCRFD640 alignment",
            "samples": {"genuine": 275, "impostor": 550, "final_identities": 3},
            "metric": "cosine accept >= frozen .30482383182376965",
            "FAR": verify["FAR"],
            "FRR": verify["FRR"],
            "TAR_end_to_end": verify["TAR_end_to_end"],
            "pair_descriptive_interval": verify["FAR_pair_Wilson95_descriptive"],
            "point_targets_met": True,
            "status": "SECURITY_REVIEW_REQUIRED",
            "reason": "Correlated pairs, three identities; descriptive upper FAR1.0226% and no population/device/attack evidence",
        },
        "pad": {
            "model": "MiniFASNetV2",
            "samples": None,
            "APCER": None,
            "BPCER": None,
            "ACER": None,
            "status": "EVALUATION_INCOMPLETE",
            "application_status": "DISABLED",
            "reason": "No admitted bona-fide/attack protocol; original functional CPU/CUDA tests only",
        },
    }
    for value in inventory.values():
        value.update(
            functional_status="FUNCTIONAL_ONLY",
            application_enabled=False,
            production_accepted=False,
        )
    save(
        "qualified-model-inventory.json",
        {
            "components": inventory,
            "exam_qualified_models": [],
            "full_scope_experimental_qualified_models": [],
            "training_performed": False,
        },
    )
    summary = f"""# Facial AI improvement and independent v2 results

Client date: 2026-10-31. Existing pipeline reused; all changes remain in `ml-face-pipeline/`. No neural training, shared application changes or automatic promotion occurred. All 109 tests pass, including the original95. The v1 report tree is byte-for-byte unchanged.

| Component | Measured v2 result | Qualification |
| --- | --- | --- |
| Face detection | F1 **{fm["f1"]:.2%}**, P {fm["precision"]:.2%}, R {fm["recall"]:.2%}; 196 fresh images,1667 faces | Point target passed; event95CI {face["event_bootstrap_f1_95"][0]:.2%}â€“{face["event_bootstrap_f1_95"][1]:.2%} misses predeclared lower-bound gate |
| Native68 landmarks | COFW NME **{cofw["FAN"]["NME_available_only"]:.2%}**, failure {cofw["FAN"]["failure_rate_including_unavailable"]:.2%} | Improved vs same-box dlib; opened benchmark, still below screen |
| Fresh six-point landmarks | NME **{gaze["six_point_landmarks"]["FAN"]["NME_available"]:.2%}**, 0/90 failures | Six eye/mouth points only; full68 qualification incomplete |
| Head pose | MacroF1 **{head["metrics"]["macro_f1_supported_classes"]:.2%}**, accuracy {head["metrics"]["accuracy"]:.2%}; 276 probes,3 new people | Below80%; roll/unknown truth absent |
| Camera-gaze direction | Supported-class macroF1 **{gaze["gaze_metrics"]["macro_f1_supported_classes"]:.2%}**;90 probes,3 new people | Below80%; no UP examples, anatomical pupil truth absent |
| SFace verification | FAR **{verify["FAR"]:.3%}**, FRR {verify["FRR"]:.3%}, end-to-end TAR {verify["TAR_end_to_end"]:.2%} | Empirical targets passed; security review required |
| PAD | APCER/BPCER/ACER unmeasured | Disabled |

The face development comparison uses identical72 fresh images: YuNet960/.5/512 scored75.0%; SCRFD960/.3/512 scored84.4%. The final configuration was frozen before opening new final images. Its82.3% final result and the old68.3% result use different cohorts; their difference is not a paired causal estimate. V2 final image IDs all exclude v1 and development event groups. Author pretraining/validation exposure to WIDER cannot be ruled out. New head/gaze subjects exclude all v1 subjects. SFace calibration uses only development people01â€“06; final people07/09/10 were never used for threshold selection.

The selected face profile is960px/512 outputs; downstream neural experiments use640px/32 outputs. These are distinct configurations. The combined pipeline is not qualified by the detector-only score. All application flags remain off. [Detailed inventory](qualified-model-inventory.json), [failure analysis](FAILURE_ANALYSIS.md), [GPU benchmark](GPU_PERFORMANCE.md), [regressions](regression.log), and [owner handoff](../../handover/CODEX_FACE_PIPELINE_HANDOFF.md).
"""
    write(REPORT / "INDEPENDENT_VALIDATION.md", summary)
    write(
        REPORT / "FACE_DETECTION_COMPARISON.md",
        f"""# Face detector investigation

Cached v1 predictions reproduce TP917/FP133/FN718 and F1 68.3054%. Annotation columns, invalid index7, xywhâ†’xyxy and IoU.5 are correct; v1 remains immutable. Original size/coordinate parity tests plus new independent ORT tests pass. The native GPU SCRFD heads agree with ORT CPU within2e-4 at640/960 on real and seeded inputs. OpenCV DNN differed materially and is excluded from the public SCRFD adapter's accepted device choices.

Of1635 v1 faces,1034 have min dimension<32px, recall37.04%; medium32â€“95 recall88.4%, large>=96 recall91.09%. Heavy occlusion recall25.84%, atypical pose37.27%, extreme illumination32.73%. Five images contain593 faces; even a perfect detector capped32 could never return433 of those faces. This is a theoretical bound, not433 proven recoveries after uncapping. At least5 annotated valid faces are under4px. Publisher labels also include tiny car-window faces and depicted/statue faces; no labels were removed based on model disagreement. Motion vs defocus blur cannot be separated from publisher blur labels. No independent relabeling ground truth was invented.

Visual audit: ignored local `.local/independent-v2/v1-failure-examples.jpg`,8 deterministic largest-miss images. Red=missed GT, green=matched GT, cyan=model detections. Reviewed examples show dense audiences/cheerleading, distant small people, dark scenes, glass/window faces and partial side views. Images are not redistributed. Label quality, pose and lighting remain limits, even after fixing output capacity.

Development ablation from cached960 predictions shows uncapping YuNet alone changes F1 75.11%â†’75.00%, not an improvement. SCRFD at fixed.3 changes85.29%â†’84.40% with32â†’512 outputs. This post-hoc development analysis was not used to alter the already frozen final configuration. It demonstrates that capacity alone does not solve weak small-face predictions and may add false positives. The stronger model supplies the main measured development gain.

Compared only the strongest practical candidate: [SCRFD publisher](https://github.com/deepinsight/insightface/tree/c6c3af7bd2d0a0bf4b78c78437357f3521aa5d52/detection/scrfd),10G v0.7. RetinaFace was considered but not additionally downloaded; its larger comparison cost and similar noncommercial weight restrictions did not justify another candidate after SCRFD's gain. MediaPipe's short-range detection task does not directly address WIDER's dense tiny-face failure pattern. No claim of measured RetinaFace/MediaPipe accuracy is made.

V2 final: TP{fm["true_positives"]}/FP{fm["false_positives"]}/FN{fm["false_negatives"]}; P{fm["precision"]:.6f},R{fm["recall"]:.6f},F1{fm["f1"]:.6f}; VOC-style AP50{fm["AP50_voc_all_point"]:.6f}, not official WIDER easy/medium/hard AP. Small-face recall{fm["recall_by_minimum_face_dimension_pixels"]["small"]["recall"]:.2%}. All input rejections count as misses. The initial final attempt stopped at an oversized source image; the runner was corrected to count it as missed without changing the model, threshold or selection. See preserved interrupted-attempt metadata. Cluster95CI{face["event_bootstrap_f1_95"]}; prespecified lower-bound gate not met. No test-derived threshold changes.
""",
    )
    write(
        REPORT / "LANDMARK_IMPROVEMENT.md",
        f"""# Landmark improvement

2D-FAN4 uses the author's native68 topology, exact SHA-pinned weights, publisher195 reference scale, center-y correction-.12 box height,256 RGB/255 crop,64 heatmaps, quarter-pixel refinement and original-pixel inverse mapping. The crop preserves border padding. Subpixel xy is retained rather than truncating to integers. Published defaults were fixed before inference; no COFW crop search, label ordering selection or test-fitted normalization occurred. MediaPipe's dense mesh lacks an identical native68 benchmark topology, so FAN was chosen for a directly comparable68 model and actual CUDA execution.

Already-opened507-image COFW is diagnostic, not a fresh qualification cohort. Primary NME divides mean68 Euclidean error by GT eye-center distance; NME>.10 or unavailable is failure. Same SCRFD640/.3 boxes: FAN NME{cofw["FAN"]["NME_available_only"]:.4%}, failure{cofw["FAN"]["failure_rate_including_unavailable"]:.4%}, available{cofw["FAN"]["available"]}/507; dlib NME{cofw["dlib_same_scrfd_boxes"]["NME_available_only"]:.4%}, failure{cofw["dlib_same_scrfd_boxes"]["failure_rate_including_unavailable"]:.4%}. Full68 criteria NME<=.08 and failure<=.10 are not met. Occluded-point errors and per-sample outcomes are retained in cofw-comparison.json. Face absence/multiplicity remains an abstention, counted as failure.

Fresh MPIIFaceGaze final subjects p04â€“06 supply6 human-reviewed eye/mouth corners only: native68 indices36/39/42/45/48/54. NME normalized by GT eye-corner midpoint distance is{gaze["six_point_landmarks"]["FAN"]["NME_available"]:.4%},90/90 available,0 failures; same-box dlib NME{gaze["six_point_landmarks"]["dlib"]["NME_available"]:.4%},82/90 available,10% failures. This meets the6-point screen only; it does not establish full68, glasses, blink or occlusion qualification. Publisher text xy is retained; an indexing ambiguity of at most1pixel remains explicit.

The fixed64x64 face-detail quality check now avoids resolution-dependent abstention. A real-video benchmark exposed87/180 rejected720p frames with the previous raw-pixel Laplacian check; the first benchmark remains preserved. Synthetic positive/flat-negative regressions and the final video benchmark exercise the corrected scale. This does not repair missing occlusion accuracy or authorize exam use. [Author implementation](https://github.com/1adrianb/face-alignment/tree/608505febb47082eb83c2e54254294b3044d976f), BSD3 code; source/data rights reviewed separately.
""",
    )
    write(
        REPORT / "HEAD_POSE_IMPROVEMENT.md",
        f"""# Head pose improvement

The existing generic-face solvePnP uses approximate intrinsics and cannot reliably infer large angles from weak/occluded2D points. Its v1 calibrated macroF1 was41.4%, with compressed pitch and abstention. Pinned pretrained6DRepNet RepVGG-B1g2 now performs real CUDA inference, independently of solvePnP camera assumptions. Crop margin.15, pitch/yaw signs[-1,+1], yaw20/pitch10/roll20 were selected only on two fresh development people05/06; development macroF1{load("head-choice.json")["development_f1"]:.2%}. All choices were frozen before final people07/09/10.

Final276 probes exclude same-person neutral reference images: macroF1{head["metrics"]["macro_f1_supported_classes"]:.4%}, accuracy{head["metrics"]["accuracy"]:.4%}, nominal pitch/yaw MAE{head["pitch_yaw_MAE_nominal"]} degrees on{head["angle_samples"]} available poses. These are instructed nominal pan/tilt, not instrumented exact rotation. Full confusion matrix/class precision/recall is in head-final.json. FORWARD has only6 probes and F1{head["metrics"]["per_class"]["FORWARD"]["f1"]:.2%}; this weak class is not hidden by the89.5% aggregate accuracy. Whole-subject bootstrap95CI is{intervals["head"]["macro_F1_95"]}, with only3 clusters. Ground-truth roll and invalid/UNKNOWN trials are absent. Directional target80% is missed.

The network's published coordinate convention is retained by default; explicit development signs make pipeline pitch-down/yaw-right axes. Calibration and smoothing remain per SessionRef, and insufficient frames abstain. No learned confidence is fabricated. The author's linked demo supplies the pinned HF checkpoint; the direct university endpoint did not complete within its bounded download window. MIT code license is bundled;300W-LP/AFLW provenance and processing rights still require review. [Author repository](https://github.com/thohemp/6DRepNet/tree/464b2ba55c3d9b3d3b707c6271cf329a983ded20). No post-final refinement or training occurred.
""",
    )
    write(
        REPORT / "EYE_GAZE_IMPROVEMENT.md",
        f"""# Eye/gaze improvement

The old pupil heuristic depends on tiny eye crops, a single dark component and head geometry; blink, glasses, glints, rotation and low contrast cause UNKNOWN or wrong directions. A Gaze360-trained L2CS ResNet50 was selected to avoid evaluating MPII-trained weights on MPII subjects. Face RGB crop224, publisher448 ImageNet normalization,90 bins and4degree expectation preserve the author's computation. Camera-axis signs[-1,-1], order[0,1] were chosen by development angle MAE only; fixed direction boundaries stay10degrees, horizontal priority. No final threshold selection occurred.

Fresh final90 images from p04/p05/p06: supported-class macroF1{gaze["gaze_metrics"]["macro_f1_supported_classes"]:.4%}, accuracy{gaze["gaze_metrics"]["accuracy"]:.4%}, non-UNKNOWN coverage{gaze["gaze_metrics"]["non_unknown_prediction_coverage"]:.2%}. There are23 LEFT,17 RIGHT,23 DOWN,27 CENTER and zero UP/UNKNOWN truth trials. The full required5-direction accuracy remains incomplete; no zero-support class is silently called passed. Subject-cluster95CI{intervals["gaze"]["macro_F1_95"]} is weak with3 subjects. Paired old heuristic results and individual mistakes are retained in gaze-landmarks-final.json.

Labels come from calibrated target-minus-face-center camera geometry, not pipeline/head-model predictions. This is camera-relative gaze, not pupil-center truth, anatomical eye-in-head movement or precise screen tracking. No glasses/blink accuracy is claimed. MediaPipe iris was considered, but iris coordinates alone do not supply an independently calibrated camera-gaze vector; no unsupported mesh-to-direction accuracy was invented.

The [author](https://github.com/Ahmednull/L2CS-Net/tree/a4d8f7fa5436a2b2b9f088471623b552a85811bd) publishes MIT code; its linked Drive folder returned404. A pinned third-party HF checkpoint has recorded SHA/LFS identity, but could not be authenticated against an author checksum. This provenance limitation blocks promotion independently of the failed accuracy target. Keep diagnostic/default-off; ordinary gaze is not misconduct.
""",
    )
    write(
        REPORT / "VERIFICATION_SECURITY.md",
        f"""# Face verification security evaluation

The old SFace embedding normalization and cosine calculation were correct. Its4-person development calibration chose a permissive.22767 threshold and failed FAR on other people. No old final identities were used to choose the new threshold. This experiment uses stronger SCRFD640 five-point alignment,6 development identities01â€“06, one neutral reference/person excluded from probes, transient L2-normalized128D SFace embeddings, and a stricter empirical development FAR<=.001 rule. Selected threshold **{verify["threshold"]:.9f}** was saved before final extraction.

Fresh people07/09/10:275 scored genuine,550 impostor comparisons (each non-reference probe against each other-person reference);276 genuine attempts. FAR{verify["FAR"]:.4%}=1/550; FRR{verify["FRR"]:.4%}=2/275; conditional TAR{verify["TAR"]:.4%}; end-to-end TAR{verify["TAR_end_to_end"]:.4%}, with1 failed extraction counted as legitimate-user rejection. EER{verify["EER_nearest_empirical_operating_point"]:.4%} is diagnostic, never used to reset threshold. No unavailable sample is silently discarded from end-to-end acceptance.

Empirical targets FAR<=1%, end-to-endTAR>=95% are met. Descriptive Wilson pair95FAR interval{verify["FAR_pair_Wilson95_descriptive"]} has upper bound1.0226%; FRR interval{verify["FRR_pair_Wilson95_descriptive"]}. Pairs share references/subjects and are not independent security trials. Three identities and one source/device cannot establish population FAR, demographic/device robustness, attack resistance, enrollment quality or consent compliance. STATUS **SECURITY_REVIEW_REQUIRED**, application DISABLED. Scores/quantiles are retained locally for audit; vectors are explicitly cleared and never persisted. No reference service/student enrollment was accessed. Better alignment and threshold/data changes happened together, so individual causal effects are not claimed. Compare different recognition weights only if this controlled empirical requirement fails or broader data reveals a failure; no unnecessary recognition-model download occurred.
""",
    )
    write(
        REPORT / "PAD_EVALUATION.md",
        """# PAD qualification

MiniFASNetV2 exact original checkpoint remains available and executes in the original CPU/CUDA functional regressions. No admitted subject/device/source-disjoint bona-fide/print/display/replay protocol is available. The retained OULU-NPU institutional-access blocker is not bypassed. No access forms or emails were sent. APCER, BPCER, ACER and unknown-attack performance remain null, not zero. No human face crop, generated image or single screen score is relabeled as an attack benchmark. STATUS EVALUATION_INCOMPLETE; application DISABLED. Broader attack immunity is not inferred. No new PAD training or automatic verdict was added.
""",
    )
    write(
        REPORT / "GPU_PERFORMANCE.md",
        f"""# GPU and real-video performance

Actual GTX1650Ti4GiB, driver617.42, torch2.9.1+cu126, i5-10300H. No other GPU processes were stopped. Same authorized Person08 publisher video, SHA{bench["video_sha256"]},180 sampled decoded frames and640x480/1280x720 letterboxes as v1. Loop timing includes resize+preprocess+models, excludes decode/network/LiveKit. Unpaced synthetic100ms timestamps are not temporal-accuracy evidence. Cold first call included. GPU clocks/load can differ between runs.

| Profile | Resolution | WallFPS | CombinedP50ms | CombinedP95ms | Quality states |
| --- | --- | --- | --- | --- | --- |
{performance}

The pre-fix run's14.2FPS at720p skipped87/180 frames; it is preserved as gpu-benchmark-before-quality-fix.json and must not be advertised as full analysis throughput. Current results use fixed64x64 spatial-detail evaluation. Per-stage latency/sample counts, actual devices, loading time and GPU allocations are in gpu-benchmark.json. Detector-only960 performance is{bench["detector_standalone"]["wall_fps"]:.2f}FPS, including resize/decoding/NMS, not neural-forward-only132FPS. The previous132FPS claim used a different computational boundary and cannot be substituted here.

Peak sampled processRSS{bench["resources"]["process_peak_sampled_rss_bytes"] / 1024**3:.3f}GiB; whole-device usedVRAM{bench["resources"]["whole_device_peak_sampled_used_bytes"] / 1024**3:.3f}GiB includes unrelated processes and CUDA libraries. Peak sampled utilization{bench["resources"]["whole_device_peak_sampled_gpu_percent"]}%; processCPU{bench["process_cpu_core_equivalents"]:.2f}core equivalents. Two scope-isolated streams share one serialized model instance: {bench["two_scopes"]["aggregate_fps"]:.2f}aggregateFPS,60 frames each. This is not per-streamFPS or30-student capacity. Fifteen-second warm memory trace is retained; no long-term leak claim. Torch/cuBLAS context workspace can persist after model teardown; registered instance weights are released. CUDA freeze() embedding retained SCRFD constants was replaced with traced buffers for worker cleanup.

Larger/stronger models materially improve accuracy but cost throughput. Recommend private offline diagnostics and a bounded latest-frame scheduler for any approved lab integration; do not assume the100ms sampler meets a real-time multi-student deadline. Neither source-video direction accuracy nor precise gaze is established by this benchmark.
""",
    )
    write(
        REPORT / "FAILURE_ANALYSIS.md",
        """# Failure groups and remaining work

Face: tiny/distant faces, crowd capacity, glass/window faces, side views, heavy occlusion, dark/blurred scenes and source images beyond the bounded frame contract. Detection rejections count as misses. Cap correction alone did not improve the72-image development set. Stronger pretrained SCRFD supplied the measured gain. Full report labels/test membership and v1 scores remain immutable.

Landmarks: native68 occlusion/missing-face failures remain substantial; a six-corner success is not full68 qualification. No threshold/crop tuning on COFW or either final set occurred. Head: rare FORWARD probes, confused pitch vs forward, approximate nominal targets, absent roll/UNKNOWN truth and only3 final subjects. Gaze: cross-domain angle bias, no UP/UNKNOWN truth, no pupil/blink/glasses ground truth, checkpoint mirror authentication unresolved. Verification: low empirical FAR has limited identity/pair uncertainty and no presentation-attack protection. PAD: admitted attack data absent.

Two functional defects were corrected: resolution-sensitive blur rejection and CUDA frozen-graph weight retention. The first109-test attempt history includes the initial107-case failures, focused corrections and final109 passes; no failed evidence was deleted. No models were fine-tuned. Current face point target already improves with pretrained weights; head/gaze development contain only2 people, no roll/invalid labels and insufficient independent training data. Fine-tuning those validation/final frames would overfit or leak. A defensible future training experiment requires separately admitted training people, not recycling the opened holdouts.

No full-scope model passes every declared accuracy, uncertainty, functional, rights and integration gate. Keep exam features disabled. Extend representative subject/device/illumination/attack evidence, with a newly frozen untouched test, before future qualification. Do not keep retesting existing holdouts until a metric passes.
""",
    )
    write(
        REPORT / "MODEL_PROVENANCE.md",
        """# Pretrained model provenance

SCRFD10G: InsightFace v0.7 buffalo_l det_10g.onnx,16923827bytes, SHA5838f7fe053675b1c7a08b633df49e7af5495cee0493c7dcf6697200b85b5b91. Direct publisher ZIP ranges were rate-limited429. Pinned HF immich-app/buffalo_l d09715916a0778919a770c343533641e250b8699 detection/model.onnx matches the publisher ZIP central-directory size+CRC; the mirror's full SHA is recorded. CRC is not a cryptographic publisher signature. InsightFace codeMIT declaration does not grant commercial rights to pretrained weights; weights are noncommercial research only. No weights are redistributed.

FAN: author HTTPS checkpoint2DFAN4-11f355bf06.pth.tar,95641761bytes, fullSHA11f355bf0693120222f5955ce3f9dc8fb5763ebb30a47d7906e509490d32e4aa matches author's filename prefix. Initial sequential transfers exceeded bounded deadlines; exact verified1MiB range chunks completed acquisition. Architecture copied from1adrianb/face-alignment608505febb47082eb83c2e54254294b3044d976f, BSD3 license retained in wheel. Native2D weights preserve authored topology; training-data rights are separate.

6DRepNet: the author's README links osanseviero/6DRepNet demo, which explicitly uses osanseviero/6DRepNet_300W_LP_AFLW2000. Pinned45331224e5c723b4ebeea0e1dc212c6e2236a552 model.pth,157315191bytes,SHA9bdcd0e072df0d21e92288b40ea1d1b3cf7173c44728ab9c45c4d673f361e018. Direct university transfer did not complete in600seconds. Deploy topology follows464b2ba55c3d9b3d3b707c6271cf329a983ded20; originalMIT license bundled. HF metadata declaresMIT;300W-LP/AFLW data rights remain separate.

L2CS: originalauthora4d8f7fa5436a2b2b9f088471623b552a85811bd, MIT code. Linked Drive folder404. Research-only comparison used pinned tianfxc/l2cs424a499580d1217b57f8f1f3c2a5582c30cd6610 L2CSNet_gaze360.pkl,95849977bytes,SHA8a7f3480d868dd48261e1d59f915b0ef0bb33ea12ea00938fb2168f212080665. This matches HF LFS SHA but lacks author checksum authentication; Gaze360 training claim is a mirror claim, not independently proven. This blocks promotion even apart from accuracy failure. Only weights_only=True state dictionaries are deserialized.

Existing SFace/YuNet/MiniFAS/dlib artifacts remain unchanged. CPU-only ORT1.23.2 is installed solely in owned.local/deps for independent graph parity; it is not the inference backend and does not replace the shared runtime. Existing CUDA/torchvision are reused. No driver/framework installation, student capture, microphone, model training, external account/form, remote deployment or Git write occurred. Exact available artifacts/exports/paths/hashes are in model_cards/artifacts.json. Failed-transfer aggregate bytes were not fully recorded by the exploratory commands; no exact total network-usage claim is made.
""",
    )
    save(
        "validation-summary.json",
        {
            "inventory": inventory,
            "v1_immutable": True,
            "regression_tests": 109,
            "training": False,
            "application_enabled": False,
            "benchmark": "gpu-benchmark.json",
        },
    )
    # Preserve prior canonical narratives/cards outside the immutable v1 report tree.
    mapping = {
        "FACE_DETECTION_EVALUATION.md": "FACE_DETECTION_COMPARISON.md",
        "FACIAL_LANDMARK_EVALUATION.md": "LANDMARK_IMPROVEMENT.md",
        "HEAD_POSE_EVALUATION.md": "HEAD_POSE_IMPROVEMENT.md",
        "EYE_PUPIL_EVALUATION.md": "EYE_GAZE_IMPROVEMENT.md",
        "FACE_VERIFICATION_EVALUATION.md": "VERIFICATION_SECURITY.md",
        "ANTI_SPOOFING_EVALUATION.md": "PAD_EVALUATION.md",
        "GPU_PERFORMANCE_BENCHMARK.md": "GPU_PERFORMANCE.md",
        "VIDEO_VALIDATION_REPORT.md": "GPU_PERFORMANCE.md",
        "MODEL_COMPARISON.md": "INDEPENDENT_VALIDATION.md",
        "MODEL_EXPORT_MANIFEST.md": "MODEL_PROVENANCE.md",
        "FACIAL_PIPELINE_TEST_RESULTS.md": "INDEPENDENT_VALIDATION.md",
        "FACIAL_PIPELINE_INTEGRATION_HANDOFF.md": "INDEPENDENT_VALIDATION.md",
        "FACE_MODEL_RESEARCH.md": "MODEL_PROVENANCE.md",
        "FINAL_CODEX_AI_STATUS.md": "INDEPENDENT_VALIDATION.md",
    }
    for name, target in mapping.items():
        path = ROOT / "reports" / name
        archive(path, ROOT / "reports/history-independent-v1")
        write(
            path,
            f"# Current facial pipeline evidence\n\nSuperseded v1 narrative is archived in history-independent-v1. Current measured results: [independent-v2 {target}](independent-v2/{target}). All exam features remain disabled. Full-scope qualification is incomplete; face/verification point targets alone are insufficient.",
        )
    cards = ROOT / "model_cards"
    for path in list(cards.iterdir()):
        if path.is_file():
            archive(path, cards / "history-independent-v1")
    for name, key in [
        ("SCRFD.md", "face"),
        ("FAN_LANDMARKS.md", "landmarks"),
        ("HEAD_POSE.md", "head"),
        ("EYE_PUPIL.md", "gaze"),
        ("SFACE_VERIFICATION.md", "verification"),
        ("MINIFAS_PAD.md", "pad"),
    ]:
        write(
            cards / name,
            "# "
            + inventory[key]["model"]
            + "\n\nCurrent evidence and limitations:\n\n```json\n"
            + json.dumps(inventory[key], indent=2)
            + "\n```\n\nExact checkpoint/device/throughput records: [artifact inventory](artifacts.json), [v2 provenance](../reports/independent-v2/MODEL_PROVENANCE.md), [performance](../reports/independent-v2/GPU_PERFORMANCE.md). No model, dataset or biometric-processing rights are implied by functional execution.",
        )
    artifacts = json.loads((cards / "artifacts.json").read_text())
    for item in artifacts["artifacts"]:
        if item["id"] == "SFace-2021dec":
            item["status"] = "SECURITY_REVIEW_REQUIRED"
    for name, path, source, license_text in [
        (
            "scrfd10g",
            LOCAL / "scrfd-10g.onnx",
            "InsightFacev0.7 / pinned immich HF mirror",
            "noncommercial research only",
        ),
        (
            "fan2d4",
            LOCAL / "2dfan.pth",
            "author adrianbulat.com, pinned filename SHA",
            "BSD3 code; pretrained-data rights separate",
        ),
        (
            "6drepnet",
            LOCAL / "6drepnet-hf.pth",
            "author-linked HF demo, pinned model45331224",
            "MIT code/model metadata; training-data rights separate",
        ),
        (
            "l2cs-gaze360",
            LOCAL / "l2cs-gaze360.pth",
            "pinned tianfxc HF mirror, author checksum unavailable",
            "MIT code; checkpoint authenticity/training rights unresolved",
        ),
    ]:
        artifacts["artifacts"].append(
            {
                "id": name,
                "path": path.relative_to(ROOT).as_posix(),
                "bytes": path.stat().st_size,
                "sha256": sha(path),
                "source": source,
                "license": license_text,
                "present_and_executed": True,
                "devices_executed": ["cuda"],
                "qualified": False,
                "application_enabled": False,
            }
        )
    for item in load("neural-exports.json")["artifacts"]:
        artifacts["artifacts"].append(
            {**item, "present_and_executed": True, "qualified": False, "application_enabled": False}
        )
    for item in load("scrfd-parity.json")["results"]:
        if "export" in item:
            path = LOCAL / item["export"]
            artifacts["artifacts"].append(
                {
                    "id": path.stem,
                    "path": path.relative_to(ROOT).as_posix(),
                    "sha256": sha(path),
                    "bytes": path.stat().st_size,
                    "present_and_executed": True,
                    "qualified": False,
                    "application_enabled": False,
                    "cpu_portability_tested": False,
                }
            )
    write(cards / "artifacts.json", json.dumps(artifacts, indent=2))
    deps = json.loads((cards / "dependencies.json").read_text())
    deps["versions"]["onnxruntime"] = "1.23.2 (owned evaluation overlay only)"
    deps["owned_evaluation_overlay"]["onnxruntime"] = {
        "path": ".local/deps",
        "wheel_sha256": load("ort-wheel.json", LOCAL)["digests"]["sha256"],
    }
    write(cards / "dependencies.json", json.dumps(deps, indent=2))
    for name in [
        "README.md",
        "handover/CODEX_FACE_PIPELINE_HANDOFF.md",
        "handover/source-checksums.json",
    ]:
        archive(ROOT / name, ROOT / "handover/history-independent-v1")
    config = json.loads((ROOT / "configs/pipeline.json").read_text())
    config["face_verification"]["model_status"] = "MODEL_AVAILABLE_SECURITY_REVIEW_REQUIRED"
    config["quality"] = {
        "detail_crop_pixels": [64, 64],
        "detail_laplacian_min": 10,
        "configuration": "spatial normalization fix, not a learned/qualified quality probability",
    }
    write(ROOT / "configs/pipeline.json", json.dumps(config, indent=2))
    write(
        ROOT / "configs/independent-v2-candidates.json",
        json.dumps(
            {
                "face": load("face-choice.json"),
                "head": load("head-choice.json"),
                "gaze": load("gaze-choice.json"),
                "verification": load("verification-choice.json"),
                "default_models_changed": False,
                "exam_enabled": False,
            },
            indent=2,
        ),
    )
    write(
        ROOT / "reports/qualification-status.json",
        json.dumps({"components": inventory, "application_enabled": False}, indent=2),
    )
    notice = (ROOT / "NOTICE.md").read_text(encoding="utf-8")
    notice = notice.replace(
        "The actual held-out verification FAR failed the declared screening limit.",
        "V1 failed its FAR screen. The distinct v2 cohort meets empirical FAR/TAR targets but remains SECURITY_REVIEW_REQUIRED; see independent-v2/VERIFICATION_SECURITY.md.",
    )
    notice += "\n\n2D-FAN architecture is copied from face-alignment608505febb47082eb83c2e54254294b3044d976f; original BSD3 attribution and full FAN_LICENSE are retained in third_party and in the wheel.6DRepNet deploy topology and L2CS heads follow the pinned authors; original MIT HEAD_LICENSE and L2CS_LICENSE accompany the wheel. SCRFD graph execution/decoding is independently implemented against the exact pinned graph; pretrained InsightFace weights are noncommercial research only. No weights are redistributed. Model/dataset rights and mirror provenance limitations are recorded in reports/independent-v2/MODEL_PROVENANCE.md.\n"
    write(ROOT / "NOTICE.md", notice)
    write(
        ROOT / "README.md",
        """# NeuroProctor facial diagnostics

The v2 improvement study is complete: faceF1 82.3%, six-point landmarkNME3.96%, headmacroF1 77.6%, gazesupportedmacroF1 57.3%, SFaceFAR0.18%/end-to-endTAR98.9%. Native68 landmarks still fail their screen. Face confidence bounds and verification security evidence remain insufficient for full qualification. PAD accuracy is unmeasured. No exam features are enabled; no weights were trained.

[Current results](reports/independent-v2/INDEPENDENT_VALIDATION.md) Â· [Integration handoff](handover/CODEX_FACE_PIPELINE_HANDOFF.md) Â· [GPU results](reports/independent-v2/GPU_PERFORMANCE.md). All109 automated tests pass, including the original95. V1 evidence is immutable. Core defaults remain YuNet320/.7 +dlib; optional SCRFD/FAN/learned head/gaze constructors support private research only. Existing authorization, calibration isolation, uncertainty and cleanup remain in force. The64x64 detail check fixes scale-sensitive blur rejection.

Use the existing `../.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe` from this directory. Commands: `-m pytest`, `scripts/verify_bundle.py`. Ruff is `../apps/api/.venv/Scripts/ruff.exe`. V2 evaluation commands/protocols are documented in the handoff and reject existing results. Do not rerun opened tests to choose new thresholds.

Latest source wheel: `.local/package/neuroproctor_face_pipeline-0.3.0-py3-none-any.whl`; checksum/install evidence is in reports/independent-v2/package-build.json. Weights, media and embeddings are excluded. Shared application/Git ownership remains with Antigravity. No shared files, driver or framework were edited/installed.
""",
    )
    assert_v1()


if __name__ == "__main__":
    main()
