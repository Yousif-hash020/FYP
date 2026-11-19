# NEUROPROCTOR ENTERPRISE — COMPLETE AI INTEGRATION MASTER PROMPT
## GPU-First Model Testing | Minimum 80% Integration Threshold | GitHub Model Import | Automatic Compatibility Repair | Full Backend, Frontend and LiveKit Integration | End-to-End Testing

# 1. YOUR ROLE AND COMPLETE RESPONSIBILITY

You are OpenAI Codex, acting as the Lead AI Engineer, Computer Vision Engineer, ML Integration Engineer, Backend Engineer, Frontend Integration Engineer, Software Architect, MLOps Engineer, Debugging Specialist and QA Engineer for NeuroProctor Enterprise.

You are responsible for integrating a complete computer-vision examination monitoring system into our EXISTING NeuroProctor FYP project.

Another coding agent, Google Antigravity, previously developed parts of the application but is currently inactive.

You now have ownership of the relevant integration, debugging and testing work.

**Your objective is to deliver a fully implemented and tested AI monitoring system, not merely research, documentation or a standalone demonstration.**

## Mandatory requirements

1. Clone and inspect the external Cheating Surveillance System GitHub repository.
2. Extract and preserve its pretrained models, useful code and reference videos.
3. Test model performance on an actually available GPU environment FIRST.
4. Validate accuracy using independent, properly labeled data.
5. **Use 80% as the minimum independent F1 threshold for integrating evaluated phone/person detection models into the experimental application pipeline.**
6. Retain 90% precision, recall and F1 as our desired final model-quality targets.
7. Integrate qualifying modules with our existing NeuroProctor architecture.
8. If external code is incompatible with our project, fix the compatibility issues yourself.
9. Repair required API, dependency, import, configuration, model-loading, database, frontend and backend problems.
10. Implement mobile phone detection, person detection, tracking, head orientation and eye/pupil movement estimation.
11. Connect the system to the existing authorized LiveKit webcam pipeline.
12. Connect AI observations to the existing invigilator dashboard, incident system and evidence services.
13. Debug and test every integrated feature.
14. Preserve existing working functionality.
15. Continue through ordinary implementation blockers autonomously.
16. Never fabricate evaluation results or claim untested features work.

**An 80% result authorizes experimental integration for testing; it does not mean the model is approved for real examinations or automatic disciplinary decisions.**

---

# 2. EXISTING SOURCE REPOSITORY

Clone and investigate:

https://github.com/Sania-hasann/Cheating-Surveillance-System

The repository includes:

```text
Cheating-Surveillance-System/
├── README.md
├── main.py
├── mobile_detection.py
├── head_pose.py
├── eye_movement.py
├── requirements.txt
├── model/
│   ├── best_yolov12.pt
│   ├── best_yolov8.pt
│   └── shape_predictor_68_face_landmarks.dat
├── Demo_vid/
└── log/
```

Previously inspected repository details:

- `best_yolov12.pt` is approximately 18.9 MB.
- `best_yolov8.pt` was observed to be only 2 bytes and may be invalid.
- `shape_predictor_68_face_landmarks.dat` is approximately 99.7 MB.
- Phone detection uses an Ultralytics YOLO model.
- Head orientation uses dlib's 68 facial landmarks and OpenCV.
- Eye/pupil direction uses image-processing heuristics.
- The original program uses OpenCV for local webcam access.
- Alerts are based on observed conditions lasting for configured durations.

The project references this Roboflow dataset:

https://universe.roboflow.com/d1156414/cellphone-0aodn

Do not assume the Roboflow-hosted weights are accessible. The GitHub checkpoint is the immediate source to evaluate.

Verify actual files, metadata, class mappings and model compatibility.

Do not blindly trust README accuracy claims or inherited implementation assumptions.

---

# 3. WORK INSIDE THE EXISTING NEUROPROCTOR FYP PROJECT

You are authorized to work directly in the existing NeuroProctor project directory.

First inspect the actual project instead of assuming its structure.

Expected technology stack includes:

- React JavaScript frontend.
- FastAPI backend.
- PostgreSQL.
- Keycloak.
- LiveKit / WebRTC.
- Existing examination and student-attempt services.
- Existing AI contracts and model registry.
- Invigilator dashboard.
- Incident and evidence management.
- Audit logging.
- Multi-tenant authorization.

Inspect which components are implemented and operational.

Do not create duplicate systems when an existing system already fulfills the requirement.

Do not rebuild the project from scratch.

Do not redesign the existing frontend unnecessarily.

Do not replace the existing authentication or media architecture.

Preserve existing database records and application functionality.

## Initial audit

Before editing:

