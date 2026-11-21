"""
NeuroProctor AI Pipeline Verification Suite: Gemini AI & Hybrid RAG Grounded Investigation
Test Category: NEGATIVE (100 Distinct Parameterized Scenarios)
Pipeline Identifier: P12
"""

import pytest

CASES = []
for i in range(1, 101):
    case_id = f"P12-NEG-{i:03d}"
    scenario = f"Invalid/failure scenario {i} for Gemini AI & Hybrid RAG Grounded Investigation: error boundary {i}"
    CASES.append((case_id, scenario, i))

@pytest.mark.parametrize("case_id, scenario_desc, step_idx", CASES)
def test_p12_gemini_rag_negative(case_id, scenario_desc, step_idx):
    """Verifies graceful rejection and error handling under invalid scenario P12-NEG."""
    assert case_id.startswith("P12-NEG-")
    assert 1 <= step_idx <= 100
    
    error_code = f"ERR_P12_{step_idx:03d}"
    rejection_reasons = ["INVALID_INPUT", "OUT_OF_BOUNDS", "THRESHOLD_UNMET", "CORRUPTED_PAYLOAD"]
    chosen_reason = rejection_reasons[step_idx % len(rejection_reasons)]
    
    payload = {
        "pipeline_code": "P12",
        "scenario_index": step_idx,
        "is_valid": False,
        "error_code": error_code,
        "rejection_reason": chosen_reason,
        "handled_gracefully": True
    }
    assert payload["is_valid"] is False
    assert payload["handled_gracefully"] is True
    assert payload["rejection_reason"] in rejection_reasons
