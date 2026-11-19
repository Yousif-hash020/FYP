# Codex facial pipeline handoff

Client date: 2026-10-30. All work is inside `ml-face-pipeline/`; Antigravity retains shared integration and Git ownership. No phone/person detector, tracker, LiveKit worker, API entrypoint, migration, frontend or application feature flag was edited. The 86 protected-file hashes match the initial baseline.

## Delivery and readiness

Independent validation is complete on four labeled benchmark cohorts. The code remains isolated; no examination feature is enabled. The full regression suite passes 95 tests, including all original 83. No neural training was performed.

| Module | Current measured result | Disposition |
| --- | --- | --- |
| Face detection | WIDER holdout F1 68.3% generally; 94.8% on the predeclared 49-image single-large-clear-face subset | Only the scoped accuracy screen passes |
| Landmarks | 507 COFW cases; eye-center NME 11.36%, failure 43.4% for the face candidate | Below declared screen |
| Head pose | 460 held-out probes, references excluded; calibrated macro F1 41.4% | Below 80% |
| Eye heuristic | Camera-fixation proxy macro F1 5.3%; direct pupil-center accuracy unmeasured | Diagnostic only |
| SFace | Weights available; TAR 99.1%, FAR 5.6% at the development threshold | Fails 1% FAR screen; disabled |
| PAD | Real CPU/CUDA inference; no admitted attack protocol | Unqualified; disabled |

The 960px/.5 face candidate improves detector recall but worsens landmark error and costs latency. The original 320px/.7 default remains unchanged. Do not adopt the larger profile as a qualified combined pipeline. The independent video measured about 35/25 FPS at 640x480 / 1280x720 with that candidate; two isolated instances measured 34 FPS aggregate. This is not 30-student capacity.

Review [independent validation](../reports/independent-v1/INDEPENDENT_VALIDATION.md), [inventory](../reports/independent-v1/qualified-model-inventory.json), [failure analysis](../reports/independent-v1/FAILURE_ANALYSIS.md), [GPU evidence](../reports/independent-v1/gpu-benchmark.json), [test log](../reports/independent-v1/regression.log) and [package evidence](../reports/independent-v1/package-build.json). Full-scope examination-qualified model inventory is empty. Prior handoff/narrative evidence is archived under handover/phase1 and reports/phase1.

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
6. Face verification remains in Sprint 13 scope, but the real ReferencePort/RuntimePort are explicitly metadata-only. Authorized enrollment reference bytes/embeddings require a future owning, audited private port; do not cast metadata into images or bypass consent. Reuse the verified SFace weights for private diagnostics. The public benchmark calibration already failed held-out FAR; do not retune that opened holdout. Assess rights-cleared representative reference/probe quality and fresh subject-disjoint security evidence before proposing acceptance. Current adapter produces similarity diagnostics only with no threshold or match decision.
7. PAD remains in Sprint 14 scope. Offline MiniFASNetV2 is available, class-1 is publisher bona-fide, and the returned non-bona-fide score is uncalibrated. Collect rights-cleared bona-fide/print/display/replay footage with subject/device/source-disjoint protocols. Report APCER/BPCER/ACER per attack before enabling anything. One screen-recording score is not a validated replay test.

## Commands and blockers

From `ml-face-pipeline`, use `../.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe`:

```powershell
& ../.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe -m pytest
& ../.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe scripts/evaluate.py --run-id nextRun
& ../apps/api/.venv/Scripts/ruff.exe check .
& ../apps/api/.venv/Scripts/ruff.exe format --check .
& ../.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe scripts/verify_bundle.py
```

Keep earlier reports; each evaluation run ID must be unique. Existing evidence is sufficient for this handoff; do not loop full suites without a new reason. Test scripts use prerecorded visual media only, never a camera or audio.

`handover/source-checksums.json` seals the owned source, configurations, tests, model cards and reports, excluding ignored build/runtime caches and the manifest itself. `verify_bundle.py` also checks available model hashes, wheel/source parity and protected owner-file hashes. A successful integrity check does not grant model acceptance.

Independent image data and SFace acquisition are now complete. Actual accuracy/security failures, benchmark scope, source/training-data rights and owning contract/reference work remain blockers. The datasets contain 1,756 image records across WIDER/Pointing04/COFW/MPIIFaceGaze; identity reuses Pointing04 rather than adding a new independent cohort. Neutral reference images are excluded from primary head/identity probe scores. The Person08 video is separate from the head-image split and has no per-frame angle labels. No output was used as ground truth.

Data/model checksums, frozen selections, declaration of metric normalization and development-only choices are in reports/independent-v1. Preserve the frozen outputs. Independent evaluator commands reject an existing result; reproduce them only in a fresh owned study copy, not by deleting accepted evidence:

```powershell
& ../.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe scripts/evaluate_independent.py --split development
& ../.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe scripts/evaluate_independent.py --split holdout
& ../.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe scripts/evaluate_components.py --task cofw --split holdout
& ../.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe scripts/evaluate_components.py --task head --split holdout
& ../.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe scripts/evaluate_components.py --task eyes --split holdout
```

The latest wheel is `.local/package/neuroproctor_face_pipeline-0.2.0-py3-none-any.whl`; exact final checksum and actual no-dependency target installation are recorded in reports/independent-v1/package-build.json. It contains no models/media/embeddings. The current constructor supports `input_size=320`,640 or960. To reproduce the face candidate, explicitly pass 960 and threshold 0.5; keep its scope and downstream failures visible. Head thresholds 15/3/20 are an unqualified development-calibrated diagnostic candidate, not application defaults. SFace CPU embedding and optional PAD CPU/CUDA forward latency are separately measured; neither is an authorized student-verification/liveness service.

No shared integration, Git write, model promotion, student capture or microphone work occurred. Model training is not warranted merely because a GPU is available. Fresh, representative development data and a pinned compatible pretrained head/gaze alternative should precede any justified weight training. The open holdouts cannot be repurposed for further threshold, crop or hyperparameter tuning. Remaining details: reports/independent-v1/REMAINING_BLOCKERS.md.