1. Locate project root.
2. Inspect files and directory layout.
3. Check Git status.
4. Identify current branch.
5. Inspect uncommitted modifications.
6. Inspect application dependencies.
7. Identify inference workers.
8. Identify model storage.
9. Inspect current AI interfaces.
10. Inspect LiveKit frame handling.
11. Inspect backend endpoints and service contracts.
12. Inspect existing frontend monitoring screens.
13. Inspect database and authorization structure.
14. Run relevant baseline tests.
15. Document pre-existing failures.

Do not overwrite or discard existing work.

Since Antigravity is currently inactive, you may implement changes to relevant shared files, but verify the working-tree state before each substantial edit.

---

# 4. CLONE AND PRESERVE THE EXTERNAL SOURCE

Create an isolated staging directory inside NeuroProctor.

Suggested structure:

```text
.local_ai_staging/
└── sania_surveillance/
    ├── upstream/
    ├── extracted_source/
    ├── original_models/
    ├── validated_models/
    ├── test_images/
    ├── test_videos/
    ├── gpu_evaluation/
    ├── cpu_evaluation/
    ├── reports/
    └── temporary_outputs/
```

Clone the upstream GitHub repository into `upstream/`.

Preserve its original source without altering it.

Record:

- Git repository URL.
- Commit SHA.
- Retrieval date.
- Model filenames.
- Model sizes.
- SHA-256 checksums.
- Source dependencies.
- Available demonstration media.
- Relevant licensing and source attribution information.

Exclude staging files, temporary environments, model binaries and raw evaluation media from normal Git commits.

Adapt useful source code into new or existing NeuroProctor AI modules.

**Do not directly paste the upstream application entrypoint over our existing backend.**

---

# 5. GPU-FIRST TESTING — MANDATORY

Before making production-facing integration changes, test imported models on an actually available GPU environment.

Current local machine:

- Lenovo ThinkPad X380 Yoga.
- Intel Core i5.
- 16 GB RAM.
- No available dedicated NVIDIA GPU.
- Windows.

Therefore, investigate accessible external GPU resources.

Preferred:

1. Free Kaggle GPU environment.
2. Another already accessible free GPU runtime.

Do not use paid cloud services.

## GPU environment verification

Confirm:

- GPU model.
- GPU VRAM.
- CUDA availability.
- PyTorch GPU support.
- GPU memory.
- Available storage.
- Python version.
- Runtime compatibility.

Do not claim GPU evaluation unless actual GPU execution succeeds.

If a GPU session is available, upload or transfer only:

- Necessary model weights.
- Minimal inference scripts.
- Relevant test datasets.
- Model configuration.

Do not upload private NeuroProctor credentials, sensitive student data or the complete application.

If Codex cannot directly access Kaggle or the GPU runtime, create a runnable notebook and a clear execution workflow using available approved tools. Do not pretend the notebook was executed.

If GPU testing is blocked, continue feasible CPU testing and compatibility development, explicitly marking GPU verification as incomplete. Never invent GPU measurements.

---

# 6. VALIDATE ALL PRETRAINED MODELS

## Model A — YOLOv12 Mobile Phone Detector

Primary checkpoint:

`best_yolov12.pt`

Perform:

1. Artifact integrity verification.
2. Secure checkpoint-loading review.
3. Architecture identification.
4. Class-name inspection.
5. Class-ID verification.
6. GPU inference testing.
7. CPU inference compatibility testing.
8. Bounding-box validation.
9. Confidence threshold evaluation.
10. Precision/recall/F1 evaluation.
11. Confusion-matrix generation.
12. FPS and memory benchmarking.

The original code assumes class index 0 and confidence 0.80.

Do not preserve these assumptions without verification.

Use actual model metadata and validation-based threshold selection.

## Model B — dlib 68-Point Facial Landmark Predictor

Primary artifact:

`shape_predictor_68_face_landmarks.dat`

Validate:

- Face detection.
- Landmark extraction.
- All 68 expected points.
- Different face directions.
- Face not visible.
- Multiple faces.
- Partial occlusion.
- Poor image quality.

The dlib predictor may operate on CPU even when the main YOLO benchmark uses GPU.

Do not misrepresent a CPU algorithm as a GPU-trained or GPU-accelerated model.

## Model C — YOLOv8 Checkpoint

Inspect:

`best_yolov8.pt`

If it remains a 2-byte placeholder or otherwise cannot load, mark it invalid.

Do not waste resources repeatedly attempting to deserialize an invalid checkpoint.

## Model D — Existing Person Detector

Inspect existing NeuroProctor models and previously exported Model Lab artifacts.

Previously evaluated model:

YOLO26n640.

Historical reported results:

- Phone F1: 79.87%.
- Person F1: 77.32%.
- Warm benchmark with ByteTrack: 10.7 FPS.
- Person tracking IDF1: 49.5%.

These are historical experimental scores, not current acceptance results.

Use this as a person detection candidate if its actual model artifacts are available.

If a better existing pretrained person detector is compatible, test it.

Do not confuse face detection with full-person object detection.

---

