# Integration commands and reproducibility

Run from the FYP root in PowerShell unless a different directory is shown.
Date: 2026-10-28. These are actual workflows used; see each report for its result.
The native RTC commands failed. They are not successful setup instructions.

```powershell
git status --short
git branch --show-current
git diff --stat
git clone --depth 1 https://github.com/Sania-hasann/Cheating-Surveillance-System.git .local_ai_staging/sania_surveillance/upstream
git -C .local_ai_staging/sania_surveillance/upstream rev-parse HEAD
git -C .local_ai_staging/sania_surveillance/upstream ls-tree -r -l HEAD
nvidia-smi --query-gpu=name,memory.total,memory.free,utilization.gpu --format=csv,noheader
```

The staged runtime is `.local_ai_staging/sania_surveillance/runtime`. It was
created with the existing D: Python 3.12 and standard `venv`. Its private .pth
file references the existing D: ML and API site-packages to reuse CUDA binaries
and application contract dependencies. Those absolute references must be adapted
on a different host. No `uv sync`, Torch reinstall or API dependency downgrade
was performed. New packages are pinned in `ml/requirements-monitoring.txt`;
PyTorch/torchvision continue to use the earlier ML lock. Install logs preserve
initial versions and repairs. Installers were restricted to binary wheels and
no dependency resolution/download of a replacement framework.

```powershell
$env:PYTHONPATH='ml;apps/api/src'
$env:YOLO_AUTOINSTALL='false'
$env:YOLO_CONFIG_DIR=(Join-Path (Get-Location) '.local_ai_staging/sania_surveillance/settings')
$runtime='.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe'
$phone='.local_ai_staging/sania_surveillance/original_models/best_yolov12.pt'
$person='D:/NeuroProctorML/pretrained/ssdlite320_mobilenet_v3_large_coco-a79551df.pth'
$video='.local_ai_staging/sania_surveillance/test_videos/Mobile-detection.mp4'
& $runtime -m monitoring.functional_probe --checkpoint $phone --video $video --device cuda:0 --output ml/reports/sania-gpu-functional-20261028.json
& $runtime -m monitoring.functional_probe --checkpoint $phone --video $video --device cpu --output ml/reports/sania-cpu-functional-20261028.json
& $runtime -m monitoring.functional_probe --checkpoint $person --video $video --device cuda:0 --task person --output ml/reports/person-gpu-functional-20261028.json
& $runtime -m monitoring.functional_probe --checkpoint $person --video $video --device cpu --task person --output ml/reports/person-cpu-functional-20261028.json
& $runtime -m monitoring.face_probe
& $runtime -m monitoring.development_evaluation
& $runtime -m pytest ml/monitoring_tests/test_monitoring.py ml/monitoring_tests/test_camera_worker.py ml/monitoring_tests/test_sania_adapter.py -q -o addopts='' --junitxml=artifacts/test-results/monitoring-20261028.xml
& $runtime -m pip check
& $runtime -m pip_audit --local --progress-spinner off --format json --output ml/reports/monitoring-runtime-audit-final-20261028.json
```

Functional probes use only preserved demo media. The development evaluation
uses the exact hashed existing 62-case validation cohort, not the sealed test
images. Save new report revisions rather than overwriting retained results
when parameters/code change. No independent final benchmark has been run.

```powershell
# The user's bounded image-acquisition approval was recorded before this CLI.
& D:/NeuroProctorML/.venv/Scripts/python.exe -m person_training.acquire_images --budget ml/configs/person-image-acquisition-budget-proposal.json
& D:/NeuroProctorML/.venv/Scripts/python.exe -m person_training.review_images --root D:/NeuroProctorML/datasets/person-openimages-v1/image-acquisition-v1 --records D:/NeuroProctorML/datasets/person-openimages-v1/image-acquisition-v1/raw-records.json --output D:/NeuroProctorML/datasets/person-openimages-v1/image-acquisition-v1/review-pages-v1
```

Review rendering is immutable and refuses an existing output. All 22 pages were
actually inspected using the image viewer. Compiled decisions bind the review
index and page/image/annotation digests. Generic APPROVE means provisional visual
plausibility only; global rights/training admission remains false.

