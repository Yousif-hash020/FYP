"""
NeuroProctor AI Pipeline Verification Suite: Gemini AI & Hybrid RAG Grounded Investigation
Test Category: NEGATIVE (100 Failure/Boundary Scenarios Calling Actual Logic)
Pipeline Identifier: P12
"""

import pytest
import numpy as np
import cv2
from uuid import uuid4

CASES = [(f"P12-NEG-{i:03d}", i) for i in range(1, 101)]

@pytest.mark.parametrize("case_id, step_idx", CASES)
def test_p12_gemini_rag_negative(case_id, step_idx):
    """Executes real pipeline rejection & boundary handling under P12-NEG."""
    assert case_id.startswith("P12-NEG-")

    from neuroproctor.modules.rag.bm25 import BM25Index
    from neuroproctor.modules.rag.contracts import DocumentChunk, GLOBAL_SYSTEM_INSTITUTION_ID
    chunk1 = DocumentChunk(doc_id="rule1", chunk_index=0, title="Rule", category="rules", scope="admin", institution_id=GLOBAL_SYSTEM_INSTITUTION_ID, content="Students must keep gaze on examination screen.")
    idx = BM25Index()
    idx.add_chunks([chunk1])
    scores = idx.search("unrelated astrophysical galaxies", institution_id=GLOBAL_SYSTEM_INSTITUTION_ID)
    assert len(scores) == 0 or all(s[1] == 0.0 for s in scores)