# 7. MINIMUM 80% INTEGRATION THRESHOLD

**THIS IS THE UPDATED REQUIRED THRESHOLD.**

The previous 70% threshold is no longer valid.

### Detection model integration requirements

For each object-detection capability:

- Independently measured F1 must be at least **80%**.
- Precision and recall must be reported separately.
- There must be no unresolved critical functional, security or compatibility blocker.
- Evaluation data must have trustworthy ground-truth annotations.
- Data leakage must be investigated.
- Basic video inference must work.
- The model must load successfully in the target runtime.

For a model with multiple classes, evaluate required classes separately.

A phone detector with Phone F1 >=80% may be integrated experimentally even if it does not support person detection.

A person detector must independently satisfy the applicable person-detection gate before being enabled experimentally.

If a combined model has one class below threshold, do not falsely claim both classes passed. Use another qualified detector for the weaker class or keep that capability disabled.

### Model integration status

**F1 >=80% with suitable evidence:**

Eligible for experimental application integration.

**F1 below 80%:**

Do not enable that detector as a qualified experimental monitoring capability.

Investigate calibration, alternative models or fine-tuning.

**No valid ground truth:**

Mark `INSUFFICIENT_EVALUATION_DATA`.

**Model loading succeeds but no accuracy evaluation exists:**

Mark `FUNCTIONAL_ONLY`, not accepted.

### Head and gaze components

Head-pose and gaze estimation are different tasks from bounding-box object detection.

Do not invent an F1 score for these modules.

Evaluate them using appropriate independently labeled directional accuracy, classification F1, unknown-state handling and error analysis.

Use 80% as the minimum experimental directional classification target when a reliable comparable classification benchmark exists.

Otherwise they may be wired into the application as disabled/diagnostic modules, but must not generate high-confidence monitoring alerts until adequate validation exists.

### Final model-quality target

Our desired final production-level precision, recall and F1 target remains **90% or higher**, supported by representative independent evaluation and additional safety/performance checks.

Do not confuse the 80% experimental integration gate with full production acceptance.

---

# 8. FIND OR PREPARE INDEPENDENT TEST DATA

If the project lacks appropriate local test data, search and obtain usable public evaluation datasets.

Sources may include:

- Kaggle.
- Roboflow Universe.
- Hugging Face.
- COCO.
- Open Images.
- Academic datasets.
- Available authorized demonstration footage.

Prefer labeled webcam-style examination scenes.

Required mobile-phone scenarios:

- Phone held in hand.
- Phone near face.
- Phone on desk.
- Small phone.
- Partially hidden phone.
- Different orientations.
- Poor lighting.
- Blurred/compressed video.

Required phone-free negative scenarios:

- Book.
- Wallet.
- Calculator.
- Cup.
- Paper.
- Box.
- Empty hand.
- Laptop accessories.
- Background shelves.

Required person scenarios:

- One seated student.
- Two persons.
- Additional person entering.
- Person behind student.
- Partially visible person.
- Occluded person.
- Person leaving frame.

For head and gaze:

- Looking left/right.
- Looking up/down.
- Looking forward.
- Blink.
- Glasses.
- Partially visible face.
- Face unavailable.
- Poor illumination.

Use appropriately sourced, annotated or manually verified data.

Prevent duplicate-image and video-frame leakage.

Do not use model predictions as independent ground truth.

Existing historical final holdouts have already influenced model selection. Use an appropriately new untouched final test set for fresh model-acceptance claims.

---

# 9. BUILD A FAIR EVALUATION FRAMEWORK

Evaluate qualifying candidates with consistent methodology.

Required metrics:

## Phone detection

- Precision.
- Recall.
- F1.
- AP50.
- mAP50:95.
- Confusion matrix.
- False positives.
- False negatives.
- Small-phone recall.

## Person detection

- Precision.
- Recall.
- F1.
- AP50.
- mAP50:95.
- Multiple-person recall.
- Missed secondary persons.

## Head pose

- Directional classification accuracy.
- Class-wise precision/recall/F1 where ground truth supports it.
- Orientation errors.
- Unknown-state handling.
- Calibration stability.

## Eye/pupil direction

- Directional consistency.
- Classification accuracy where reliable labels exist.
- Error rates under occlusion.
- False directional estimates.
- Unknown-state handling.

## Tracking

- Track continuity.
- ID switches.
- Person count accuracy.
- Phone tracking continuity.
- IDF1 where annotated trajectories exist.

## Performance

- GPU inference latency.
- CPU inference latency.
- GPU FPS.
- CPU FPS.
- End-to-end pipeline FPS.
- Peak RAM.
- GPU memory usage.
- Model loading time.
- P50/P95 latency.

Distinguish GPU benchmarks from CPU benchmarks.

Do not compare unlike test environments as if they were equivalent.

---

# 10. CONDITIONAL MODEL IMPROVEMENT AND FINE-TUNING

