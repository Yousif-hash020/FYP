# Blocker-resolution pass 05 — 164 tests, local runtime patch 0.3.1

2026-10-31. This section supersedes historical recommendations below. The preceding handoff is archived in `reports/optimization-pass-05/handoff-before-pass.md`. [Current evidence](../model_cards/OPTIMIZATION_PASS_05.md), [decisions](../reports/optimization-pass-05/qualification-decision.json), [exact continuation](../reports/NEXT_ACTION.md).

The local **0.3.1** wheel fixes confirmed temporal intervals losing END on a gap, in both the helper and pipeline reset path. It closes at the last observed timestamp without inventing duration during missing frames. Pipeline replay/out-of-order frames remain rejected. Event fields, public interfaces, authorization, per-student isolation, thresholds and defaults are preserved; `emit_temporal` remains false. No shared application integration was performed.

**164 tests passed in 34.67 seconds**, with seven expected tracing warnings. The isolated final wheel executed real SCRFD/6DRepNet/transient SFace on CPU and CUDA and verified gap closure through FacePipeline. Two pipeline regressions reproduced the outer-reset defect before repair. Only `pipeline.py` and `temporal.py` differ among runtime wheel members. [Package evidence](../reports/package-build.json) identifies `.local/package/neuroproctor_face_pipeline-0.3.1-py3-none-any.whl`. The original 0.3.0 wheel, all 19 model artifacts, 304 prior report files and 86 protected shared files are preserved. No model promotion, training or Git writes occurred.

Verification now has disjoint causes: **315 accepted, 75 with both reference and probe unavailable, three probe-only unavailable, seven scored similarity rejects**, out of 400 attempts. All 81 failed source images contain actual background people. Missing references overlap failed probes: reference-only repair still caps availability at **80.5%**. Clean independent references **and** probes are needed. Do not suppress real bystanders or weaken the threshold. FAR **3.29%**, scored FRR **2.17%** and end-to-end acceptance **78.75%** are unchanged; security qualification fails. Unreached quality/alignment checks are not evidence of zero defects.

Face's original “event” bootstrap used 49 static WIDER categories, not temporal observation events. The original lower bound **76.32%** still fails; photographic F1 **84.43%**, photographer CI **80.25–88.21%**, does not replace it. Fusion was not retried. ChokePoint metadata was verified, but nested unordered media/body timeouts prevented frozen-video admission. No new event recall, video stability or session error measurement exists. The temporal fix verifies behavior, not detection accuracy.

Head remains **83.10% macro-F1** across 16 people, CI **68.02–90.83%**, with inadequate tilt/UNKNOWN coverage. No new head people or scores were admitted. The [consent-based template](../evaluation/qualification-capture-template.json) and offline validator prepare independent instrumented sessions; no approval, consent or collection is claimed. Gaze stays diagnostic-only. [PAD criteria](../evaluation/PAD_ACCEPTANCE_PROPOSAL.md) are proposed and not approved; PAD stays disabled.

Antigravity: keep every unqualified examination flag off. No shared FYP, RTC, Phone/Person, backend/frontend or Git change is requested. Facial observations are never automatic proof of misconduct. Qualification remains unfinished for the exact requirements in NEXT_ACTION.

---

Historical checkpoints follow; pass 05 takes precedence.

# Data-first pass04 handoff - 144 tests, v0.3.0 unchanged

Date: 2026-10-31. This section supersedes older checkpoint actions below. Previous handoff bytes are preserved in `reports/optimization-pass-04/handoff-before-pass.md`. [Current model/evidence card](../model_cards/OPTIMIZATION_PASS_04.md), [decisions](../reports/optimization-pass-04/qualification-decision.json), [exact next action](../reports/NEXT_ACTION.md).

| Module | Latest actual evidence | Integration decision |
| --- | --- | --- |
| Head |Prior16-ID83.10%macro-F1/95CI68.02-90.83% unchanged. Two new data admissions fail access/coverage; no new accuracy/video-stability measurement. Frozen100-person/six-class measured-video protocol prepared. |Preserve existing model/profile; not qualified. Do not reuse opened BIWI/Pointing people for selection. |
| Face |New240 photos/235 source groups/420 faces: existing 960 F1**84.43%**, photographer95CI**80.25-88.21%**; conditional fusion**84.31%**, CI**80.06-88.14%**. SmallTP**30/44 vs27/44**. |Fusion rejected. Retain existing detector. Source-group numerical screen passes, but original WIDER eventgate/domain qualification remains incomplete. |
| Verification |Oldfinal FAR3.29%/end-to-endTAR78.75% unchanged. Availability capsTAR80.5%. Paired64-ID LFW/4-ID BIWI development substitution helps one domain and harms another. |No replacement or threshold selected. Real bystanders plus duplicate/object detections contribute to refusal; independent face/alignment truth needed. Disabled. |
| Gaze/PAD |Existing audited geometry and research weights/data retained; no new suitable gaze truth or approved PAD numerical criteria. |No repeated candidates/searches. Diagnostic-only/disabled. |

