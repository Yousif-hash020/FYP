# NeuroProctor Enterprise — Codex Model Integration Handoff Specification

## 1. Executive Summary & Architecture Boundary

This document defines the strict software-to-AI interface contracts, artifact specifications, manifest schemas, acceptance gates, and integration procedures between the **NeuroProctor Enterprise Software Engineering Track** and the **Codex AI Research & Training Workstream**.

### Governing Policy & Non-Negotiable Boundaries
1. **AI Model Training is Paused in the Software Workstream**: The software agent (Antigravity) implements and verifies model registry infrastructure, typed inference contracts, security boundaries, and CPU synthetic fixtures. Antigravity does not train, fine-tune, or download AI weights.
2. **Codex ML Ownership**: The separate Codex agent owns dataset engineering, GPU training, loss formulation, calibration, and benchmark evaluation.
3. **Explicit Operational States**:
   - `MODEL_NOT_CONFIGURED`: Default state when no verified weights are provisioned.
   - `NOT_ANALYZED`: Standard analytical output when models are unconfigured or disabled by policy.
   - `MODEL_LOADING`: Transient state during container/worker startup.
   - `MODEL_READY`: State only reachable when a signed manifest matches SHA-256 digests and passes university-admin governance.
   - `MODEL_FAILED`: Error state on runtime crashes or malformed inputs.
   - `MODEL_REJECTED`: State when candidate models fail independent accuracy/metric quality gates.
4. **No Automated Disciplinary Actions**: AI observations produce time-bounded event indicators for human invigilator/reviewer adjudication. Under no circumstance may an AI detection directly penalize a student.
5. **Video-Only Scope (Critical Product Requirement)**: Audio and microphone monitoring have been completely decommissioned. Visual models must evaluate only video frames (webcam and screen-share). Never accept or process audio tracks.

---

## 2. Planned Model Catalog & Tasks

| Task Identifier | Target Architecture / Tasks | Input Specification | Expected Output Contract | Minimum Acceptance Criteria |
|---|---|---|---|---|
| `mobile_phone_detection` | YOLOv8 / RT-DETR / Faster R-CNN | RGB Video Frame (640x480 to 1920x1080), normalized float32 tensor | Bounding boxes `[x1, y1, x2, y2]`, class label (`phone`), confidence score `[0.0, 1.0]` | Precision >= 0.90, Recall >= 0.90, mAP50 >= 0.90 on disjoint test set |
| `person_detection` | YOLOv8 / RT-DETR | RGB Video Frame, normalized float32 tensor | Bounding boxes, count of persons detected, confidence score | Precision >= 0.90, Recall >= 0.90, mAP50 >= 0.90; Zero False Positives on empty rooms |
| `face_verification` | ArcFace / InsightFace / AdaFace | Aligned RGB Face Crop (112x112), reference float32 embedding vector (512-dim) | Verification score `[0.0, 1.0]`, binary decision `MATCH` / `NON_MATCH` / `UNCERTAIN` | FAR <= 0.001 (0.1%), FRR <= 0.05 (5.0%), Accuracy >= 0.95 on benchmark |
| `presentation_attack` (PAD) | MiniFASNet / FeatherNets / PatchNet | RGB Video Frame or sequence of 5 frames (webcam) | Spoof risk `[0.0, 1.0]`, classification `GENUINE` / `ATTACK` / `UNCERTAIN`, attack type | APCER <= 0.05, BPCER <= 0.05, ACER <= 0.05 across print, replay, and mask attacks |
| `tracking` | ByteTrack / BoT-SORT | Sequential video frames with bounding boxes | Track IDs associated with persistent person instances across frame sequence | MOTA >= 0.85, IDF1 >= 0.85 |
| `head_pose` | 6DRepNet / HopeNet | Aligned face crop | Euler angles: `pitch`, `yaw`, `roll` in degrees `[-90, +90]` | Mean Absolute Error (MAE) <= 5.0 degrees across all three axes |

---

## 3. Required Model Packaging & Manifest Format

### Safe Storage Format
Models must be packaged as:
- **Primary**: ONNX Runtime format (`model.onnx`) with strictly typed input and output nodes, targeting ONNX opset >= 17.
- **Secondary**: SafeTensors format (`model.safetensors`) for pure weight dictionaries.
- **Prohibited**: Raw PyTorch pickled checkpoints (`.pt`, `.pth`, `.bin`) are **STRICTLY REJECTED** in production deployment to prevent arbitrary code execution vulnerabilities.

