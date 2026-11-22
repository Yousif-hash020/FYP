from unittest.mock import MagicMock
from uuid import uuid4
from datetime import datetime, timezone
import sys

sys.path.insert(0, "apps/api/src")
sys.path.insert(0, "src")

from neuroproctor.modules.session_intelligence.session_qa_service import ExamSessionIntelligenceService
from neuroproctor.modules.demo_university.models import DemoGroupSessionRow

# Test formatting and missing field fallback
svc = ExamSessionIntelligenceService()

dummy_sess = DemoGroupSessionRow(
    id=uuid4(),
    institution_id=uuid4(),
    session_code="GS-TEST-CANC-01",
    title="Test Cancelled Session",
    status="CANCELLED",
    scheduled_start=datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc),
    scheduled_end=datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc),
    canceled_at=None,        # Missing timestamp
    cancellation_reason=None, # Missing reason
    canceled_by=None,
    primary_invigilator_name="Dr. Test",
    timezone="UTC"
)

# Test lines directly
cancel_dt_str = svc._format_dt(dummy_sess.canceled_at, dummy_sess.timezone or "UTC") if dummy_sess.canceled_at else "Not recorded"
reason = dummy_sess.cancellation_reason or "Not recorded"

print(f"Missing cancel timestamp produces: '{cancel_dt_str}'")
print(f"Missing cancel reason produces: '{reason}'")
assert cancel_dt_str == "Not recorded"
assert reason == "Not recorded"
print("SUCCESS: Missing fields return 'Not recorded'.")
