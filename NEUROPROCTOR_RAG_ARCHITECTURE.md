# NEUROPROCTOR HYBRID RAG ARCHITECTURE
## Enterprise Retrieval-Augmented Generation & Multi-Tenant Knowledge Engine

**Module Location:** `apps/api/src/neuroproctor/modules/rag/`  
**Embedding Model:** Google Gemini Embedding 001 (`models/gemini-embedding-001`)  
**Vector Dimensions:** 3,072-dimensional normalized dense vectors  
**Lexical Search Engine:** BM25 Okapi ($k_1 = 1.5, b = 0.75$)  
**Tenant Scoping:** PostgreSQL Row-Level Security & Metadata-Filtered In-Memory Index  
**Date:** November 17, 2026  

---

## 1. Hybrid Retrieval Architectural Overview

NeuroProctor combines dense semantic vector embeddings with exact keyword lexical scoring to achieve high recall and precision across specialized examination, legal, and proctoring vocabularies.

```
USER QUERY: "What models are used for face verification and head pose?"
                          |
             +------------+------------+
             |                         |
             v                         v
+------------------------+ +------------------------+
|    BM25 LEXICAL ENGINE | |  DENSE SEMANTIC ENGINE |
| (Okapi Token Matcher)  | | (Gemini Embedding 001) |
+------------------------+ +------------------------+
             |                         |
    Raw BM25 Scores            Cosine Similarities
             |                         |
             v                         v
+------------------------+ +------------------------+
| Min-Max Score Norm     | | Vector Normalization   |
| (Weight: 0.35)         | | (Weight: 0.65)         |
+------------------------+ +------------------------+
             |                         |
             +------------+------------+
                          |
                          v
         +----------------------------------+
         |     SCORE FUSION & RERANKER      |
         | Score = 0.65*Dense + 0.35*BM25   |
         +----------------------------------+
                          |
                          v
         +----------------------------------+
         |   TENANT & SCOPE FILTER (RLS)    |
         | (institution_id, allowed_scopes) |
         +----------------------------------+
                          |
                          v
+----------------------------------------------------+
|  TOP-K GROUNDED CITATIONS INJECTED INTO PROMPT     |
|  [DOC-MOD-001] ArcFace ResNet-50 (512-d)           |
|  [DOC-SYS-001] SCRFD-10G, 6DRepNet SO(3) Euler     |
+----------------------------------------------------+
```

---

## 2. Ingestion & Chunking Strategy

1. **Document Structure:** Documents are split into semantic paragraph blocks ($\approx 300-600$ characters).
2. **Asynchronous Batch Embedding:** Uses `asyncio.gather` with `gemini_client.embed_content()` to embed entire institutional catalogs in under 2 seconds.
3. **Deterministic Local Fallback:** In offline test environments, uses cryptographic SHA-256 trigonometric projections ($L_2$ normalized to unit length) to guarantee test execution without external API dependencies.

---

## 3. Strict Multi-Tenant Isolation & Role Scoping

Every chunk contains strict authorization metadata:
- `institution_id`: Cryptographically verified UUID. Chunks from Institution A are never retrieved for Institution B.
- `scope`:
  - `public`: Available to all unauthenticated and guest users (e.g., general integrity rules).
  - `student`: Available to enrolled students (setup guides, appeal instructions, FAQs).
  - `invigilator`: Available to staff and proctors (incident resolution protocols, review instructions).
  - `admin`: Restricted to university and exam administrators (model cards, hardware tuning, LMS configurations).

### Biometric Template Prohibition:
ArcFace 512-dimensional biometric identity templates are stored in dedicated encrypted tables and are **STRICTLY EXCLUDED** from the RAG knowledge store. RAG indexes only policy documentation and technical specifications.

---

## 4. Citation Output & Grounding Structure

Every retrieved document chunk injected into the LLM context yields a verifiable citation:

```json
{
  "doc_id": "DOC-MOD-001",
  "title": "Model Card: ArcFace ResNet-50 Face Verification",
  "category": "ai_model_card",
  "scope": "admin",
  "chunk_index": 0,
  "snippet": "The ArcFace ResNet-50 ONNX model extracts 512-dimensional facial embeddings using additive angular margin loss...",
  "relevance_score": 0.8605
}
```
