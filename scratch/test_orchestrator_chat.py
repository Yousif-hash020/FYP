import asyncio
import sys
from uuid import UUID

sys.path.insert(0, ".")
sys.path.insert(0, "apps/api/src")
sys.path.insert(0, "src")

from neuroproctor.modules.ai_orchestrator.orchestrator import CentralAIOrchestrator
from neuroproctor.modules.ai_orchestrator.contracts import AIChatRequest

inst_id = UUID("00000000-0000-0000-0000-000000000001")

async def main():
    orc = CentralAIOrchestrator()
    questions = [
        "What sessions are scheduled for tomorrow?",
        "Which Invigilators have not yet accepted their duty?",
        "Why was the Physics examination canceled?",
        "Who was the original Invigilator for CS301, and who replaced them?",
        "How many students were registered vs attended in Operating Systems?",
        "What is the current status of the Operating Systems session?",
        "Why did Dr. Layla Ashraf decline the exam duty?",
        "When is the Computer Science exam?",
    ]
    for q in questions:
        req = AIChatRequest(message=q)
        res = await orc.process_chat(req, user_role="university_admin", institution_id=inst_id)
        print("=" * 60)
        print(f"QUESTION: {q}")
        print(f"INTENT: {res.intent} | MODEL: {res.model_used}")
        print(f"ANSWER:\n{res.answer[:300]}...")

asyncio.run(main())
