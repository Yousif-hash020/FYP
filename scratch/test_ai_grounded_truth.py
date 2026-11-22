import sys
from uuid import UUID

sys.path.insert(0, "apps/api/src")
sys.path.insert(0, "src")

from neuroproctor.modules.session_intelligence.session_qa_service import ExamSessionIntelligenceService

service = ExamSessionIntelligenceService()
inst_id = UUID("00000000-0000-0000-0000-000000000001")

queries = [
    # 1. Real scheduled session
    ("Real scheduled session GS-CS101-01", "What is the schedule and status for GS-CS101-01?"),
    ("Real scheduled session GS-D19A0507", "Tell me about session GS-D19A0507"),
    
    # 2. Real completed session
    ("Real completed session", "What completed examination sessions have taken place?"),
    
    # 3. Real canceled session
    ("Real canceled session", "Were any examination sessions cancelled? What were the reasons?"),
    
    # 4. Absent session
    ("Absent session code", "What is the status of examination session GS-NONEXISTENT-999?"),
    
    # 5. Attendance query
    ("Attendance query", "How many students attended the CS101 exam GS-CS101-01?"),
]

for label, q in queries:
    res = service.answer_query(
        question=q,
        institution_id=inst_id,
        user_role="university_admin"
    )
    print(f"\n==========================================")
    print(f"QUERY [{label}]: {q}")
    print(f"STATUS: {res.human_review_status} | GROUNDED: {res.is_grounded}")
    print(f"ANSWER:\n{res.answer}")