Matched24-image CUDA detector cost:960control**22.00FPS**, original fullfusion**6.79FPS**, conditional**12.19FPS**. On the new240photo source, paired first-pass/candidate timing is22.87/14.08FPS, P9544.38/146.71ms. These are detector-only still-image workloads, with both graphs resident; do not infer combined-pipeline or30-stream capacity. Existing detector+head27.33FPS and full-video8.85-9.71FPS scopes remain unchanged.

The conditional86.44%development F1 did not generalize to independent small faces. No new threshold/NMS/union was chosen from final. The240 photos are now opened and cannot be used for further fitting. Source-group bootstrap does not silently replace the original event-based gate. Only 44smallfaces and positive photographic inputs are represented; live-exam/negative-frame and upstream/identity independence remain unproven. All240 images and source attributions are retained, with official-object size/MD5 plus localSHA and exact prior-image checks, including 13,233packed LFW images.

Verification corrections: prior `correctly_refused` counters meant the exactly-one-face policy fired, not independently verified human-face boxes. The development review shows genuine bystanders and some duplicate/object detections. No alignment-runtime/std 8/invalid-feature failures were observed, but independent alignment accuracy is unmeasured. The calibration had only 3 available identities/150 correlated impostors. Threshold-only fixes cannot clear the reference/probe availability ceiling. No final reinference, policy bypass or embeddings saved.

**144 tests passed in28.13s**, preserving the original 134 plus10 targeted cases; seven expected tracing warnings. All265 prior reports and86 protected shared files are unchanged. Model inventory, runtime source and v0.3.0 wheel remain unchanged. Source/model/wheel integrity is sealed after final writes. No training/new weights, and no unrelated process was stopped; GPU returned to120MiB/0%.

Antigravity: keep the existing wheel/public APIs, session isolation, authorization, single-face condition and cleanup. No shared backend/frontend/LiveKit/security/Phone/Person/tracking/Git changes are requested. Research fusion helpers are not packaged adapters. All unqualified examination flags remain off; facial observations are never automatic proof of misconduct. This bounded pass is finished; the qualification mission remains incomplete for the precise data/protocol requirements in NEXT_ACTION.

---

Historical checkpoints follow; current pass04 decisions take precedence.

# Targeted pass03 handoff - v0.3.0 retained, 134 tests pass

Date: 2026-10-31. This section supersedes historical checkpoint recommendations below. The previous handoff is preserved byte-for-byte in `reports/optimization-pass-03/handoff-before-pass.md`. [Current decisions](../reports/optimization-pass-03/qualification-decision.json), [detailed model/evidence card](../model_cards/OPTIMIZATION_PASS_03.md), [next action](../reports/NEXT_ACTION.md).

| Component | Actual latest evidence | Qualification / owner action |
| --- | --- | --- |
| Small faces |72 development images:960 baseline85.29% F1;1280 best86.03% at7.47FPS/1128MiB Torch;1536 best85.56% at5.69FPS/1617MiB; cached scale-switch86.33% |Candidates not promoted; final images untouched. Old final lower95CI76.32% still fails80% gate. Keep existing detector. |
| Head |16 previously unopened final identities,400 probes:83.10% supported macro-F1, identity95CI68.02-90.83%; pitch/yaw/roll MAE2.78/3.42/2.59deg on322 available probes |Point score measured, scope incomplete. Onlyone TILTED/no UNKNOWN truth; five common directions79.72%.78 unavailable probes remain UNKNOWN. No examination enablement. |
| Verification |Frozen development threshold on new16-ID final: FAR3.29%, FRR2.17%, end-to-endTAR78.75%;322/400 genuine attempts scored |Fails security and end-to-end gates. Weights/inputs work; failures are genuine single-face refusals and threshold generalization. Old300-ID LFW49.92% retained. Disabled. |
| Gaze |Coordinate/task/calibration audit complete; retained57.29% diagnostic; no new candidate or final inference |UP/UNKNOWN, anatomical eye/screen truth and cross-person validity remain missing. Disabled. |
| PAD |Existing executable weights/licensed research subset;9-ID print-only97/136 scored,39 unavailable |Conditional scope mandate and approved numeric criteria not established; broader attacks unvalidated. Disabled. |