```powershell
docker compose --env-file .env -f infrastructure/compose/compose.yml -f infrastructure/compose/media.yml --profile infra --profile media up -d --no-build --pull never postgres livekit
$env:PYTHONPATH='apps/api/src'
& apps/api/.venv/Scripts/python.exe scripts/authorization_integration.py --mode observation
& apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests/observations apps/api/tests/temporal apps/api/tests/analysis apps/api/tests/test_health.py -q -o addopts='' --junitxml=artifacts/test-results/api-ai-integration-final-20261028.xml
& apps/api/.venv/Scripts/python.exe scripts/generate_contracts.py
# Restore ML + application imports for the isolated RTC probe.
$env:PYTHONPATH='ml;apps/api/src'
& $runtime -m monitoring.livekit_probe
```

The database runner creates, migrates and removes only a fresh UUID-named
synthetic database. Existing records/volumes are preserved. The RTC probe creates
an isolated temporary room using local keys read privately, with prerecorded
camera/screen tracks; no microphone capture. Room creation succeeded, peer
connection timed out. Neither attempt produced a successful frame-reception
report. No test token or credential is included in reports.

```powershell
# cwd apps/web
npm run typecheck
npm test -- --run src/components/AIObservationPanel.test.tsx src/pages/LiveMonitoring.test.tsx src/services/liveViewer.video-only.test.ts src/services/mediaTransport.test.ts
npm run build
npm run dev -- --host 127.0.0.1 --port 5178 --strictPort
```

Browser QA used agent-browser 0.40.0, a named isolated session
`neuroproctor-ai-20261028`, and the installed Edge executable after the default
Chrome lookup failed. No browser package download or user profile was needed.

```powershell
$env:AGENT_BROWSER_SESSION='neuroproctor-ai-20261028'
npm exec --yes --package=agent-browser -- agent-browser skills get core
npm exec --yes --package=agent-browser -- agent-browser doctor --offline --quick
npm exec --yes --package=agent-browser -- agent-browser --executable-path 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe' open http://127.0.0.1:5178/tests/ai-integration/panel.html
npm exec --yes --package=agent-browser -- agent-browser snapshot
npm exec --yes --package=agent-browser -- agent-browser screenshot artifacts/test-results/ai-panel-desktop-20261028.png
npm exec --yes --package=agent-browser -- agent-browser set viewport 390 844
npm exec --yes --package=agent-browser -- agent-browser screenshot artifacts/test-results/ai-panel-mobile-20261028.png
npm exec --yes --package=agent-browser -- agent-browser close
```

The component preview is explicitly isolated, unauthenticated and unavailable.
It is not a real examination or evidence of a qualified AI event.

## Protected camera continuation - 2026-10-28

Local schema 0026 has been applied after a private pre-migration pg_dump backup; do not downgrade the user's development database. Fresh disposable databases still rehearse upgrade/downgrade/upgrade. The following authority/temporal commands passed:

```powershell
$env:PYTHONPATH='apps/api/src'
& apps/api/.venv/Scripts/python.exe scripts/authorization_integration.py --mode camera-authority
& apps/api/.venv/Scripts/python.exe scripts/authorization_integration.py --mode temporal
& apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests/media/test_camera_control.py -q -o addopts=''
& apps/api/.venv/Scripts/python.exe scripts/generate_contracts.py --check
```

The camera-authority cases use actual PostgreSQL/identity/owning repositories with an explicit SFU HTTP metadata double. They do not claim RTC. The corrected native fixture subsequently passed ten recreation cycles; see RTC_RELIABILITY.md for current evidence. The paragraphs below preserve earlier command history. It downloads/builds nothing, maps ICE only to the private WSL virtual interface, creates fresh report paths, and removes only its temporary SFU. Existing PostgreSQL must already be running for --database.

```powershell
$env:PYTHONPATH='ml;apps/api/src'
& .local_ai_staging/sania_surveillance/runtime/Scripts/python.exe scripts/local_native_rtc.py --database
# Optional fresh local port triplet; this also failed to fix native ICE here.
& .local_ai_staging/sania_surveillance/runtime/Scripts/python.exe scripts/local_native_rtc.py --port 17980 --database
```

The initial manually staged private-interface SFU yielded the retained native success and first protected-camera database report. Later helper runs failed before the database test. Current native code has not passed after final guard/receipt changes. Do not overwrite initial evidence or label the helper reliable. Automatic application dispatch remains unwired.


Current RTC and browser commands: [RTC_RELIABILITY.md](RTC_RELIABILITY.md). Current real native/SQL gate: `scripts/authorization_integration.py --mode sprint25 --preserve` with the isolated monitoring Python. Always pass `--preserve` for other authorization-integration modes under the current no-destructive-database instruction. The optional native `--database` path now passes it automatically. Do not treat earlier failed helper notes as the current RTC status.
