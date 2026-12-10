# AI integration baseline — 2026-10-28

Controlling request: the user-attached Complete AI Integration Master Prompt.
It authorizes relevant application changes while Antigravity is inactive and sets
independent per-class F1 >= 0.80 as the experimental detector gate. Final desired
precision/recall/F1 remains >= 0.90; neither threshold permits automated verdicts.

## Working tree and existing implementation

Root: `C:\Users\Hamza\Desktop\FYP`. Branch:
`feature/antigravity-software`. `git status --short` and `git diff --stat` inspected
before edits. Existing tracked edits cover middleware, main, health tests,
Sprint 24 documentation, ML acquisition/data/dependencies and database setup.
Existing untracked work includes telemetry/migration 0025 and extensive ML work.
All are preserved. No reset, clean, commit or push performed.

The application uses FastAPI/SQLAlchemy/PostgreSQL, Keycloak, React and LiveKit.
Existing modules provide observations, temporal rules, incidents, evidence,
alerts, review and a model registry; these must be reused. The current
`VisualInferenceAdapter` receives frame metadata, not pixels. Its default is a
synthetic adapter that returns NOT_ANALYZED without configured accepted weights.
The private analysis gateway is explicitly contract-only. An actual model runtime
and authorized webcam frame worker are missing. Existing evidence recording is
a separate protected worker and is not an AI ingestion service.

`FrameObservation` already carries normalized boxes, PTS/timebase, frame digest,
segment, model revision and uncertainty. Its pose contract requires confidence;
unvalidated heuristic pose must not manufacture that confidence. Existing
temporal rules and tenant-authorized persistence should be adapted, not duplicated.
Frontend has media controllers and generated observation API contracts; the
presence of those contracts is not evidence of live inference.

## Actual environment

Contrary to the prompt's assumed GPU-less laptop, this execution host reports
NVIDIA GeForce GTX 1650 Ti, 4096 MiB, approximately 3717 MiB free at inspection.
The isolated D: ML runtime has Python 3.12.14, torch 2.9.1+cu126 and CUDA available.
Ultralytics, OpenCV and dlib are absent. A CUDA tensor execution probe is still
required before claiming actual GPU execution. No GPU evaluation has run for the
new imported models. D: has approximately 31.7 GiB free; C: approximately 136 GiB.

## Baseline commands and results

```
git status --short
git branch --show-current
git diff --stat
nvidia-smi --query-gpu=name,memory.total,memory.free,utilization.gpu --format=csv,noheader
# cwd apps/api
.venv/Scripts/python.exe -m pytest tests/observations tests/temporal tests/analysis tests/test_health.py -q -o addopts=''
```

Result: **131 passed, 1 skipped**, 7.52 seconds. One Starlette TestClient httpx
deprecation warning. No failure in this focused baseline. Database, real media,
frontend, full application and end-to-end checks have not run in this integration
task and are not claimed passed. The skipped case remains unverified.

Earlier phone experiments remain experimental and their final holdouts are not
fresh acceptance sets. The separately approved 256-image person acquisition is
still applicable for local review, not training or model acceptance. No detector
currently has new independent >=80% acceptance evidence for this task.