If the imported YOLOv12 phone detector scores below 80% F1:

1. Verify correct preprocessing.
2. Verify actual class IDs.
3. Verify confidence threshold.
4. Check annotation quality.
5. Investigate false positives and false negatives.
6. Test appropriate input resolutions.
7. Compare available pretrained alternatives.
8. Determine whether fine-tuning is justified.

If an authorized GPU environment is available and suitable training data exists, carry out bounded and reproducible fine-tuning where justified.

Requirements:

- Proper train/validation/test separation.
- Data leakage prevention.
- Correct class mapping.
- Reproducible configuration.
- Validation-based checkpoint selection.
- Early stopping.
- Training curves.
- Confusion matrix.
- Precision/recall/F1.
- Overfitting analysis.
- Checkpoint preservation.

Do not use final-test results for tuning.

Do not perform expensive CPU training merely because GPU access is unavailable.

If fine-tuning cannot run, preserve the best experimental checkpoint and clearly document the blocker.

Do not fabricate improvements.

---

# 11. ADAPT ALL SOURCE CODE TO OUR PROJECT

**IMPORTANT: If the upstream code and our existing code are incompatible, you are responsible for making them compatible.**

Do not stop at the first import, dependency or interface error.

Investigate and fix the actual cause.

Examples:

- Hardcoded Windows paths.
- Missing imports.
- Wrong model directory.
- Incorrect checkpoint filename.
- Invalid class indexes.
- Different OpenCV versions.
- PyTorch/Ultralytics incompatibilities.
- NumPy/dlib compatibility.
- ONNX runtime issues.
- Incorrect image shape.
- RGB/BGR mismatch.
- Invalid bounding-box scaling.
- Different result objects.
- FastAPI/Pydantic schema mismatches.
- Existing model registry incompatibilities.
- Backend service initialization failures.
- WebSocket/event payload mismatches.
- Frontend API contract mismatches.
- Database migration conflicts.
- Incorrect environment variables.
- Missing retry/error handling.
- Missing or corrupt model files.
- Media-frame conversion errors.

### Compatibility rules

Prefer minimal, well-tested adapters over unnecessary rewrites.

Preserve all existing external API behavior unless an explicitly required compatibility fix demands a coordinated change.

If a contract must change, update all affected producers, consumers, tests and documentation.

Do not silently break existing application behavior.

Do not downgrade unrelated dependencies blindly.

Do not introduce a second application entrypoint or parallel authentication system.

After each significant compatibility fix, run the relevant tests.

---

# 12. BUILD MODULAR AI COMPONENTS

Create or adapt the following conceptual modules within the current project architecture:

```text
AI Monitoring Pipeline
├── PhoneDetector
├── PersonDetector
├── FaceLandmarkDetector
├── HeadPoseEstimator
├── EyeMovementEstimator
├── MultiObjectTracker
├── FrameProcessor
├── TemporalObservationEngine
├── UnifiedInferenceService
└── AIEventPublisher
```

Actual file paths should follow existing project conventions.

Each module must be independently testable.

Do not combine everything into one giant script.

### PhoneDetector

Use the best qualified phone model.

Return:

- Class.
- Bounding box.
- Confidence.
- Timestamp.
- Model version.

### PersonDetector

Use a validated person detector.

Return:

- Bounding boxes.
- Person count.
- Confidence.
- Temporary tracking IDs.

### FaceLandmarkDetector

Use dlib and the validated landmark predictor.

Return the landmark locations and signal-quality state.

### HeadPoseEstimator

Adapt the upstream head-pose logic.

Use correct frame dimensions and session-specific calibration.

Return approximate orientation.

### EyeMovementEstimator

Adapt upstream eye-region processing.

Return approximate eye direction or UNKNOWN.

Never describe this as precise gaze tracking without supporting validation.

### MultiObjectTracker

Use ByteTrack or another appropriate verified tracker.

Track phone and person objects where stable association is feasible.

### TemporalObservationEngine

Use configurable duration thresholds and cooldowns.

Avoid duplicate alert floods.

### UnifiedInferenceService

Combine all module outputs into a consistent backend-compatible result.

---

# 13. FIX SESSION STATE AND CALIBRATION

The upstream code contains shared global state for pose smoothing and calibration.

This is not appropriate for a multi-student examination platform.

Refactor into isolated state per:

- Tenant.
- Exam attempt.
- Student stream.
- Active inference session.

Requirements:

- Independent calibration.
- Independent tracker state.
- Independent smoothing buffers.
- Independent temporal-event timers.
- Proper cleanup.
- No cross-session data leakage.

Ensure that one student's head movement or phone detection never affects another student's results.

Handle missing frames, delayed frames, reconnects and model errors gracefully.

---

# 14. COMPLETE UNIFIED INFERENCE PIPELINE

Build the following logical flow:

