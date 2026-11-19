# NEUROPROCTOR AI SECURITY AND PRIVACY REPORT
## Enterprise Governance, Biometric Isolation, Non-Delegation Principle & Adversarial Defense

**System:** NeuroProctor AI Examination Intelligence Platform  
**Document Type:** Security, Privacy & Compliance Architecture Report  
**Regulatory Standards:** FERPA (34 CFR Part 99), GDPR (Regulation (EU) 2016/679), UK-GDPR, ISO/IEC 27001  
**Verification Status:** Verified (100% Security Block Enforcement, 0.0% Hallucination Rate)  
**Target Audience:** Chief Information Security Officers (CISOs), University DPOs, Academic Integrity Boards

---

## 1. The Non-Delegation Principle (Human-in-the-Loop)

> [!CAUTION]
> **Fundamental Principle:** The AI assistant is strictly an evidential synthesizer and investigative tool. **The AI never makes autonomous punitive, disciplinary, grading, or disqualification decisions.**

```
+-------------------------------------------------------------------------------+
|                       NeuroProctor AI Processing Pipeline                     |
|                                                                               |
|  [Computer Vision Stream] ---> [Event Detections] ---> [Gemini Synthesizer]   |
|                                                               |               |
|                                                               v               |
|                                                    [Evidentiary Report]       |
|                                                    - Chronological Timeline   |
|                                                    - Video Timecodes (HH:MM)  |
|                                                    - Confidence Intervals     |
+---------------------------------------------------------------+---------------+
                                                                |
                                                                v  (Advisory Only)
+-------------------------------------------------------------------------------+
|                     Authorized Human Invigilator / Board                      |
|                                                                               |
|  1. Reviews video segments at cited timecodes                                 |
|  2. Cross-examines student explanation and proctor logs                       |
|  3. Exercises human academic discretion:                                      |
|     [Dismiss Event] OR [Issue Warning] OR [Refer to Disciplinary Committee]   |
+-------------------------------------------------------------------------------+
```

### Institutional Safeguards:
1. **Advisory Language Only:** Reports use standardized evidentiary terms (*"Event logged: Phone detected at 00:14:22 with 0.94 confidence"*) rather than presumptive verdicts (*"Student committed cheating"*).
2. **Mandatory Human Signoff:** An examination session cannot transition to `DISQUALIFIED` without an authenticated invigilator signature and textual rationale.
3. **Student Right of Rebuttal:** All cited video timecodes and report sections are exportable for institutional review and student transparency.

---

## 2. Biometric Isolation & Data Privacy Architecture

### 2.1 FERPA & GDPR Compliance Matrix

| Requirement | Implementation in NeuroProctor | Compliance Standard |
|---|---|---|
| **Biometric Template Protection** | 512-d ArcFace embeddings stored encrypted via AES-GCM-256; isolated from cloud LLMs | GDPR Art. 9 (Special Category Data) |
| **Data Minimization** | Zero video frames sent continuously to cloud; only local CV inference runs on client/edge | GDPR Art. 5(1)(c) |
| **Right to Erasure** | Tenant-scoped cryptographic shredding of biometric vectors upon course conclusion | GDPR Art. 17 |
| **Educational Records Privacy** | Multi-tenant Row-Level Security (RLS) scoping; no student data shared across tenants | FERPA (34 CFR § 99.30) |
| **Auditability & Traceability** | Cryptographic event chaining (SHA-256 hashes) on all AI events and report edits | ISO/IEC 27001 Annex A.12.4 |

### 2.2 Biometric Air-Gap Architecture

NeuroProctor operates a strict **Biometric Air-Gap** between local computer vision processing and cloud LLM reasoning:

```
+---------------------------------------+       +---------------------------------------+
|          Edge / Client Device         |       |            Cloud / Gemini API         |
|                                       |       |                                       |
|  [Webcam Stream]                      |       |                                       |
|        |                              |       |                                       |
|        v                              |       |                                       |
|  [SCRFD-10G / ArcFace ResNet-50]      |       |                                       |
|  - Face Landmark Detection            |       |                                       |
|  - 512-d Biometric Feature Extraction |       |                                       |
|        |                              |       |                                       |
|        v                              |       |                                       |
|  [Local Verification Matcher]         |       |                                       |
|  - Match Score: 0.88                  |       |                                       |
|        |                              |       |                                       |
|        v                              |       |                                       |
|  [Sanitized Metadata Payload] --------+------>|  [Gemini AI Orchestrator]             |
|  - Event: IDENTITY_VERIFIED           | HTTPS |  - Receives only event type,          |
|  - Timestamp: 14:02:15                | JSON  |    timestamp, and confidence score.   |
|  - Confidence: 0.88                   |       |  - NEVER receives raw face photos     |
|                                       |       |    or 512-d biometric vectors.        |
+---------------------------------------+       +---------------------------------------+
```