Head protocol: original pitch5 and existing v0.3 pitch10 control were predeclared before BIWI inference. Four development IDs scored75.74%/83.03%; pitch10 was frozen before the16-ID final. Original pitch5 final59.26% is preserved, never used for selecting a new final profile. Existing `PoseConfig(yaw_threshold=20, pitch_threshold=10, roll_threshold=20)`, margin.15/signs[-1,1,1] supports the selected controlled-research profile without API changes. References are measured-neutral still images; this does not prove existing unlabeled video neutral calibration. Retained subject-relative head LEFT/RIGHT and camera-vector gaze LEFT/RIGHT are not interchangeable.

Actual detector+head CUDA27.33FPS, P9541.55ms, peak292MiB Torch/1358MiB sampled RSS. Separate five-image actual CPU check1.89FPS/P95666.28ms includes the cold first call. CPU SFace feature timing38.58FPS excludes cached detector work. These different workloads do not establish a full-pipeline speedup or multicamera capacity; existing combined-video8.85-9.71FPS evidence is unchanged.

BIWI acquisition used a pinned sparse mirror, publisher canonical20-person mapping and research-only terms; no full archive or new weight download. All520 image hashes and zero cross-split pixel duplicates verified; four development and16 final identities are disjoint. Member CRC/SHA do not prove original-author archive provenance or exclude upstream model-training exposure. All acquired BIWI identities are now opened and must not be reused for selecting thresholds, crops or references.

**134 tests passed in35.08s**, original125 retained plus nine meaningful protocol/CPU-CUDA parity checks. All216 previous report files,86 protected shared files and model inventory are unchanged. Package source and v0.3.0 wheel remain unchanged, with zero new promotions. No new wheel is warranted. Final owned source/model/wheel verification uses `scripts/verify_bundle.py --seal`; this verifies integrity, never qualification.

Antigravity: retain the current wheel, authorization/session isolation, single-face gate and cleanup. No backend/frontend/LiveKit/security/phone/person/tracking/Git changes are requested. The larger-resolution prototypes remain outside the package. All examination decision flags stay off. The bounded pass is finished; the qualification mission remains unfinished for the explicit evidence gaps above. Do not repeat failed searches, unchanged model runs or final threshold selection.

---

Historical checkpoints follow; their old next actions and best-profile recommendations are superseded by this pass03 section.

# Resume pass02 checkpoint ?125 tests, v0.3.0 unchanged

Two actual GPU gaze candidates were evaluated on the same60 development images, with final gaze cohorts kept untouched. ETH-XGaze ResNet18 with validated metric camera normalization reached54.72% supported macro-F1 versus existing L2CS53.22%; the author Gaze360 ResNet18 reached50.57%. Both replacements were rejected. Cross-person constant-bias correction also failed. Geometry tests include pixel-identical author warp, synthetic pose recovery and exact CPU/CUDA timm/native parity. Full details and source/weight hashes: [pass02 model/evidence card](../model_cards/OPTIMIZATION_PASS_02.md).

The frozen existing head model with pitch5? achieved89.07% macro-F1 on184 probes from two sessions of untouched Pointing04 identity08. Per-class F1: FORWARD72.73%, LEFT97.06%, RIGHT98.59%, UP90.48%, DOWN86.49%. The corrected conditional image-bootstrap interval is82.83?95.97%; one identity cannot establish a population interval. TILTED/UNKNOWN truth is missing. The120-frame real-video check plus four dense calibration frames never cleared the existing neutral-reference variance gate: all directions stayedUNKNOWN. This is safe abstention, not a successful video-stability or accuracy result. Head scope remains incomplete.

Face confidence failure is dominated by small faces:92.45% of misses; small recall68.18% versus medium93.81%/large94.37%. Verification loses290/603 genuine attempts before comparison (115 probe-only,118 reference-only,57 both); lowering the threshold cannot repair unavailable references. PAD's39 unavailable frames all fail the single-face gate, while approved criteria and broader attack truth remain missing. Cached final outputs were used only for diagnosis; no new setting was tested against them.