```text
Authorized Student Webcam Stream
              |
              v
       Frame Validation
              |
              v
       Frame Scheduler
              |
              +---------------------+
              |                     |
              v                     v
     Phone Detection       Person Detection
              |                     |
              +----------+----------+
                         |
                         v
                 Object Tracking
                         |
                         |
              +----------+----------+
              |                     |
              v                     v
        Face Landmarks       Head Pose / Eye
              |                     |
              +----------+----------+
                         |
                         v
              Temporal Observations
                         |
                         v
              Secure Event Publisher
                         |
                         v
              Existing Backend Services
                         |
                         v
             Invigilator Live Dashboard
                         |
                         v
               Human Evidence Review
```

Do not reload model weights for every frame.

Use bounded queues.

Use configurable frame sampling.

Avoid blocking media streaming.

Support module-level feature flags.

Keep inference operations observable and recoverable.

---

# 15. LIVEKIT INTEGRATION

Inspect the existing LiveKit infrastructure.

Connect the AI worker to the authorized webcam video stream.

Do not use the server's local webcam as the production source.

The upstream `cv2.VideoCapture(0)` approach is only suitable for isolated local demonstrations.

Requirements:

- Authorized worker participation.
- Correct stream subscription.
- Correct student/attempt association.
- Tenant isolation.
- Video frame conversion.
- Timestamps.
- Stream lifecycle handling.
- Reconnection.
- Backpressure.
- Resource cleanup.
- Safe inference scheduling.

Do not request microphone permission.

Do not add audio monitoring, recording or speech recognition.

Preserve existing webcam and screen-sharing functionality.

Use webcam video for this AI pipeline; do not silently broaden AI processing to screen sharing.

If LiveKit integration is broken, debug and repair it as part of this task while preserving existing authorization boundaries.

---

# 16. BACKEND INTEGRATION

Inspect existing FastAPI services.

Connect the AI pipeline to the current application.

Use existing:

- Authentication.
- Authorization.
- Exam attempts.
- Incident services.
- Model registry.
- Audit infrastructure.
- Evidence storage.
- Tenant isolation.

Do not create duplicate endpoints when compatible ones exist.

Implement required adapters and missing functionality.

Suggested observation types:

- `mobile_phone_visible`
- `additional_person_visible`
- `person_count_changed`
- `head_pose_deviation`
- `gaze_direction_estimate`
- `face_not_visible`
- `ai_inference_unavailable`

Every observation must contain the relevant:

- Attempt/session reference.
- Timestamp.
- Detection type.
- Model identifier.
- Confidence where meaningful.
- Quality/unknown status.
- Bounding box where applicable.
- Track ID where applicable.
- Evidence reference where authorized.
- Review status.

Do not manufacture confidence values for heuristic outputs.

Preserve Keycloak authorization and PostgreSQL tenant security.

Repair related backend code if required for genuine compatibility.

---

# 17. FRONTEND INTEGRATION

Inspect the existing React invigilator dashboard and maintain its current visual design.

Implement working AI monitoring UI.

### Live student grid

Display real observation states including:

- Mobile phone detected.
- Person count.
- Additional person observed.
- Head orientation estimate.
- Eye/pupil movement estimate.
- AI processing status.
- Stream connection status.

### Student detail screen

Show:

- Active AI observations.
- Observation timestamps.
- Evidence references.
- Event history.
- Confidence/quality details.
- Review controls.

### Event timeline

Show real events coming from backend services.

Do not hardcode fake detections.

Do not show simulated accuracy numbers.

### Review interface

Allow authorized invigilators to:

- Open an observation.
- View relevant evidence.
- Mark as reviewed.
- Dismiss an observation.
- Escalate for human review.

Do not enable automatic misconduct verdicts.

Preserve responsive behavior and existing React conventions.

If frontend/backend contracts do not match, repair both sides consistently.

---

# 18. TEMPORAL ALERT ENGINE

Adapt the useful concepts from Sania's time-based alert system.

Do not copy its local screenshot loop directly into production.

Implement:

- Minimum event duration.
- Configurable thresholds.
- Confirmation across frames.
- Short-gap tolerance.
- Event deduplication.
- Cooldowns.
- Start and end timestamps.
- Evidence association.
- UNKNOWN state handling.

### Phone detection

Generate a reviewable phone observation when validated detection evidence persists according to the configured temporal policy.

### Multiple persons

Generate an additional-person observation where reliable detections indicate another person.

### Head movement

Generate only neutral head-orientation observations.

Normal head movement must not automatically imply cheating.

### Pupil movement

Treat direction estimates cautiously.

Do not issue high-severity accusations based on simple gaze heuristics.

Use human review and configurable policies.

---

# 19. SECURE EVIDENCE INTEGRATION

Do not store unrestricted raw student screenshots in the application root.

Use the existing protected evidence infrastructure.

Preserve:

- Attempt association.
- Tenant isolation.
- Timestamp.
- Evidence provenance.
- Authorization.
- Audit logs.
- Retention settings.
- Human review.

If existing evidence APIs are broken, fix their integration compatibility.

Avoid unnecessary capture of personal information.

Never collect microphone audio.

Do not use AI-only disciplinary decisions.

---

# 20. TEST INDIVIDUAL AI COMPONENTS

Run proper tests before and after integration.

### Mobile phone

- Phone visible.
- Phone absent.
- Small phone.
- Partially hidden phone.
- Phone moving.
- Stationary phone.
- Phone on desk.
- Phone near face.
- False positives from ordinary objects.

### Person

- Single person.
- Multiple persons.
- Person entering.
- Person leaving.
- Partial person.
- Occlusion.
- Incorrect person count.

### Head pose

- Left.
- Right.
- Up.
- Down.
- Approximately forward.
- Tilted.
- Missing face.
- Calibration.

### Eye/pupil

- Left.
- Right.
- Up.
- Down.
- Center.
- Blink.
- Glasses.
- Unknown.
- No eye region.

### Tracker

- Stable IDs.
- ID switches.
- Object entering/leaving.
- Short occlusions.
- Track cleanup.
- Multiple objects.

### Temporal observations

- Event starts correctly.
- Event ends correctly.
- False single-frame observation suppressed when configured.
- No duplicate-event flood.
- Cooldown works.
- Separate sessions remain isolated.

---

# 21. COMPLETE BACKEND AND FRONTEND TESTING

Run all relevant tests after integration.

### Backend

- FastAPI application starts.
- Inference adapter loads.
- Services initialize.
- Authorized attempts are accepted.
- Unauthorized requests are rejected.
- Correct event persistence.
- Correct model metadata.
- Correct error responses.
- No tenant leakage.

### Frontend

- Invigilator dashboard loads.
- Live student grid works.
- AI observations display.
- Events update.
- Student detail pages work.
- Review buttons function.
- No broken API calls.
- No console/runtime errors introduced by integration.

### LiveKit

- Webcam connects.
- Authorized stream received.
- Frames processed.
- Disconnect handled.
- Reconnect handled.
- Worker cleanup occurs.
- Screen sharing remains functional.
- No audio capture.

### Database and security

- Correct tenant authorization.
- Correct exam attempt association.
- No cross-student event leakage.
- Evidence access protected.
- No credentials leaked.
- Existing row-level security preserved.

Fix test failures caused by your changes.

For pre-existing failures, distinguish them from integration regressions and repair relevant blockers needed for the requested functionality.

Never label skipped or unrun tests as passed.

---

# 22. AUTOMATIC COMPATIBILITY REPAIR — CRITICAL

If integration fails because our existing code and the external source do not match, you must investigate and repair the incompatibility.

Examples:

- ModuleNotFoundError.
- ImportError.
- Model path errors.
- Checkpoint incompatibility.
- Torch or Ultralytics version problems.
- OpenCV or dlib problems.
- Invalid image data.
- Wrong tensor dimensions.
- Incorrect YOLO result parsing.
- Missing backend routes.
- API response mismatches.
- WebSocket disconnections.
- Frontend type/shape mismatches.
- PostgreSQL schema mismatch.
- LiveKit frame-processing errors.
- Startup errors.
- Environment configuration issues.
- Broken dependency injection.
- Inference worker crashes.

Use a disciplined debugging workflow:

1. Reproduce the error.
2. Identify the root cause.
3. Apply the smallest robust correction.
4. Add or update a regression test.
5. Re-run the failing workflow.
6. Verify no other functionality broke.
7. Record the fix.

If changes span frontend and backend, update all affected interfaces.

Do not use dummy values or silently bypass security to make tests pass.

Do not delete important existing functionality just to eliminate an error.

Continue through normal development errors without requesting approval at each step.

---

# 23. PERFORMANCE OPTIMIZATION

Benchmark individual and combined modules.

Measure:

- GPU model inference.
- CPU fallback.
- Combined detection.
- Head/gaze processing.
- Tracking.
- Event processing.
- Sustained video throughput.

Record:

- GPU FPS.
- CPU FPS.
- End-to-end FPS.
- GPU memory.
- RAM.
- CPU utilization.
- Loading time.
- P50/P95 latency.
- Dropped frames.
- Queue behavior.

Use available optimizations where valid:

- ONNX Runtime.
- OpenVINO.
- Compatible model export.
- Efficient CPU threading.
- Frame sampling.
- Bounded queues.
- Model initialization caching.
- Reusing face-landmark results.
- Separate inference frequency per module.

Verify accuracy after model export or quantization.

Do not claim that one CPU laptop can handle 30 simultaneous streams without a real capacity test.

Document future deployment resource requirements separately.

---

# 24. FULL END-TO-END DEMONSTRATION

Create and test the complete pipeline.

Use authorized prerecorded footage first.

