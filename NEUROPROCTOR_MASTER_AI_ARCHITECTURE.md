# NEUROPROCTOR MASTER AI INTELLIGENCE ARCHITECTURE
## Unified Multimodal Examination Intelligence Platform

**Document Version:** 2.0.0 (Production Release)  
**Target Application:** `C:\Users\Hamza\Desktop\FYP`  
**AI Foundation:** Google Gemini Developer API (Gemini 3.5 Flash, Gemini 3.1 Flash-Lite, Gemini Embedding 001)  
**Edge Vision AI Subsystems:** SCRFD-10G, ArcFace ResNet-50, InsightFace 2D-106, 6DRepNet, L2CS-Net, Dual-Branch MobileNetV3 PAD, MiniFASNet V2, YOLO11n Qualified Proctoring Engine  
**Hardware Profile:** NVIDIA GeForce GTX 1650 Ti Mobile (4 GB VRAM) / Intel Core i5-10300H  
**Multi-Tenant Isolation:** PostgreSQL Row-Level Security (RLS) with Cryptographic Scoping  
**Date:** November 17, 2026  

---

## 1. Executive Vision & Core Product Architecture

NeuroProctor represents the next generation of academic integrity and examination management technology: a unified, evidence-grounded **Examination Intelligence Platform** rather than a passive proctoring utility. 

The master architecture is bifurcated into two synchronized, high-performance computing tiers:

1. **Edge-Tier Computer Vision Real-Time Engine (Client/Host GPU):**
   Executes high-framerate, sub-20ms frame inference directly on the workstation GPU (GTX 1650 Ti Mobile). Handles face detection, landmark extraction, 512-d biometric identity verification, continuous 3D head pose estimation, 3D gaze vector projection, micro-texture presentation attack detection (PAD), and cell phone / candidate detection. Zero raw webcam frames or uncompressed biometric templates leave the local security perimeter.

2. **Cloud/Server-Tier Multimodal Reasoning Orchestrator (Google Gemini API):**
   Operates as the central reasoning intelligence across all institutional sessions, examinations, documentation, and invigilator actions. Ingests structured telemetry, timecodes, and segment metadata rather than raw continuous video frames, providing sub-second answers to complex forensic inquiries, generating 15-point evidence-based reports, and assisting students, invigilators, and administrators under role-based permissions.

```
+----------------------------------------------------------------------------------------------------+
|                                      NEUROPROCTOR AI ECOSYSTEM                                     |
+----------------------------------------------------------------------------------------------------+
                                                  |
                 +--------------------------------+--------------------------------+
                 |                                                                 |
                 v                                                                 v
+------------------------------------+                           +-----------------------------------+
|     EDGE COMPUTER VISION TIER      |                           |    GEMINI REASONING ORCHESTRATOR  |
|     (GTX 1650 Ti Mobile / CPU)     |                           |       (Official Developer API)    |
+------------------------------------+                           +-----------------------------------+
| - SCRFD-10G Face Detection         |                           | - Gemini 3.5 Flash (Conversational|
| - ArcFace ResNet-50 (512-d)        |                           |   & Session Intelligence)         |
| - InsightFace 2D-106 Landmarks     |                           | - Gemini 3.1 Flash-Lite (Fast     |
| - 6DRepNet Continuous SO(3) Pose   |                           |   Intent & Routing Tier)          |
| - L2CS-Net 3D Eye Gaze             |                           | - Gemini Embedding 001 (3072-dim  |
| - Dual-Branch MobileNetV3 PAD      |                           |   Dense Semantic Vectors)         |
| - Unified YOLO11n Proctoring Engine|                           | - YouTube-Style Video Timecodes   |
+------------------------------------+                           +-----------------------------------+
                 |                                                                 |
                 +--------------------------------+--------------------------------+
                                                  |
                                                  v
                         +-------------------------------------------------+
                         |         UNIFIED AI ORCHESTRATOR ROUTER          |
                         |            (apps/api/src/neuroproctor)          |
                         +-------------------------------------------------+
                         | 1. Session Intelligence AI                      |
                         | 2. Main System Knowledge AI (Hybrid RAG)        |
                         | 3. 15-Point Report Intelligence AI              |
                         | 4. Role-Based Technical Support AI              |
                         +-------------------------------------------------+
                                                  |
                 +--------------------------------+--------------------------------+
                 |                                                                 |
                 v                                                                 v
+------------------------------------+                           +-----------------------------------+
|      MULTI-LMS ARCHITECTURE        |                           |    MULTI-TENANT STORAGE LAYER     |
| (Canvas, Moodle, Blackboard, D2L)  |                           |  (PostgreSQL RLS + Vector Index)  |
+------------------------------------+                           +-----------------------------------+
```

---

## 2. The Four Pillars of Central AI Intelligence

The unified orchestrator (`CentralAIOrchestrator`) dynamically routes user questions to one of four specialized capabilities:

### Pillar A: Session Intelligence AI (YouTube-Style Video Understanding)
- Ingests temporal event logs, frame snapshots, bounding box metadata, and time-aligned video segment descriptors.
- Provides invigilators with natural language query capabilities: *"Summarize this exam"*, *"How many times did a cell phone appear?"*, *"Show all gaze deviations between 10:15 and 10:25"*, *"When did a second person enter the frame?"*.
- Every answer is grounded in authenticated event telemetry (`EV-SESS-...`) with exact video timecodes (`HH:MM:SS`), candidate confidences, and zero visual hallucination.