Actual GPU detector+head28.37FPS on stills/26.07FPS on video; normalized gaze+FAN+detector11.02FPS; Gaze360+detector20.24FPS. Each peaked near292MiB Torch allocation. Workloads differ and do not establish a matched full-pipeline speedup or30-stream capacity. GPU returned to105MiB whole-device usage/0% utilization; no other processes were stopped. All125 tests passed in28.74s, preserving the116-test baseline. New prototypes remain outside the wheel, with no packaged session/export qualification claimed.

Antigravity: retain the existing0.3.0 wheel, public contract and all disabled examination flags. There are no shared application, RTC or Git changes to apply. The pitch5? head profile remains available through the existing `PoseConfig` constructor for controlled research only; its improved limited-cohort score does not authorize examination decisions. Do not integrate either rejected gaze candidate. Original pass01/v1/v2 evidence remains unchanged; the previous handoff is archived under `reports/optimization-pass-02/handoff-before-resume.md`. Resume with [the exact next task](../reports/NEXT_ACTION.md). Further acceptance needs new representative labels/data and explicit PAD criteria. Qualification is unfinished.

---

# Autonomous optimization pass 01 checkpoint ? v0.3.0 retained

Client date:2026-10-31. No model cleared all qualification gates. The original v0.3.0 handoff and artifact inventory are archived in `reports/optimization-pass-01/*-v0.3.0-baseline.*`; both independent evidence trees remain byte-for-byte unchanged. Package source/defaults/wheel remain unchanged. All116 tests pass, including the original109 and seven new evaluation-protocol checks. Main progress: [ledger](../reports/optimization_progress.json); [next action](../reports/NEXT_ACTION.md); [model/evidence details](../model_cards/OPTIMIZATION_PASS_01.md).

| Module | Previous independent metric | This pass | Qualified? | Compatible? |
| --- | --- | --- | --- | --- |
| Head |77.60% macro-F1|90.88% **development only**, same6DRepNet with pitch5?;360 alternative rejected|No fresh representative holdout|Existing constructor supports candidate thresholds; defaults retained|
| Face |82.29% F1, confidence gate missed|81.21% on392 new images, CI76.32?87.44%; same-cohort frozen control80.27%|No: lower bound<80%|Existing SCRFD960/.35/512 API; no promotion|
| Gaze |57.29% supported macro-F1|Affine calibration rejected; next ResNet18 needs metric normalization|No|Current API retained; next candidate has no adapter yet|
| Native68 |9.32% NME,33.14% failures|Flip averaging yields tiny six-point-only gain at2x cost; rejected|No|Existing FAN adapter retained|
| Verification |0.182% FAR,98.91% end-to-end TAR,3 identities|300 held-out LFW identities: FAR0/2971, FRR3.83% scored; end-to-end TAR49.92%|No: target95% missed|Single-face refusals preserved; no embeddings persisted|
| PAD |Unmeasured|Nine held-out IDs:0 errors/97 scored,39/136 unavailable|No approved criteria; insufficient scope|Existing MiniFAS CUDA adapter; disabled|

New GPU research runs: SCRFD960 detector-only9.65FPS/647MiB peak Torch allocation; rejected RetinaFaceR34 9.27FPS/209MiB; SCRFD640+MiniFAS23.20FPS/292MiB. Workloads differ. Verification mean FPS and device telemetry are invalid for capacity because a long scheduling/suspend gap and NVML sampler error occurred. Existing combined-video evidence remains8.85?9.71FPS. No new video/capacity benchmark was necessary because package runtime code is unchanged;30-stream support remains unproven.

Antigravity integration: keep the existing0.3.0 wheel, public contract and examination flags. No shared backend/frontend/RTC/Git change is requested by this pass. Optional controlled research may construct the existing head adapter with `PoseConfig(yaw_threshold=20, pitch_threshold=5, roll_threshold=20)` and the existing neutral-reference/sign convention; this profile is **development-only** and must not generate examination decisions. The face960/.35/512 profile has fresh point-score evidence but failed its confidence gate. Do not infer combined-pipeline qualification from either profile. Rejected360/Retina checkpoints are local research artifacts without packaged adapters, CPU portability or export guarantees. PAD, gaze and verification stay disabled for examination decisions. Existing human review, authorization, privacy and cleanup requirements still apply.