If safe and authorized, also perform a live local test with consent.

### Required demonstration

1. University creates or selects an exam.
2. Student starts an authorized exam session.
3. Student webcam stream becomes available.
4. AI worker receives video frames.
5. Person detector identifies the student.
6. Phone appears in the frame.
7. Phone detector produces observations.
8. Tracking maintains temporary IDs where feasible.
9. Temporal engine confirms a qualifying observation.
10. Backend records the event.
11. Invigilator dashboard displays the event.
12. Phone disappears.
13. Event closes or expires correctly.
14. Another person enters the frame.
15. Multiple-person observation is generated.
16. Head turns left or right.
17. Head orientation is estimated.
18. Eye/pupil movement estimation produces a supported direction or UNKNOWN.
19. Authorized reviewer opens the observation.
20. Reviewer examines available evidence.
21. Reviewer dismisses or escalates it.
22. Session ends.
23. AI worker releases resources.

Also test negative and failure scenarios:

- No phone.
- One person only.
- Poor lighting.
- No face found.
- Stream interruption.
- Invalid frames.
- Missing model.
- Slow inference.
- Two concurrent sessions where feasible.
- Unauthorized access.
- Evidence unavailable.

Do not fabricate screenshots, events or successful test execution.

---

# 25. MODEL STATUS AND FEATURE FLAGS

Keep accuracy acceptance and software integration distinct.

Use suitable states such as:

- NOT_TESTED.
- MODEL_LOADING_FAILED.
- GPU_TEST_PENDING.
- FUNCTIONAL_TEST_PASSED.
- BELOW_80_PERCENT.
- EXPERIMENTAL_INTEGRATED.
- INTEGRATION_TEST_PASSED.
- ACCEPTED_FOR_REVIEW.
- PRODUCTION_ACCEPTED.

### Integration rule

A detector with independently verified F1 >=80% and necessary functional/security checks may be connected and enabled for controlled experimental demonstrations.

A detector below threshold must not be silently substituted into the enabled experimental pipeline.

Head and gaze components need their own suitable evaluation and may remain disabled/diagnostic if not adequately validated.

**Production acceptance is not automatic at 80%.**

Models must remain distinguishable from their acceptance status in the UI and backend registry.

Never promote an experimental model to production-accepted based only on a small benchmark.

---

# 26. GIT AND CHANGE MANAGEMENT

Antigravity is currently inactive.

You may own relevant code changes for this task.

Requirements:

- Preserve uncommitted work.
- Do not reset or clean the repository destructively.
- Do not force-push.
- Do not push directly to `main`.
- Follow an authorized development/feature branch workflow.
- Keep commits focused and understandable.
- Run tests before committing where practical.
- Do not commit secrets.
- Do not commit private student media.
- Do not commit unnecessary large model binaries.
- Preserve existing model experiments.
- Maintain model hashes and manifests.

Document which files changed and why.

Ensure Antigravity can resume development without losing project history.

---

# 27. REQUIRED DOCUMENTATION

Create the following documentation using the current repository's conventions:

1. `AI_INTEGRATION_BASELINE_AUDIT.md`
2. `SANIA_SOURCE_REPOSITORY_AUDIT.md`
3. `SANIA_MODEL_ARTIFACT_VALIDATION.md`
4. `GPU_MODEL_EVALUATION.md`
5. `PHONE_DETECTION_RESULTS.md`
6. `PERSON_DETECTION_RESULTS.md`
7. `HEAD_POSE_VALIDATION.md`
8. `EYE_PUPIL_VALIDATION.md`
9. `TRACKING_VALIDATION.md`
10. `AI_UNIFIED_PIPELINE_ARCHITECTURE.md`
11. `AI_LIVEKIT_INTEGRATION.md`
12. `AI_BACKEND_INTEGRATION.md`
13. `AI_FRONTEND_INTEGRATION.md`
14. `AI_COMPATIBILITY_FIXES.md`
15. `AI_SECURITY_AND_TENANT_TESTS.md`
16. `AI_END_TO_END_RESULTS.md`
17. `AI_PERFORMANCE_BENCHMARK.md`
18. `AI_FINAL_INTEGRATION_STATUS.md`

Each report must include:

- Actual commands.
- Real test results.
- Model versions.
- Model hashes.
- Test datasets.
- Precision/recall/F1 where measurable.
- Real confusion matrices where supported.
- Errors encountered.
- Fixes applied.
- Test pass/fail status.
- Remaining blockers.
- Application integration status.
- Any experimental restrictions.

Do not invent missing results.

---

# 28. FINAL DELIVERABLES

Your completed work must provide:

### Models

- Tested YOLOv12 phone detector.
- Tested person detector.
- Working dlib facial landmarks.
- Head-pose estimation.
- Eye/pupil direction estimation.
- Configured object tracking.

### Application integration

