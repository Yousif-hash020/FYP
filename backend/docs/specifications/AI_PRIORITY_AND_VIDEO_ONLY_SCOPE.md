# NEUROPROCTOR ENTERPRISE — PRIORITIZE AI MODEL TRAINING, PARALLEL DEVELOPMENT AND REMOVE MICROPHONE FEATURES

## CRITICAL NEW INSTRUCTIONS

You are continuing development of NeuroProctor Enterprise.

The existing master project handover, approved 25-sprint roadmap, security architecture and model acceptance requirements remain valid, except for the explicit changes in this message.

**NEW PRIORITIES:**

1. Immediately prioritize real AI model training.
2. Continue implementing the remaining software sprints in parallel.
3. Remove microphone and audio-related application features.
4. Preserve all completed functionality unrelated to audio.
5. Maintain comprehensive sprint, model and technical documentation.
6. Do not mark any model accepted until independent evaluation passes all applicable requirements.

These instructions supersede previous scheduling priorities and microphone requirements.

---

# PART 1 — CURRENT VERIFIED ML STATUS

The latest repository inspection reports:

- Zero AI models trained.
- Zero models evaluated.
- Zero models accepted.
- No actual model checkpoints available.
- No datasets available in the checked workspace locations.
- Model registry and validation contracts already implemented.
- Hardware preflight already implemented.
- PyTorch, NumPy, ONNX Runtime and Ultralytics absent from the API environment.
- NVIDIA GTX 1650 Ti with 4 GB dedicated VRAM.
- Approximately 32 GB system RAM.
- Available SSD partitions with roughly 60 GB and 120 GB free.

**Do not repeat completed model registry and contract work unnecessarily.**

The absence of machine learning packages from the API environment must not prevent training.

Create an isolated ML training environment with only compatible required dependencies.

Do not install the entire ML training stack into the production API environment.

---

# PART 2 — AI MODEL TRAINING IS NOW THE HIGHEST PRIORITY

**Start AI infrastructure preparation and the first real model-training pipeline immediately.**

Do not wait for Sprint 14, Sprint 15 or the completion of all remaining application sprints.

The software platform and the AI training program must progress as two coordinated workstreams.

## Workstream A — AI Training (Priority P0)

This workstream receives the highest priority.

### Stage A1 — Local GPU training environment

Verify:

- NVIDIA GPU and driver.
- Dedicated VRAM.
- CUDA compatibility.
- Python compatibility.
- Appropriate PyTorch build.
- GPU memory limits.
- Available storage.
- Required ML libraries.

Create an isolated, reproducible Python training environment.

Install only required compatible dependencies.

Record installed versions, installation commands and verification results.

Prefer the SSD partition with approximately 120 GB free for datasets, checkpoints and experiments.

Avoid unnecessary large downloads and incompatible package upgrades.

### Stage A2 — Fresh dataset acquisition

Old Kaggle models and datasets are unavailable.

Use new datasets from verified, legally usable sources.

For each dataset, investigate:

- Official source.
- License.
- Image/video count.
- Annotation quality.
- Positive and negative examples.
- Webcam relevance.
- Available resolutions.
- Class distributions.
- Suitability for local GPU training.

Do not blindly trust supposedly clean datasets.

Implement reproducible cleaning, annotation auditing, duplicate detection, preprocessing and leakage-safe splitting.

Prioritize webcam-relevant images, including challenging real-world conditions.

### Stage A3 — Train the first model

**Start with Mobile Phone Detection.**

This is the first AI model to train and evaluate.

Choose a suitable lightweight pretrained detector based on measured compatibility and suitability.

Benchmark practical options such as compact YOLO-family models where licensing permits.

Optimize training for 4 GB dedicated VRAM.

Implement:

- GPU-compatible training.
- Configurable image size.
- Memory-aware batch size.
- Stable mixed precision when supported.
- Checkpoint saving.
- Automatic checkpoint recovery.
- Early stopping.
- Learning-rate scheduling.
- Appropriate augmentation.
- Overfitting monitoring.
- Hyperparameter experimentation.
- Full validation.
- False-positive and false-negative analysis.