Fresh head truth is blocked by BIWI publisher403/oversized archive and UPNA's missing download link. Full68 needs new native ground truth. Next implementation work is validated camera normalization for the independently trained ETH-XGaze ResNet18; raw-crop inference would be scientifically invalid. Preserve all opened final cohorts and do not use them for further selection. This is a bounded execution/context checkpoint, not completion of the qualification mission.

---

# Codex facial pipeline handoff ? 0.3.0

Client date:2026-10-31. Antigravity retains shared application/Git ownership.

# Facial AI improvement and independent v2 results

Client date: 2026-10-31. Existing pipeline reused; all changes remain in `ml-face-pipeline/`. No neural training, shared application changes or automatic promotion occurred. All 109 tests pass, including the original95. The v1 report tree is byte-for-byte unchanged.

| Component | Measured v2 result | Qualification |
| --- | --- | --- |
| Face detection | F1 **82.29%**, P 83.64%, R 80.98%; 196 fresh images,1667 faces | Point target passed; event95CI 77.68%–86.89% misses predeclared lower-bound gate |
| Native68 landmarks | COFW NME **9.32%**, failure 33.14% | Improved vs same-box dlib; opened benchmark, still below screen |
| Fresh six-point landmarks | NME **3.96%**, 0/90 failures | Six eye/mouth points only; full68 qualification incomplete |
| Head pose | MacroF1 **77.60%**, accuracy 89.49%; 276 probes,3 new people | Below80%; roll/unknown truth absent |
| Camera-gaze direction | Supported-class macroF1 **57.29%**;90 probes,3 new people | Below80%; no UP examples, anatomical pupil truth absent |
| SFace verification | FAR **0.182%**, FRR 0.727%, end-to-end TAR 98.91% | Empirical targets passed; security review required |
| PAD | APCER/BPCER/ACER unmeasured | Disabled |

The face development comparison uses identical72 fresh images: YuNet960/.5/512 scored75.0%; SCRFD960/.3/512 scored84.4%. The final configuration was frozen before opening new final images. Its82.3% final result and the old68.3% result use different cohorts; their difference is not a paired causal estimate. V2 final image IDs all exclude v1 and development event groups. Author pretraining/validation exposure to WIDER cannot be ruled out. New head/gaze subjects exclude all v1 subjects. SFace calibration uses only development people01–06; final people07/09/10 were never used for threshold selection.

The selected face profile is960px/512 outputs; downstream neural experiments use640px/32 outputs. These are distinct configurations. The combined pipeline is not qualified by the detector-only score. All application flags remain off. [Detailed inventory](../reports/independent-v2/qualified-model-inventory.json), [failure analysis](../reports/independent-v2/FAILURE_ANALYSIS.md), [GPU benchmark](../reports/independent-v2/GPU_PERFORMANCE.md), [regressions](../reports/independent-v2/regression.log), and [owner handoff](CODEX_FACE_PIPELINE_HANDOFF.md).


## Version 0.3.0 integration changes

Latest wheel: `.local/package/neuroproctor_face_pipeline-0.3.0-py3-none-any.whl`; exact SHA and actual isolated installation/model-load smoke are in [package evidence](../reports/independent-v2/package-build.json). The wheel contains code and vendor licenses only. Checkpoints/media/embeddings are excluded. [Artifact inventory](../model_cards/artifacts.json) contains every local model/export path, bytes, source, restriction and hash. Native learned-model TorchScript exports were reloaded on actual CUDA and CPU and matched real/seeded inputs within2e-4. Original frozen SCRFD exports have separate parity metadata; CPU portability is not declared for them.

Original YuNet320/.7+dlib defaults remain. New optional constructors:

```python
from pathlib import Path
from neuroproctor_face import FacePipeline
from neuroproctor_face.scrfd import SCRFDDetector
from neuroproctor_face.landmarks import FANLandmarks
from neuroproctor_face.learned import LearnedHeadPose, LearnedGaze
from neuroproctor_face.geometry import PoseConfig

models = Path("ml-face-pipeline/.local/independent-v2").resolve()
pipeline = FacePipeline(
    SCRFDDetector(models / "scrfd-10g.onnx", input_size=640, threshold=.3),
    FANLandmarks(models / "2dfan.pth"),
    head_estimator=LearnedHeadPose(models / "6drepnet-hf.pth",
        margin=.15, axis_signs=(-1, 1, 1)),
    gaze_estimator=LearnedGaze(models / "l2cs-gaze360.pth",
        axis_order=(0, 1), axis_signs=(-1, -1)),
    pose_config=PoseConfig(yaw_threshold=20, pitch_threshold=10, roll_threshold=20),
    authorize=current_application_authority,
    sample_interval_ms=200, emit_temporal=False,
)
# Existing SessionRef and explicit neutral calibration, as described below.
# On withdrawal/reconnect/completion: pipeline.close_session(scope).
# On final worker teardown: pipeline.close().
```

