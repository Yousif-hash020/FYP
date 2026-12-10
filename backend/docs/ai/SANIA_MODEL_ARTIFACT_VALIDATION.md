# Sania model artifact validation

Date: 2026-10-28. Scope: user-authorized complete AI integration work in the existing FYP project. This is an incremental evidence report; complete monitoring integration has NOT passed. Experimental detection requires independently verified per-class F1 >=0.80 plus functional, rights, leakage and security checks. Desired final precision/recall/F1 remains >=0.90. No automated misconduct verdicts.

| Artifact | Bytes | SHA256 | Actual status |
|---|---:|---|---|
| best_yolov12.pt | 18,930,963 | `c9edee36f87fb8d450c1608f9e2bd88a7c3f16e5351c1cbdc7079de5ff470d2a` | Restricted loading and GPU/CPU inference passed |
| best_yolov8.pt | 2 | `7eb70257593da06f682a3ddda54a9d260d4fc514f645237f5ca74b08f8da61a6` | INVALID_CHECKPOINT; literal CRLF, never deserialized |
| shape_predictor_68_face_landmarks.dat | 99,693,937 | `fbdc2cb80eb9aa7a758672cbfdda32ba6300efe9b6e6c7a299ff7e736b11b92f` | CPU loading/landmark extraction passed; diagnostic only |

Static ZIP inspection found 699 members in the YOLO12 container and reviewed its serialized globals without executing them. The loader accepts only the exact preserved digest/size, explicitly reviewed PyTorch/Ultralytics classes, and `torch.load(weights_only=True)`. There is no fallback to unrestricted pickle or upstream custom modules. Loaded metadata establishes `yolov12s.yaml`, checkpoint Ultralytics 8.3.89 and class `{0: phone}`. Current adapter uses Ultralytics 8.4.191. Bounding boxes/scores/input layout are validated; 13 collapsed low-score boxes were explicitly discarded/counted during development evaluation, while nonfinite boxes remain fatal. RGB input is converted to predictor BGR input explicitly.

Evidence: `sania-artifact-audit-20261028.json`, four functional reports and the development report. A matching hash proves identity, not publisher licensing or independent accuracy. Neither checkpoint is promoted. Ultralytics is AGPL; the missing upstream LICENSE and checkpoint rights remain open. The dlib maintainer documents 300-W training-data restrictions for the 68-point predictor: https://github.com/davisking/dlib-models#shape_predictor_68_face_landmarksdatbz2 . This is not commercial deployment clearance.


Reproduction commands and dependency caveats: [AI_INTEGRATION_COMMANDS.md](AI_INTEGRATION_COMMANDS.md). Current cross-module status: [AI_FINAL_INTEGRATION_STATUS.md](AI_FINAL_INTEGRATION_STATUS.md). Machine evidence is in `ml/reports/`; logs/XML/screenshots are in ignored `artifacts/test-results/`. Unavailable metrics are not zero and unrun workflows are not passed.