Important negative examples include cups, wallets, papers, books, packets, boxes and other objects that resemble mobile phones.

### Stage A4 — Webcam video evaluation

Image-only testing is insufficient.

Evaluate the trained model against independently annotated webcam-style video datasets.

Test:

- Student holding a phone.
- Phone on a desk.
- Small or distant phones.
- Partially hidden phones.
- Different lighting conditions.
- Webcam compression.
- Student writing normally.
- Student holding books or papers.
- Student drinking from a cup.
- Empty hands.
- No phone present.

Measure both frame-level and event-level performance.

Report false alerts per exam hour and inference latency.

Synthetic videos may be used for functional testing, but independent real videos are required for meaningful deployment evaluation.

### Stage A5 — Model acceptance

Target the following wherever applicable:

- Accuracy >= 90%.
- Precision >= 90%.
- Recall >= 90%.
- F1 >= 90%.

For object detection, distinguish image-level accuracy from IoU-conditioned bounding-box precision/recall/F1 and report AP50 and mAP50:95.

For face verification, PAD, tracking and pose estimation, use the relevant domain-specific evaluation metrics.

All metrics must come from independently labeled, properly separated evaluation datasets.

Training accuracy alone is not acceptable.

Do not use test results for hyperparameter tuning.

If performance falls below target:

1. Record the failure.
2. Analyze false detections and missed detections.
3. Audit training annotations.
4. Evaluate domain mismatch.
5. Improve preprocessing and realistic augmentation.
6. Compare appropriate architectures.
7. Perform bounded hyperparameter optimization.
8. Retrain or fine-tune.
9. Re-evaluate using validation data.
10. Preserve all experiment results.

Only mark a model ACCEPTED when all predefined required gates have genuinely passed.

Do not fabricate metrics or run indefinite retraining loops.

Before lengthy GPU training, report the dataset size, disk requirements, intended configuration, compute budget and stopping criteria.

### Stage A6 — Continue other AI models

After establishing the mobile-phone detection workflow, proceed with the next required model tasks according to dependencies:

- Person and multiple-person detection.
- Face detection.
- Face verification.
- Presentation-attack detection.
- Tracking.
- Head-pose estimation.
- Other policy-approved visual monitoring signals.

Prioritize reusable, lightweight, appropriately licensed pretrained components where suitable.

Keep separate model cards, checkpoints, training histories and evaluation results.

---

# PART 3 — CONTINUE SOFTWARE DEVELOPMENT IN PARALLEL

**Do not stop development of the main NeuroProctor platform while models are being trained.**

Maintain two coordinated development tracks.

## Track A — AI Training and MLOps

Owns:

- Dataset engineering.
- Training environment.
- Model training.
- Model evaluation.
- Hyperparameter tuning.
- Model artifact creation.
- Model acceptance.
- ONNX export when appropriate.
- Inference performance benchmarking.

## Track B — Software Development

Owns:

- Remaining 25-sprint implementation.
- Current presentation-attack development where applicable.
- Secure backend functionality.
- Frontend features.
- Database schema and migrations.
- LiveKit integration.
- Evidence and incident workflows.
- Reporting.
- Security.
- Tests and documentation.

Use separate feature branches, worktrees or isolated agent workspaces when practical.

Clearly define shared interfaces before parallel implementation.

Avoid simultaneous conflicting modifications to the same files.

Do not allow heavy development services to exhaust RAM or GPU memory while training runs.

If hardware resources are insufficient for concurrent computational workloads, prioritize GPU training and schedule resource-intensive software verification around it.

Parallel development means independent engineering progress, not necessarily simultaneous GPU-heavy jobs.

## Integration

The ML workstream must produce versioned model bundles compatible with the existing registry and inference contracts.

Software services should support:

- MODEL_NOT_CONFIGURED.
- MODEL_LOADING.
- MODEL_READY.
- MODEL_FAILED.
- MODEL_REJECTED.