This makes the research API reviewable. It does not authorize enabling unqualified head/gaze estimators in examination monitoring. `current_application_authority` must be supplied by the existing owner and checked before and after inference. No new enrollment/auth/capture/LiveKit service is created. The original current-contract compatibility adapter remains NOT_ANALYZED; shared typed confidence/face/eye changes are still Antigravity work. Do not overwrite phone/person observations or map face count to person count.

FAN returns native68 original-pixel xy. Learned head defaults preserve the source convention; explicit development signs produce pipeline pitch-down/yaw-right axes. Learned gaze returns camera-relative yaw/pitch, not pupil coordinates. Head/gaze confidence stays null and statuses explicitly say unqualified. Default maximum32 faces remains; bounded `maximum_detections` and `maximum_faces` can be explicitly increased up to1000 for research. Detector qualification used960/512; combined experiments use640/32 and cannot inherit that score. Model CPU fallback reports the actual device.

The face detail gate now normalizes to64x64 before Laplacian evaluation. The first benchmark rejected87/180720p frames; its evidence is preserved. The corrected benchmark passed the heuristic quality gate for all180 frames at both resolutions. This is functional consistency, not a calibrated quality probability. Pipeline close now releases GPU landmark/head/gaze models. SCRFD trace retains registered buffers rather than freeze()-embedded CUDA constants; process-lifetime cuBLAS workspace may remain. Session calibration, isolation, bounded state, authorization checks and cleanup remain unchanged.

Corrected matched-video throughput: SCRFD/FAN core15.3?15.9FPS; all research modules8.85?9.71FPS, including resized frames. Two scope-isolated streams share a serialized model instance:8.93aggregateFPS, not per stream and not30-student capacity. A conservative single-stream private lab schedule could use5Hz, with bounded latest-frame handling by the existing worker. No multi-student deadline is established. Per-stage P50/P95, peakRSS/VRAM, CPU/GPU utilization, loading time and15second warm memory are in [GPU evidence](../reports/independent-v2/GPU_PERFORMANCE.md). No accuracy labels exist for that video.

SFace's frozen offline threshold.3048238318 is not a production match rule. `FaceVerification.compare` still returns similarity only, decision/threshold null; actual reference ports remain metadata-only. Three final identities and correlated pairs do not establish population FAR; descriptive upper95FAR1.023% also exceeds1%. Keep verification disabled pending owner-controlled reference/consent/security qualification. PAD stays disabled with APCER/BPCER/ACER null. Ordinary head or gaze movement cannot be treated as misconduct.

All109 tests pass, including original95;5 expected fixed-profile tracing warnings, no failures/skips. Earlier failures and benchmark attempts remain preserved. No weight training was justified by two-person head/gaze development data; no opened test was reused for training or threshold selection. Model/data rights and mirror provenance limitations remain explicit. Existing CUDA/Python were reused; only CPU ORT1.23.2 was added to owned `.local/deps` for graph parity. No shared environment, application or Git mutation occurred.

## Current commands

From ml-face-pipeline use `../.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe`:

```text
-m pytest --junitxml=reports/independent-v2/regression.xml
scripts/check_scrfd_v2.py
scripts/evaluate_face_v2.py --split development
scripts/evaluate_face_v2.py --split final
scripts/evaluate_head_v2.py --split development
scripts/evaluate_head_v2.py --split final
scripts/evaluate_gaze_landmarks_v2.py --split development
scripts/evaluate_gaze_landmarks_v2.py --split final
scripts/evaluate_verification_v2.py
scripts/evaluate_cofw_v2.py
scripts/benchmark_v2.py
scripts/export_research_v2.py
scripts/verify_bundle.py
```

Use preserved evidence for review. Evaluators refuse overwrites; reproduce only in a separately owned study copy. Do not remove evidence to choose new thresholds on an opened test. V1 reports are sealed by independent-v2/v1-immutable-baseline.json. Current owned sources/reports are sealed by handover/source-checksums.json; integrity does not confer qualification. Full-scope experimentally/exam-qualified model inventories are empty.

## Retained default API and exact shared compatibility requirements

