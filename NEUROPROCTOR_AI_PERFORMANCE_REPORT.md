# NEUROPROCTOR AI PERFORMANCE AND BENCHMARK REPORT
## Computational Resource Profiling, Latency Analysis, Token Economics & Hardware Optimization

**Platform:** NeuroProctor AI Examination Intelligence Platform  
**Target Hardware:** Intel Core i5-10300H @ 2.50GHz (4C/8T) | NVIDIA GeForce GTX 1650 Ti Mobile (4GB GDDR6 VRAM) | 16GB DDR4  
**Operating Environment:** Windows 11 x64, FastAPI 0.115, ONNX Runtime 1.19 (CUDA 12.x / CPU), Python 3.12 / 3.10  
**AI Engines:** Local 11-Model Computer Vision Engine + Google Gemini Developer API (`gemini-3.5-flash`, `gemini-3.1-flash-lite`, `gemini-embedding-001`)  
**Artifact Benchmark Source:** `FYP/artifacts/ai_evaluation_results.json`

---

## 1. Hardware Profiling & Local Computer Vision Footprint

The system maintains 11 deep learning models running on the edge device for continuous proctoring verification. On an NVIDIA GTX 1650 Ti Mobile with 4GB VRAM, the memory allocation and inference throughput were profiled as follows:

### 1.1 Model Memory & VRAM Allocation

| Model Identifier | Architecture / Framework | Disk Footprint | Peak VRAM Usage | Inference Engine |
|---|---|---|---|---|
| **SCRFD-10G** | ResNet Face Detector (ONNX) | 16.2 MB | 280 MB | ONNX Runtime CUDA |
| **ArcFace ResNet-50** | 512-d Face Recognition (ONNX) | 166.4 MB | 520 MB | ONNX Runtime CUDA |
| **InsightFace 2D-106** | Facial Landmark Alignment (ONNX) | 4.8 MB | 140 MB | ONNX Runtime CUDA |
| **6DRepNet** | Euler Angle Head Pose (ONNX) | 131.2 MB | 410 MB | ONNX Runtime CUDA |
| **L2CS-Net** | Spatial Gaze Tracking (ONNX) | 52.8 MB | 360 MB | ONNX Runtime CUDA |
| **Dual-Branch MobileNetV3** | Presentation Attack Detection (ONNX) | 18.5 MB | 210 MB | ONNX Runtime CUDA |
| **MiniFASNet V2** | Liveness Anti-Spoofing (PyTorch) | 8.2 MB | 190 MB | TorchScript CUDA |
| **YOLO11n Proctoring** | Multitask Proctoring Model (PyTorch) | 15.6 MB | 380 MB | Ultralytics Engine |
| **YOLO11n Person** | Isolated Person Detector (PyTorch) | 14.8 MB | 240 MB | Ultralytics Engine |
| **YOLO11n Phone** | Mobile Phone Detector (PyTorch) | 14.8 MB | 240 MB | Ultralytics Engine |
| **YOLO11n ONNX** | Optimized Multi-Object Engine (ONNX) | 15.2 MB | 210 MB | ONNX Runtime CUDA |
| **Total Coexisting Pipeline** | **Unified Execution Pipeline** | **~458.5 MB** | **~3,180 MB** | **GTX 1650 Ti Mobile** |

```
[================================ NVIDIA GTX 1650 Ti 4096 MB VRAM ===============================]
[ Models & Active Inference: 3,180 MB (77.6%) ][ OS / Windows Desktop Composition: 680 MB ][ Headroom: 236 MB ]
```

> [!TIP]
> **VRAM Ceiling Adherence:** The total VRAM consumption stabilizes at **~3.18 GB**, leaving sufficient headroom under the 4.0 GB physical boundary to prevent Out-Of-Memory (OOM) paging or desktop rendering stutters.

### 1.2 Computer Vision Frame Rate Performance

| Execution Mode | Target Resolution | Input Batch Size | Frame Rate (FPS) | Latency per Frame |
|---|---|---|---|---|
| **Full Synchronous Pipeline** | 640 x 480 (Webcam) | 1 | 18.4 FPS | ~54.3 ms |
| **Staggered Multi-Threaded** | 640 x 480 (Webcam) | 1 | 24.2 FPS | ~41.3 ms |
| **YOLO11n Single-Pass** | 640 x 480 (Webcam) | 1 | 38.6 FPS | ~25.9 ms |

---

## 2. Cloud Gemini AI Engine Benchmarks

Cloud-based conversational reasoning, session intelligence, and reporting are powered by the Google Gemini Developer API. Benchmarks were collected across 100 automated evaluation questions executing end-to-end through the backend orchestrator.

### 2.1 Measured Latency Distribution

```
Latency Distribution (100 Benchmark Queries):
-------------------------------------------------------------------------
Minimum Observed (Live Unthrottled):     942.10 ms
Time to First Token (TTFT Streaming):    652.40 ms
p50 (Median End-to-End Latency):       4,745.95 ms
p95 (95th Percentile Latency):         5,264.36 ms
Average Latency (with Backoff):        3,845.47 ms
Maximum Latency:                       5,340.12 ms
-------------------------------------------------------------------------
```