Synthetic test adapters must remain clearly separated from actual validated models.

A missing model must never produce fake successful detections.

Continue contract and UI development even when real model acceptance remains pending.

---

# PART 4 — COMPLETELY REMOVE MICROPHONE/AUDIO FEATURES

**NEW PRODUCT REQUIREMENT: NeuroProctor will not use student microphone monitoring.**

The required capture modalities are:

- Student webcam video.
- Student screen sharing, according to exam policy.

**Microphone capture, audio monitoring, audio recording and voice analysis are out of scope.**

## Remove microphone-related functionality

Audit the actual codebase and safely remove or disable:

1. Student microphone enable/disable UI controls.
2. Microphone device selectors.
3. Microphone permission requests.
4. Audio preview functionality.
5. Audio capture indicators.
6. Audio recording options.
7. Microphone status messages.
8. Microphone-related monitoring policies.
9. Audio-based incident rules.
10. Voice activity detection.
11. Speech recognition and transcription features.
12. Microphone-specific backend endpoints and application contracts.
13. Audio-specific configuration and unused dependencies.
14. Audio-related frontend state and hooks.
15. Audio-specific tests that no longer correspond to product requirements.

Remove references from current product documentation and future sprint requirements as appropriate.

**Do not silently delete or rewrite historical accepted sprint evidence.**

Document the new scope decision and preserve an auditable explanation of the change.

## WebRTC/LiveKit handling

LiveKit and WebRTC libraries may contain native audio support.

Do not remove shared library functionality if it would break webcam video or screen sharing.

Instead:

- Do not request microphone permission.
- Do not create or publish microphone tracks.
- Ensure application-issued media grants do not permit unauthorized audio publishing.
- Reject or remove prohibited audio publications on the server where supported.
- Configure recording to exclude audio tracks.
- Preserve video and screen-sharing functionality.
- Preserve session authorization and revocation.
- Preserve media isolation and reconnect behavior.

Test actual browser permissions to confirm that webcam and screen sharing work without a microphone permission prompt.

Do not rely only on hiding microphone controls.

## Existing Sprint 08

Sprint 08 previously contained microphone controls.

Update its current requirements according to this new approved scope.

Preserve:

- Webcam permissions.
- Screen-sharing permissions.
- Camera selection.
- Video previews.
- Capture indicators.
- Connection management.
- Grant renewal.
- Bounded recovery.
- Accessibility.

Remove microphone functionality without breaking these features.

Update relevant tests and document the approved change.

Avoid destructive database migration changes; use forward-compatible migrations where required.

## Acceptance criteria for audio removal

Verify that:

- Student flow does not request microphone permission.
- No microphone tracks are published.
- No student audio is captured or persisted.
- Video and screen sharing remain functional.
- Unauthorized audio publication is rejected or terminated.
- Existing authentication and tenant isolation remain correct.
- Browser permission tests pass.
- Backend and frontend regression tests pass.
- No dead microphone UI or configuration remains.

---

# PART 5 — VERIFY PREVIOUS SPRINTS AND DEPENDENCIES

Before making broad changes, preserve the accepted project baseline and complete any outstanding verification of Sprints 01–07.

Check actual code, tests, security controls, migrations, service configurations and acceptance evidence.

If a previously completed sprint is functioning correctly, do not rewrite it.

Only fix demonstrated defects, missing requirements, security problems or compatibility issues.

Audit installed and missing requirements, including:

- Python and virtual environments.
- Node.js and frontend dependencies.
- Docker/Compose.
- PostgreSQL.
- Keycloak.
- LiveKit/TURN.
- PyTorch/CUDA.
- OpenCV and ML packages.
- Model evaluation tools.
- Browser-test dependencies.
- ONNX Runtime.
- Required drivers and development SDKs.

Identify which requirements are installed, missing, incompatible, optional or required only by later sprints.

Provide exact installation instructions, compatible versions and official download sources for missing essential dependencies.

Avoid unnecessary downloads and upgrades.

The historical Sprint 01–07 test counts must not be reported as current passing results unless the current tests were actually executed.