The following architecture/default example remains valid for the original YuNet/dlib path. The new optional APIs and current readiness above take precedence over historical model recommendations.

## Architecture and dependencies

`detection.py` performs one face detection and one landmark pass per eligible frame. `geometry.py` shares those landmarks for solvePnP and pupil estimation. `pipeline.py` applies frame/quality/scope checks and keeps bounded session state. `temporal.py` produces optional neutral diagnostic intervals. `identity.py` and `pad.py` are independent optional modules. `compatibility.py` lazily imports the real backend contract and maps only to its existing NOT_ANALYZED state.

Use existing `.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe` (Python 3.12.14, torch 2.9.1+cu126, CUDA runtime 12.6, driver 617.42). Full pins are in `requirements-evaluation.txt`. The sole added data-reader wheel, h5py 3.15.1 (2.87 MB), is installed only in owned `.local/deps` for MATLAB7.3 evaluation; the shared runtime/backend was not altered. dlib and OpenCV here have no CUDA support; only PyTorch model operations execute on GPU. The 4 GiB GTX 1650 Ti is sufficient for measured batch-one diagnostics, not a verified 30-stream deployment.

Artifacts, paths, exact bytes and SHA-256 are in `model_cards/artifacts.json`. Original dlib model: `../.local_ai_staging/sania_surveillance/original_models/shape_predictor_68_face_landmarks.dat`. Owned YuNet: `.local/yunet.onnx`; PAD: `.local/minifas-v2.pth`; verified export: `.local/yunet-cuda-fp32-v2.pt`. Do not rewrite shared model paths. Verified SFace is now at `.local/sface.onnx`, with its original Apache license in `model_cards/licenses/SFACE_LICENSE`. The new fixed960 CUDA export is `.local/yunet-cuda-fp32-independent-960.pt`; previous exports remain preserved. Original artifacts are preserved. The wheel is independently importable and contains no biometric media or weights.

## Initialization

Load the package from the wheel into a separately managed compatible environment, or set `PYTHONPATH` to the absolute `ml-face-pipeline/src` directory. The following private diagnostic example runs from FYP; no permissive authorizer is supplied:

```python
from pathlib import Path
from neuroproctor_face import FacePipeline, SessionRef
from neuroproctor_face.detection import YuNetDetector, DlibLandmarks

root = Path("ml-face-pipeline").resolve()
# current_application_authority is provided by the existing authorized owner.
# It must return exactly True only for a currently permitted frame scope.
pipeline = FacePipeline(
    YuNetDetector(root / ".local/yunet.onnx", device="cuda", compiled=True),
    DlibLandmarks(root.parent / ".local_ai_staging/sania_surveillance"
                  / "original_models/shape_predictor_68_face_landmarks.dat"),
    authorize=current_application_authority,
    maximum_sessions=4, idle_seconds=60, sample_interval_ms=100,
    emit_temporal=False,
)
scope = SessionRef(institution_uuid, attempt_uuid, existing_session_uuid,
                   generation=existing_lease_generation)
result = pipeline.process_frame(rgb_frame, scope, timestamp_ms)
# On an explicit authorized neutral-pose action, with a single visible face:
pipeline.request_calibration(scope)
# Submit five stable eligible frames while the participant faces the camera.
# On lease end, withdrawal, completion, reconnect or worker shutdown:
pipeline.close_session(scope)
# pipeline.close() at final worker teardown.
```

The injected callback is an integration port, not a new authorization system. The owner must resolve current actor, tenant, attempt, lease, consent/policy and allowed source using existing services. Do not replace it with `lambda _: True`. The synchronous callback is checked before and after inference; async integration must preserve the final current-authority check before releasing or publishing any diagnostic. Scope identifiers alone never grant access. Reconnection requires the owning generation plus cleanup, not reuse of stale calibration.

## Input, state and errors

Input is uint8 RGB HWC, height 32..2160 and width 32..3840, without mirroring. Convert existing decoded BGR frames exactly once. Timestamp is nonnegative integer media milliseconds; keep original segment/PTS/timebase separately for backend provenance. Duplicate/out-of-order timestamps reject. Frames faster than 100 ms are SKIPPED_SAMPLING; a media gap over 1000 ms clears calibration/timers. State expires after 60 seconds and is limited to four scopes by default. A single RLock serializes shared model execution; there is no unbounded input queue. No images, crops or embeddings are kept in session state. The caller owns input retention and memory protection.