### Model Manifest Schema (`manifest.json`)
Every model release submitted by Codex must include an accompanying `manifest.json`:

```json
{
  "schema_version": "1.0",
  "task": "mobile_phone_detection",
  "model_name": "neuroproctor-phone-yolov8n",
  "version": "1.0.0",
  "model_format": "onnx",
  "artifact_file": "model.onnx",
  "artifact_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "input_nodes": [
    {
      "name": "images",
      "shape": [1, 3, 640, 640],
      "dtype": "float32",
      "color_format": "RGB",
      "normalization": {
        "mean": [0.0, 0.0, 0.0],
        "std": [1.0, 1.0, 1.0],
        "range": [0.0, 1.0]
      }
    }
  ],
  "output_nodes": [
    {
      "name": "output0",
      "shape": [1, 5, 8400],
      "dtype": "float32",
      "description": "Bounding box coordinates and class scores"
    }
  ],
  "evaluation_metrics": {
    "dataset_name": "neuroproctor-eval-v1-disjoint",
    "dataset_sha256": "a1b2c3d4...",
    "samples_evaluated": 2500,
    "metrics": {
      "precision": 0.932,
      "recall": 0.914,
      "map50": 0.925,
      "f1_score": 0.923
    }
  },
  "training_metadata": {
    "training_date": "2026-10-23T00:00:00Z",
    "epochs_trained": 100,
    "hardware_used": "NVIDIA GeForce GTX 1650 Ti / Cloud GPU",
    "license": "Academic Research Only - University Final Year Project"
  }
}
```

---

## 4. Software Model Registry & Quarantine Integration

### Ingestion Workflow
1. **Quarantine Ingestion**:
   Codex uploads candidate bundle (`model.onnx` + `manifest.json`) to `apps/api/quarantine/` via the authorized operator script `scripts/import_model_bundle.py`.
2. **Digest Verification**:
   The `ModelRegistry` calculates SHA-256 of the artifact and verifies that it strictly matches `artifact_sha256` declared in `manifest.json`.
3. **Structural Validation (`tests/analysis/test_validation.py`)**:
   The validation engine verifies node names, tensor ranks, parameter caps, and metadata syntax without loading executable weights into GPU memory.
4. **Independent Governance Approval**:
   A university administrator inspects evaluation metrics and signs a cryptographic decision (`APPROVE` or `REVOKE`) using the tenant's attestation key.
5. **Promotion & Rollback**:
   The admin activates the model revision for a specific task using `/api/v1/models/tasks/{task}/promote`. If anomalies occur in live proctoring, `/api/v1/models/tasks/{task}/rollback` instantly switches back to the previous stable revision.

---

## 5. Temporal Behavior & Incident Grounding

When Codex models emit bounding boxes and detections, the **Temporal Behavior Engine (Sprint 16)** and **Incident Integrity Engine (Sprint 17)** require:
1. **Multi-Frame Confirmation**: A single frame with an object detection does NOT trigger an incident. An incident is only raised if confidence exceeds threshold across >= 3 frames within a sliding 5-second window.
2. **Timestamp Alignment**: Every observation must carry the presentation timestamp (`pts`) from the underlying LiveKit video track.
3. **Audit Trail**: Every incident retains the exact `model_revision` UUID, `policy_version`, and image crop SHA-256 for human invigilator review.

---

## 6. Verification Status Checklist for Codex Handoff

- [x] Model registry database schema with PostgreSQL forced-RLS (`0011_model_registry.py`).
- [x] Versioned inference contracts and typed schemas in `apps/api/src/neuroproctor/modules/analysis/`.
- [x] Quarantined ingestion and verification pipelines (`scripts/import_model_bundle.py`).
- [x] Hardware preflight tool (`scripts/ml_preflight.py`) detecting CUDA/GPU capabilities safely.
- [x] Zero-model graceful fallback (`MODEL_NOT_CONFIGURED` / `NOT_ANALYZED`) fully tested and passing.
- [x] Video-only transport and storage verified; student audio completely removed from media pipeline.
- [ ] Codex model training and weights delivery (Pending Codex).
- [ ] Independent test set metric evaluation >= 90% (Pending Codex).
