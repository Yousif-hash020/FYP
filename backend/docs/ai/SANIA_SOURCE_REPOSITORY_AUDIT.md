# Sania source repository audit

Date: 2026-10-28. Scope: user-authorized complete AI integration work in the existing FYP project. This is an incremental evidence report; complete monitoring integration has NOT passed. Experimental detection requires independently verified per-class F1 >=0.80 plus functional, rights, leakage and security checks. Desired final precision/recall/F1 remains >=0.90. No automated misconduct verdicts.

`git clone --depth 1 https://github.com/Sania-hasann/Cheating-Surveillance-System.git .local_ai_staging/sania_surveillance/upstream` succeeded. Commit: `9da40d98785234db98fe16889844514afd564400`. Originals remain unchanged. The staging directory is excluded from Git; source copies, original models, reference videos and a complete SHA256 file manifest are preserved beneath it. Manifest: `.local_ai_staging/sania_surveillance/reports/source-manifest.json`.

The source dependency list is pinned to old torch/Ultralytics, installs overlapping OpenCV distributions and includes unrelated audio packages. It was NOT installed as a unit. The original entrypoint opens the local webcam and writes screenshots. It was NOT executed or copied over the application. Hardcoded model paths, shared pose histories/calibration, assumed 640x480 intrinsics, an unverified class/0.80 threshold, and a default center gaze for missing faces are incompatible with this platform.

New adapters were independently implemented around reviewed checkpoint bytes and official installed libraries. There is no import of upstream Python. Three MP4 reference videos and original logs are preserved only as source material; demo overlays and README claims are not independent labels. The README claims MIT and links LICENSE, but the pinned tree contains no LICENSE file. Model/media/source redistribution rights are not established. The Roboflow training reference does not prove that training images and a new benchmark are disjoint. No raw private student data was imported.

Primary source: https://github.com/Sania-hasann/Cheating-Surveillance-System/tree/9da40d98785234db98fe16889844514afd564400


Reproduction commands and dependency caveats: [AI_INTEGRATION_COMMANDS.md](AI_INTEGRATION_COMMANDS.md). Current cross-module status: [AI_FINAL_INTEGRATION_STATUS.md](AI_FINAL_INTEGRATION_STATUS.md). Machine evidence is in `ml/reports/`; logs/XML/screenshots are in ignored `artifacts/test-results/`. Unavailable metrics are not zero and unrun workflows are not passed.
