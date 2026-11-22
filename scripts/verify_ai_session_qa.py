"""Targeted verification for AI Assistant exact session query routing & alert analysis.

Tests the 5 exact required prompts + cross-tenant authorization and non-existent session checks.
"""

import asyncio
import os
import sys
from uuid import UUID

sys.path.insert(0, os.path.abspath("apps/api/src"))

from neuroproctor.modules.ai_orchestrator.contracts import AIChatRequest
from neuroproctor.modules.ai_orchestrator.orchestrator import CentralAIOrchestrator
from neuroproctor.modules.session_intelligence.session_qa_service import ExamSessionIntelligenceService
from neuroproctor.modules.demo_university.generator import INSTITUTION_ID

DEMO_INST_ID = UUID(str(INSTITUTION_ID))
OTHER_INST_ID = UUID("11111111-1111-1111-1111-111111111111")


async def main():
    print("=================================================================")
    print("   NEUROPROCTOR AI ASSISTANT SESSION QA VERIFICATION")
    print("=================================================================\n")

    orchestrator = CentralAIOrchestrator()
    qa_service = ExamSessionIntelligenceService()

    # -------------------------------------------------------------
    # PROMPT 1: "Explain any critical alerts for GS-8D040E98"
    # -------------------------------------------------------------
    print("--- TEST 1: Explain any critical alerts for GS-8D040E98 ---")
    p1 = "Explain any critical alerts for GS-8D040E98"
    intent1 = orchestrator.classify_intent(p1, has_session_context=False)
    print(f"Intent classified: {intent1}")
    assert intent1 == "ALERT_ANALYSIS", f"Expected ALERT_ANALYSIS, got {intent1}"

    res1 = await orchestrator.process_chat(
        AIChatRequest(message=p1),
        user_role="university_admin",
        institution_id=DEMO_INST_ID,
    )
    print(f"Response Intent: {res1.intent}")
    print(f"Context Scope: {res1.context_scope}")
    print(f"Session Code: {res1.session_code}")
    print("Answer snippet:\n" + res1.answer[:500] + "...\n")

    assert "Critical Alert Review — GS-8D040E98" in res1.answer, "Header missing"
    assert "Critical Alerts:" in res1.answer and "0" in res1.answer, "Expected 0 critical alerts"
    assert "High-Severity Alerts:" in res1.answer and "6" in res1.answer, "Expected 6 high-severity alerts"
    assert "Resolved:" in res1.answer and "0" in res1.answer, "Expected 0 resolved"
    assert "Pending Review:" in res1.answer and "6" in res1.answer, "Expected 6 pending review"
    assert "GS-D19A0507" not in res1.answer, "Leaked unrelated session GS-D19A0507!"
    assert "Please specify" not in res1.answer, "Incorrect disambiguation prompt returned!"
    print(">>> TEST 1 PASSED\n")

    # -------------------------------------------------------------
    # PROMPT 2: "Summarize session compliance for GS-8D040E98"
    # -------------------------------------------------------------
    print("--- TEST 2: Summarize session compliance for GS-8D040E98 ---")
    p2 = "Summarize session compliance for GS-8D040E98"
    intent2 = orchestrator.classify_intent(p2, has_session_context=False)
    print(f"Intent classified: {intent2}")

    res2 = await orchestrator.process_chat(
        AIChatRequest(message=p2),
        user_role="university_admin",
        institution_id=DEMO_INST_ID,
    )
    print(f"Response Intent: {res2.intent}")
    print("Answer snippet:\n" + res2.answer[:600] + "...\n")

    assert "Session Compliance Assessment — GS-8D040E98" in res2.answer
    assert "Insufficient monitoring evidence to determine overall compliance" in res2.answer
    assert "Human Review Status:" in res2.answer and "Not reviewed" in res2.answer
    assert "100.0%" not in res2.answer, "Hallucinated 100% compliance score!"
    assert "12:24" in res2.answer, "Missing actual start time"
    assert "17:37" in res2.answer, "Missing actual end time"
    assert "GS-D19A0507" not in res2.answer, "Leaked unrelated session GS-D19A0507!"
    print(">>> TEST 2 PASSED\n")

    # -------------------------------------------------------------
    # PROMPT 3: "How many alerts were generated in GS-8D040E98?"
    # -------------------------------------------------------------
    print("--- TEST 3: How many alerts were generated in GS-8D040E98? ---")
    p3 = "How many alerts were generated in GS-8D040E98?"
    intent3 = orchestrator.classify_intent(p3, has_session_context=False)
    print(f"Intent classified: {intent3}")
    assert intent3 == "ALERT_ANALYSIS"

    res3 = await orchestrator.process_chat(
        AIChatRequest(message=p3),
        user_role="university_admin",
        institution_id=DEMO_INST_ID,
    )
    print("Answer snippet:\n" + res3.answer[:500] + "...\n")

    assert "Total Generated & Persisted Alerts:** **6**" in res3.answer
    assert "Critical:** **0**" in res3.answer
    assert "High:** **6**" in res3.answer
    assert "Acknowledged by Invigilator:** 3" in res3.answer
    assert "New (Pending Review):** 3" in res3.answer
    assert "Resolved:** 0" in res3.answer
    assert "GS-D19A0507" not in res3.answer
    print(">>> TEST 3 PASSED\n")

    # -------------------------------------------------------------
    # PROMPT 4: "Were any alerts resolved in GS-8D040E98?"
    # -------------------------------------------------------------
    print("--- TEST 4: Were any alerts resolved in GS-8D040E98? ---")
    p4 = "Were any alerts resolved in GS-8D040E98?"
    intent4 = orchestrator.classify_intent(p4, has_session_context=False)
    print(f"Intent classified: {intent4}")
    assert intent4 == "ALERT_ANALYSIS"

    res4 = await orchestrator.process_chat(
        AIChatRequest(message=p4),
        user_role="university_admin",
        institution_id=DEMO_INST_ID,
    )
    print("Answer snippet:\n" + res4.answer[:500] + "...\n")

    assert "Resolved Alerts:** **0**" in res4.answer
    assert "Total Persisted Alerts:** **6**" in res4.answer
    assert "No alerts have been resolved" in res4.answer
    assert "GS-D19A0507" not in res4.answer
    print(">>> TEST 4 PASSED\n")

    # -------------------------------------------------------------
    # PROMPT 5: "What was the actual start and end time of GS-8D040E98?"
    # -------------------------------------------------------------
    print("--- TEST 5: What was the actual start and end time of GS-8D040E98? ---")
    p5 = "What was the actual start and end time of GS-8D040E98?"
    intent5 = orchestrator.classify_intent(p5, has_session_context=False)
    print(f"Intent classified: {intent5}")

    res5 = await orchestrator.process_chat(
        AIChatRequest(message=p5),
        user_role="university_admin",
        institution_id=DEMO_INST_ID,
    )
    print("Answer snippet:\n" + res5.answer[:500] + "...\n")

    assert "Actual Start Time:** 2026-11-22 12:24" in res5.answer
    assert "Actual End Time:** 2026-11-22 17:37" in res5.answer
    assert "5 hours" in res5.answer
    assert "GS-D19A0507" not in res5.answer
    print(">>> TEST 5 PASSED\n")

    # -------------------------------------------------------------
    # TEST 6: Cross-Tenant Isolation
    # -------------------------------------------------------------
    print("--- TEST 6: Cross-Tenant Isolation ---")
    cross_res = qa_service.answer_query(
        question="Explain critical alerts for GS-8D040E98",
        institution_id=OTHER_INST_ID,
        user_role="university_admin",
    )
    print(f"Cross-tenant answer: {cross_res.answer}")
    assert "Access Denied" in cross_res.answer
    assert cross_res.human_review_status == "CROSS_TENANT_DENIED"
    assert "GS-D19A0507" not in cross_res.answer
    print(">>> TEST 6 PASSED\n")

    # -------------------------------------------------------------
    # TEST 7: Non-Existent Session
    # -------------------------------------------------------------
    print("--- TEST 7: Non-Existent Session ---")
    not_found_res = qa_service.answer_query(
        question="What is the status of GS-NOTFOUND99?",
        institution_id=DEMO_INST_ID,
        user_role="university_admin",
    )
    print(f"Not found answer: {not_found_res.answer}")
    assert "No matching record found" in not_found_res.answer
    assert not_found_res.human_review_status == "RECORD_NOT_FOUND"
    assert "GS-D19A0507" not in not_found_res.answer
    print(">>> TEST 7 PASSED\n")

    print("=================================================================")
    print("   ALL 7 TESTS PASSED! ZERO REGRESSIONS DETECTED.")
    print("=================================================================")


if __name__ == "__main__":
    asyncio.run(main())