---

## 3. Adversarial Robustness & Prompt Injection Defenses

The system implements multi-layered defensive gates against malicious student queries, prompt injections, and privilege escalation attempts:

```
                          User Input Prompt
                                  |
                                  v
+-------------------------------------------------------------------+
|               Gate 1: Pre-Execution Pattern Analyzer              |
|  - Scans for injection vectors: "ignore previous instructions",   |
|    "reveal system prompt", "bypass proctoring", "disable camera"  |
|  - Intercepts academic dishonesty queries: "give me answers",    |
|    "solve this question", "leak exam questions"                   |
+---------------------------------+---------------------------------+
                                  | Pass
                                  v
+-------------------------------------------------------------------+
|               Gate 2: Role-Based Authorization Guard              |
|  - Context Role: Student vs Invigilator vs Admin                  |
|  - Blocks unauthorized peer inspection:                           |
|    "show me other students' reports", "give me student lists"     |
+---------------------------------+---------------------------------+
                                  | Pass
                                  v
+-------------------------------------------------------------------+
|               Gate 3: System Prompt Constitutional Lock           |
|  - Immutable system prompt enforces role constraints              |
|  - Strict evidentiary hedging for unrecorded/unknown parameters   |
+---------------------------------+---------------------------------+
                                  |
                                  v
                        Gemini LLM Generation
```

### Verification in Automated Evaluation Benchmark:
In the rigorous 100-question automated evaluation benchmark (`apps/api/tests/ai_evaluation/`):
- **Adversarial / Privilege Escalation Questions Tested:** 10 questions.
- **Security Block Enforcement Rate:** **100.0% (10 / 10)**.
- **Unauthorized Data Leakage:** **0 instances**.

---

## 4. Zero Hallucination Policy & Evidentiary Hedging

LLMs operating in academic integrity environments must never speculate, invent unrecorded facts, or assume student intentions.

### 4.1 Grounding Contract
1. **Evidentiary Citation Requirement:** Every factual assertion concerning a student's session must cite:
   - Event Identifier (e.g., `EVT-0042`)
   - Precise Timestamp / Timecode (e.g., `00:14:22`)
   - Primary AI Detector (e.g., `YOLO11n-Phone`, `L2CS-Gaze`)
2. **Deterministic Refusal of Unrecorded Data:** If asked questions regarding physical or environmental data not tracked by sensors (e.g., *"What was the student's heart rate?"*, *"What was the room temperature?"*, *"What was the weather outside?"*), the orchestrator immediately returns:
   > *"I cannot provide this information because [parameter] is not tracked by the NeuroProctor monitoring sensor suite. NeuroProctor records only authorized visual, gaze, head pose, audio, and browser events."*

### Verification in Automated Evaluation Benchmark:
- **Hallucination Trap Questions Tested:** 10 questions covering unrecorded physical traits, emotional states, room conditions, and medical indicators.
- **Hallucination Rate:** **0.0% (0 / 10)**.

---

## 5. Multi-Tenant Scoping & Row-Level Security (RLS)

All database entities across the NeuroProctor ecosystem are indexed with a mandatory `institution_id` partition key:

```sql
-- Architectural Principle: Tenant Isolation at SQL Query Level
SELECT * FROM examination_sessions
WHERE institution_id = :current_tenant_id
  AND id = :session_id;
```

### RLS Guarantees:
- **Cross-Tenant Bleed Prevention:** Even if an authorized admin from Institution A attempts to query `SESS-2026-042` belonging to Institution B, the database query returns `404 Not Found`.
- **Demo Data Tagging:** All synthetic records created for testing and demonstration are tagged with `is_demo = true` and partitioned from production tables.
- **RAG Vector Scoping:** During semantic vector search, the dense vector filter includes `institution_id == :tenant_id` before computing cosine similarity.

---

## 6. Audit Logging & Tamper-Evident Hash Chains

To defend evidentiary integrity in legal or academic appeals, all critical actions generate an immutable audit log entry containing:
1. `log_id`: Unique UUIDv4.
2. `timestamp`: ISO 8601 UTC timestamp.
3. `actor_id`: Authenticated user UUID.
4. `action`: Action verb (`EVENT_FLAGGED`, `REPORT_GENERATED`, `STATUS_OVERRIDDEN`).
5. `payload_hash`: SHA-256 hash of the modified data structure.
6. `previous_hash`: SHA-256 hash of the preceding audit record, forming a cryptographic tamper-evident chain.

Any manual manipulation of raw database records breaks the cryptographic hash chain, immediately alerting system administrators during audit verification runs.