> [!NOTE]
> **Latency Characterization:** The p50 latency of 4,745 ms reflects the end-to-end benchmark run where the client automatically paced queries through exponential backoff to respect the 15 Requests Per Minute (RPM) free-tier rate limits. In isolated interactive usage without rate-limit throttling, single-query response time is **~942 ms**.

### 2.2 Time to First Token (TTFT) with Streaming
For interactive UI responsiveness, `POST /api/v1/ai/chat/stream` utilizes Server-Sent Events (SSE). 
- **Time to First Token:** ~650 ms
- Users observe the model generating tokens almost immediately, eliminating perceived latency while the complete reasoning chain concludes.

---

## 3. Hybrid RAG Knowledge Retrieval Performance

The hybrid knowledge retrieval engine combines dense semantic embeddings with BM25 Okapi lexical matching.

```
+-------------------------------------------------------------------------+
|                  Query: "What is the suspicious gaze threshold?"        |
+------------------------------------+------------------------------------+
                                     |
                 +-------------------+-------------------+
                 |                                       |
                 v (Thread 1)                            v (Thread 2)
+---------------------------------+     +---------------------------------+
|       BM25 Okapi Lexical        |     |      Gemini Vector Cosine       |
|  - In-memory inverted index     |     |  - 3072-d dense vectors         |
|  - Stopword filtering & TF-IDF  |     |  - Dot product / Cosine scoring |
|  - Latency: 1.15 ms             |     |  - Latency: 3.42 ms             |
+---------------------------------+     +---------------------------------+
                 |                                       |
                 +-------------------+-------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
|                   Reciprocal Rank / Score Fusion                        |
|  - Formula: Final_Score = 0.65 * Dense + 0.35 * BM25                    |
|  - Re-ranking & Top-K Slicing: 0.38 ms                                  |
|  - Total Retrieval Overhead: 4.95 ms                                    |
+-------------------------------------------------------------------------+
```

- **Lexical Index Memory Overhead:** < 2 MB for 20 institutional policy documents.
- **Vector Search Latency:** 3.42 ms across active document shards.
- **Combined Hybrid Pipeline:** < 5 ms total retrieval overhead.

---

## 4. Token Economics & Cost Optimization

NeuroProctor leverages **Google Gemini 3.5 Flash** as its primary reasoning engine, yielding industry-leading cost efficiency compared to legacy models:

### 4.1 Token Profile per Request Type

| Request Type | Avg Input Tokens | Avg Output Tokens | Total Tokens | Est. Cost / Query (USD) |
|---|---|---|---|---|
| **Simple Navigation / Support** | 220 tokens | 95 tokens | 315 tokens | **$0.000045** |
| **System Knowledge Q&A** | 410 tokens | 165 tokens | 575 tokens | **$0.000080** |
| **Session Intelligence Q&A** | 580 tokens | 210 tokens | 790 tokens | **$0.000106** |
| **15-Point Report Generation** | 1,420 tokens | 850 tokens | 2,270 tokens | **$0.000361** |
| **Cross-Session Analytics** | 1,850 tokens | 620 tokens | 2,470 tokens | **$0.000324** |

### 4.2 Cost Projection (Institutional Scale)

Based on official Google Gemini Developer API pricing ($0.075 per 1M input tokens, $0.30 per 1M output tokens):

```
+-------------------------------------------------------------------------+
|               Institutional Examination Scale (10,000 Exams)             |
|                                                                         |
|  - 10,000 Full Examination Sessions                                     |
|  - 50,000 Interactive Q&A Inquiries (5 per exam)                         |
|  - 10,000 Full 15-Point Automated Reports                              |
|                                                                         |
|  Estimated Monthly API Cost:                                            |
|    50,000 Q&A Queries  @ $0.000080/query =   $4.00                      |
|    10,000 Full Reports @ $0.000361/report = $3.61                      |
|    --------------------------------------------------                   |
|    Total Estimated AI API Cost:              $7.61 USD / 10,000 exams    |
+-------------------------------------------------------------------------+
```

---

## 5. Production Scalability & Recommended Optimizations

To scale beyond single-instance deployment into a nationwide LMS deployment:

1. **Persistent Vector Store (pgvector / Qdrant):**
   - Transition the in-memory numpy cosine similarity matrix to PostgreSQL with `pgvector` or a dedicated Qdrant cluster for multi-million document corpora.
2. **Redis Query Response Caching:**
   - Implement an LRU Redis cache for recurring institutional knowledge queries (e.g., *"What is the policy for calculator use?"*), serving static answers in < 10 ms with zero API cost.
3. **Batch Video Keyframe Extraction:**
   - Run video segmentation and timecode indexing as asynchronous background Celery/Redis tasks immediately upon exam recording upload.
4. **Local TensorRT Compilation:**
   - Compile SCRFD and ArcFace ONNX models into native NVIDIA TensorRT `.engine` plans to boost local vision frame rate from 24 FPS to 45+ FPS.