### Pillar B: Main System Knowledge AI (Hybrid RAG)
- Indexes platform technical documentation, computer vision model cards, institutional exam guidelines, student codes of conduct, and API references.
- Employs hybrid retrieval: BM25 Okapi lexical ranking + Gemini Embedding 001 dense semantic cosine similarity with Reciprocal Rank Fusion (RRF).
- Features cryptographic tenant scoping (`institution_id`) and role-based metadata filtering (`public`, `student`, `invigilator`, `admin`).
- Biometric embeddings and raw identity vectors are strictly prohibited from entering semantic search stores.

### Pillar C: Report Intelligence AI
- Automatically compiles the authoritative **15-Point Examination Intelligence Report** when an attempt concludes.
- Aggregates identity verification, face presence tracking rates, multi-person incidents, cell phone detections, head pose yaw/pitch oscillations, gaze focus percentages, and anti-spoofing outcomes.
- Synthesizes executive summaries while enforcing the non-delegation principle: **AI reports findings; human invigilators make decisions.**
- Provides CSV exports and multi-session forensic comparison matrices.

### Pillar D: Role-Based Technical Support AI
- Adapts context and capabilities based on user credentials:
  - **Administrator:** System diagnostics, GPU telemetry, LMS configurations, cross-course analytics, audit logs.
  - **Invigilator:** Live monitoring feeds, candidate warnings, incident reviews, session Q&A, report signing.
  - **Student:** Camera and WebRTC setup guides, lighting checks, appeal procedures, platform navigation. Prohibited from accessing exam answers, peer data, or cheating countermeasures.

---

## 3. Directory Layout & Subsystem Mapping

```
FYP/
├── ai/                                    # Existing verified local vision AI modules
│   ├── face_detector.py                  # SCRFD-10G ONNX face detector
│   ├── face_verifier.py                  # ArcFace ResNet-50 512-d verifier
│   ├── facial_landmarks.py               # InsightFace 2D-106 landmark extractor
│   ├── head_pose.py                      # 6DRepNet PyTorch SO(3) estimator
│   ├── gaze_estimator.py                 # L2CS-Net PyTorch gaze estimator
│   ├── anti_spoof.py                     # Dual-Branch MobileNetV3 & MiniFASNet PAD
│   ├── object_detector.py                # YOLO11n Proctoring & Phone detector
│   └── unified_ai_adapter.py             # ProctoringUnifiedTelemetry facade
├── models/                                # Byte-verified model weights (11 files, 465 MB)
├── apps/
│   ├── api/                              # FastAPI Backend
│   │   └── src/neuroproctor/modules/
│   │       ├── gemini/                   # Official Gemini client, router, diagnostics
│   │       ├── demo_university/          # 50 students, 12 exams, 60 sessions, 552 events
│   │       ├── rag/                      # BM25 + Dense Vector Index + Hybrid Retriever
│   │       ├── session_intelligence/     # Video indexer, timecodes, session Q&A
│   │       ├── report_intelligence/      # 15-Point report generator, CSV export, comparison
│   │       ├── lms/                      # Canvas, Moodle, Blackboard, Brightspace connectors
│   │       └── ai_orchestrator/          # Central orchestrator & FastAPI routes
│   └── web/                              # React / TypeScript / Vite Frontend
│       └── src/
│           ├── components/
│           │   ├── CentralAIAssistant.tsx# Floating AI drawer with streaming & citations
│           │   └── Layout.jsx            # Global layout embedding AI Assistant
│           ├── pages/
│           │   ├── AIAssistantPage.tsx   # Dedicated AI Hub page (/app/assistant)
│           │   └── Reports.tsx           # Enhanced 15-Point Report viewer & CSV export
│           └── services/
│               └── aiService.ts          # Frontend API client
├── tests/
│   ├── test_integrated_ai.py             # 20/20 Passing vision AI verification tests
│   └── ai_evaluation/                    # 100+ Question automated evaluation suite
└── scripts/
    └── run_ai_evaluation.py              # Standalone benchmark runner
```

---

## 4. Architectural Guarantees & Production Readiness

1. **Model Weight Preservation:** Original computer vision models are 100% preserved in `FYP/models/` and verified with SHA-256 hashes.
2. **Zero Breaking Changes:** Existing tests in `apps/api` (5/5) and `tests/test_integrated_ai.py` (20/20) remain fully intact and operational.
3. **Hardware Bounded Execution:** All local inference is scheduled on non-blocking background workers, maintaining sub-15% CPU utilization and < 3.2 GB GPU VRAM footprint on GTX 1650 Ti.
4. **Data Isolation & GDPR/FERPA Compliance:** Multi-tenant separation enforced at database level with PostgreSQL RLS; biometric templates isolated from LLM contexts.
5. **Universal LMS Interoperability:** Implements provider-independent connectors for Canvas, Moodle, Blackboard, and D2L Brightspace supporting LTI 1.3 Advantage.