Output is a **private diagnostic result**, not an alternative HTTP/event contract: `session_id`, scoped institution/attempt/generation, `timestamp_ms`, `face` (count/boxes/quality), `landmarks` availability, `head_pose`, `eye_direction`, optional statuses, model identifiers/devices, `timings_ms`, `error`, neutral `observations`, and `production_accepted=False`. Boxes are `[x1,y1,x2,y2]` pixels in the original unmirrored frame; YuNet keypoints use the same coordinates. Geometry has null confidence. LEFT/RIGHT describe image/camera axes, not screen regions or misconduct. head angles are `[pitch,yaw,roll]` degrees.

No face or multiple faces bypass landmarks and return UNKNOWN downstream. Insufficient crop quality, invalid landmarks or eyes also abstain. Unavailable inference returns null face count (not observed zero), UNKNOWN head/eyes and a sanitized error. Unauthorized calls raise PermissionError; stale frames ValueError; full capacity/closed worker RuntimeError. Optional PAD runtime failures preserve valid core observations. GPU startup/inference OOM reconstructs the face model on CPU; report actual device/fallback count. Never silently claim GPU execution after fallback.

Calibration uses actual frame dimensions, a generic 3D face and approximate intrinsics, five stable samples, per-scope baseline and five-frame smoothing. It is explicit and lost after missing/multiple faces, gap/expiration/cleanup. Calibrated-camera matrices are supported by the geometry function but are not yet an exposed pipeline option. Eye direction uses masked pupil contrast and binocular consistency; glasses, glints, blink and occlusion remain weak cases. It is not precise screen-gaze tracking.

## Exact integration work for Antigravity

1. Keep real-exam facial/identity/PAD flags off until independent acceptance, rights and consent requirements pass. Load once inside the existing authorized visual worker; do not add another LiveKit subscriber, authentication service or recorder. Use bounded latest-frame scheduling and the existing webcam source/provenance.
2. Resolve current application authority and construct SessionRef from existing scope/lease identifiers. Feed authorized decoded RGB frames; recheck authority before publishing. Clean up on completion, disconnect, withdrawal and worker termination. Keep debug metadata out of general logs and public APIs.
3. Run this package's commands below with exact artifacts. The existing-contract adapter currently creates a valid `FrameObservation(status="NOT_ANALYZED", pose=None, uncertainty=1.0)` and does not supply persons/objects. This standalone unavailable result must not overwrite Antigravity's person/phone result. Merge capabilities within the existing owner; face count must never become person_count.
4. The actual `HeadPoseObservation.confidence` is a required float, and `FrameObservation` has no face-box/count/eye structure. Proposed owner patch: change confidence to `float | None = Field(default=None, ge=0.0, le=1.0)` **only after auditing consumers**, and add optional typed face/eye fields plus explicit quality/qualification metadata. Preserve old clients and normalized BoundingBox order `(ymin,xmin,ymax,xmax)`. Test null confidence throughout persistence/UI before using it. Do not insert an invented confidence to fit the current schema. No patch has been applied here.
5. Qualified direction mapping would be FORWARD -> FORWARD; LEFT/RIGHT/UP/DOWN -> LOOKING_LEFT/LOOKING_RIGHT/LOOKING_UP/LOOKING_DOWN; TILTED/UNKNOWN -> UNKNOWN. Keep eye approximation separate from head pose. Register accepted immutable model hashes with the existing analysis registry and map only supported neutral observation kinds. Temporal diagnostics here are default-off, unvalidated and cannot create discipline or high-severity alerts.
6. Face verification remains in Sprint 13 scope, but the real ReferencePort/RuntimePort are explicitly metadata-only. Authorized enrollment reference bytes/embeddings require a future owning, audited private port; do not cast metadata into images or bypass consent. Reuse the verified SFace weights for private diagnostics. The v1 public benchmark failed held-out FAR. The new v2 cohort meets empirical FAR/TAR targets but remains SECURITY_REVIEW_REQUIRED; do not retune either opened holdout. Assess rights-cleared representative reference/probe quality and fresh subject-disjoint security evidence before proposing acceptance. Current adapter produces similarity diagnostics only with no threshold or match decision.
7. PAD remains in Sprint 14 scope. Offline MiniFASNetV2 is available, class-1 is publisher bona-fide, and the returned non-bona-fide score is uncalibrated. Collect rights-cleared bona-fide/print/display/replay footage with subject/device/source-disjoint protocols. Report APCER/BPCER/ACER per attack before enabling anything. One screen-recording score is not a validated replay test.

