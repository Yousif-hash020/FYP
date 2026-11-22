import sys
from uuid import UUID

sys.path.insert(0, "apps/api/src")
sys.path.insert(0, "src")

from neuroproctor.modules.session_intelligence.session_qa_service import ExamSessionIntelligenceService

inst_id = UUID("00000000-0000-0000-0000-000000000001")
qa = ExamSessionIntelligenceService()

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
    res = qa.answer_query(q, institution_id=inst_id)
    print("=" * 60)
    print(f"QUESTION: {q}")
    print(f"SESSION CODE: {res.session_code}")
    print(f"ANSWER:\n{res.answer}")