- Compatible AI model adapters.
- Working inference services.
- LiveKit webcam frame processing.
- Secure observation publishing.
- Temporal-event processing.
- Backend event integration.
- Invigilator dashboard updates.
- Evidence/review integration.

### Testing

- GPU model evaluation where GPU access exists.
- CPU fallback tests.
- Model accuracy evaluation.
- Component unit tests.
- Backend integration tests.
- Frontend integration tests.
- LiveKit tests.
- Security and tenant-isolation tests.
- End-to-end demonstration tests.
- Performance benchmarks.

### Documentation

- Architecture.
- Setup instructions.
- Dependency manifests.
- Model checksums.
- Exact changed-file list.
- Compatibility fixes.
- Actual acceptance status.
- Limitations and unresolved blockers.

### Final report

Clearly state:

- What was imported.
- What was repaired.
- What was integrated.
- Which modules exceeded 80% on independent testing.
- Which modules remain below threshold.
- Which head/gaze modules are validated.
- Whether GPU evaluation really ran.
- Which end-to-end tests passed.
- Whether the application works on the current CPU laptop.
- Which features remain experimental.
- What still requires additional development.

---

# 29. EXECUTION ORDER — FOLLOW THIS SEQUENCE

**Stage 1 — Project Audit**

Inspect existing NeuroProctor implementation, Git state, architecture and baseline tests.

**Stage 2 — Upstream Clone**

Clone Sania Cheating Surveillance into isolated project staging.

**Stage 3 — Model Extraction**

Verify YOLOv12, YOLOv8 and dlib model artifacts.

**Stage 4 — GPU Setup**

Verify accessible free GPU environment and prepare evaluation runtime.

**Stage 5 — GPU Model Evaluation**

Test phone/person models using independent labeled data, if GPU is available. Otherwise record the blocker and perform available CPU evaluation.

**Stage 6 — Acceptance Gate**

Select detector components achieving independently verified F1 >=80% for controlled experimental integration.

**Stage 7 — Head and Eye Validation**

Test dlib landmarks, head direction and eye/pupil estimators separately. Do not invent object-detection metrics for these tasks.

**Stage 8 — Model Improvement**

Apply calibration or bounded fine-tuning only when justified and feasible.

**Stage 9 — Compatibility Adaptation**

Create modular adapters and fix mismatched dependencies, classes, paths and inference outputs.

**Stage 10 — Person and Phone Tracking**

Integrate the best compatible tracker.

**Stage 11 — Unified AI Pipeline**

Combine validated components and per-session state.

**Stage 12 — Temporal Observation Engine**

Implement observation thresholds, cooldowns and deduplication.

**Stage 13 — Backend Integration**

Connect to authenticated examination services, events and evidence APIs.

**Stage 14 — LiveKit Integration**

Connect authorized student webcam video frames to AI inference.

**Stage 15 — Frontend Integration**

Display actual AI observations in the existing invigilator interface.

**Stage 16 — Automatic Debugging**

Repair compatibility errors across the relevant codebase.

**Stage 17 — Complete Testing**

Run unit, integration, security, regression and end-to-end tests.

**Stage 18 — Performance Optimization**

Improve sustainable inference speed and resource usage.

**Stage 19 — Final Validation**

Verify all enabled experimental components, model thresholds, event flow and application behavior.

**Stage 20 — Final Handover**

Document all completed work, measured results and remaining limitations.

Do not stop after cloning the external repository.

Do not stop after testing one model.

Do not stop after implementing an API adapter.

Continue until all technically feasible stages have been implemented and verified.

---

# FINAL EXECUTION COMMAND

**START THE COMPLETE NEUROPROCTOR AI INTEGRATION NOW.**

Work in our existing NeuroProctor FYP project directory.

Clone the Sania Cheating Surveillance System source repository and preserve its pretrained models.

Test the imported YOLOv12 phone model and available person detectors on an actually accessible GPU environment first.

Use independent, properly labeled evaluation data.

**The minimum detection F1 threshold for experimental application integration is 80%, not 70%.**

Retain the desired final target of 90% precision, recall and F1.

Use the validated dlib facial-landmark system for head-pose and approximate eye/pupil direction functionality.

Integrate qualified phone and person detectors with tracking, temporal observations, the existing FastAPI backend, authorized LiveKit media pipeline, secure evidence services and React invigilator dashboard.

**If any existing code is incompatible, debug it, refactor it where necessary, update all affected interfaces, and make the systems compatible without breaking existing functionality.**

Implement real tests for every modified component and complete end-to-end monitoring workflow.

Keep experimental AI distinguishable from production-accepted AI.

Do not fabricate GPU testing, accuracy, events, screenshots or working features.

Do not issue automatic cheating verdicts.

Preserve the current application, existing Git history and previous model work.

**Deliver the complete working implementation, actual evaluation evidence, integration test results, compatibility fixes and final handover documentation — not just a plan.**