Do not allow routine audit work to unnecessarily postpone the independently scoped AI training setup.

---

# PART 6 — REQUIRED DOCUMENTATION

Documentation must remain continuous across both development tracks.

Update:

- `README.md`
- `docs/FINAL_PROJECT_IMPLEMENTATION_REFERENCE.md`
- Individual Sprint 01–25 documentation.
- AI work-package documentation.
- Model cards.
- Dataset provenance records.
- Training configuration records.
- Evaluation reports.
- Dependency inventory.
- Security and architecture decision records.

Create a clear architecture decision record documenting the removal of microphone/audio functionality.

For each model, document:

- Model architecture and version.
- Pretrained weights and license.
- Dataset sources and licenses.
- Cleaning and preprocessing.
- Positive/negative sample counts.
- Train/validation/test splitting.
- Hyperparameters.
- Training hardware.
- Training duration.
- Best checkpoint.
- Overfitting assessment.
- Accuracy, precision, recall, F1 and other applicable metrics.
- Webcam-video testing.
- False positives and false negatives.
- Inference FPS/latency.
- Model acceptance status.

For each sprint, document its objective, implementation, technologies, dependencies, test results, acceptance decision, remaining blockers and contribution to the final FYP.

Do not invent successful results.

At project completion, produce a comprehensive final README and FYP implementation reference suitable for academic reporting and presentation.

---

# PART 7 — EXECUTION PRIORITY

Use the following priority order:

**P0 — Start real AI training preparation**

Verify the isolated ML environment, install compatible requirements, find a suitable new phone-detection dataset, clean it and prepare a bounded GPU training run.

**P1 — Remove microphone/audio functionality**

Implement the approved no-microphone product scope without breaking webcam or screen sharing.

**P2 — Continue remaining software development**

Resume the real earliest incomplete sprint, finish current presentation-attack work where applicable, and continue the approved sprint roadmap.

**P3 — Train and improve further AI models**

Continue additional vision-model development using the established ML pipeline.

**P4 — Integrate accepted models**

Use the existing model registry, security contracts and authorized inference architecture.

**P5 — Full independent validation**

Run image, webcam-video, functional, security, integration and performance evaluations.

**P6 — Final documentation and release readiness**

Maintain thorough per-sprint documentation and consolidate the final FYP report reference.

P0, P1 and P2 should advance in parallel where resources and dependencies permit.

Do not block all software work merely because one AI model fails its evaluation.

---

# PART 8 — REQUIRED IMMEDIATE ACTIONS

Do not reply with another generic roadmap or claim that training has started when it has not.

Use the actual repository state and begin authorized non-destructive local work.

First:

1. Confirm current Git status and protect local changes.
2. Review the completed-sprint audit results.
3. Inspect the existing ML registry and training contracts.
4. Verify training dependencies and GPU compatibility.
5. Identify the isolated ML environment location.
6. Produce a short dependency installation plan.
7. Identify suitable new licensed mobile-phone datasets.
8. Build and test the initial dataset preparation pipeline.
9. Prepare the first bounded mobile-phone model training configuration.
10. Audit the codebase for microphone/audio features.
11. Implement the approved microphone-removal changes with regression tests.
12. Continue the current software sprint in an isolated workstream.
13. Update AI/sprint documentation and report concrete results.

No previous Kaggle checkpoints or datasets may be assumed.

Do not claim models are trained until actual training has executed.

Do not claim a model passes >=90% targets until the required independent metrics establish that result.

Do not modify accepted modules unnecessarily.

No remote force-pushes, production deployments, paid services or unapproved biometric data collection.

## FINAL INSTRUCTION

**Prioritize AI training now. Continue the main NeuroProctor software project in parallel. Completely remove product-level microphone/audio functionality while preserving secure webcam and screen-sharing functionality.**

Maintain real test evidence, resource-aware training, strict model acceptance and complete FYP documentation.

Begin executing the independently authorized local preparation and development tasks immediately, and report actual completed work, blockers and the next bounded training run.