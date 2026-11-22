import os
import shutil
import sqlite3
import uuid
from datetime import datetime, timezone, timedelta

db_path = "artifacts/neuroproctor_persistent.db"
bak_path = "artifacts/neuroproctor_persistent.db.bak"

# 1. Verify backup
if not os.path.exists(bak_path):
    shutil.copyfile(db_path, bak_path)
    print(f"Created backup at {bak_path}")
else:
    print(f"Backup already exists at {bak_path} ({os.path.getsize(bak_path)} bytes)")

conn = sqlite3.connect(db_path)
c = conn.cursor()

# Find test group sessions
test_patterns = [
    "NP-BUG-",
    "Isolated Acceptance Test Session",
    "Automated Verification Session",
    "Final Fall 2026 CS-401 Examination (179533",
    "Unified Exam & Session Test",
    "Distributed Systems Midterm Automated Test"
]

c.execute("SELECT id, session_code, title, exam_id FROM group_sessions")
all_sessions = c.fetchall()

test_session_ids = []
test_exam_ids = set()

for s_id, s_code, s_title, exam_id in all_sessions:
    if any(pat in s_title for pat in test_patterns):
        test_session_ids.append(s_id)
        # Check if the linked exam is also an automated test exam
        c.execute("SELECT id, title, is_demo FROM demo_exams WHERE id = ?", (exam_id,))
        exam_row = c.fetchone()
        if exam_row:
            e_title = exam_row[1]
            if any(pat in e_title for pat in test_patterns) or any(t in e_title.lower() for t in ["test", "automation", "scoped", "mid"]):
                test_exam_ids.add(exam_id)

print(f"Candidate test sessions to delete: {len(test_session_ids)}")
print(f"Candidate test exams to delete: {len(test_exam_ids)}")

# Dependent records count
c.execute(f"SELECT count(*) FROM session_participants WHERE group_session_id IN ({','.join(['?']*len(test_session_ids))})", test_session_ids)
part_count = c.fetchone()[0]

c.execute(f"SELECT count(*) FROM group_session_assignment_history WHERE group_session_id IN ({','.join(['?']*len(test_session_ids))})", test_session_ids)
hist_count = c.fetchone()[0]

print(f"Dependent session_participants to delete: {part_count}")
print(f"Dependent group_session_assignment_history to delete: {hist_count}")

# Perform safe delete
c.execute(f"DELETE FROM session_participants WHERE group_session_id IN ({','.join(['?']*len(test_session_ids))})", test_session_ids)
c.execute(f"DELETE FROM group_session_assignment_history WHERE group_session_id IN ({','.join(['?']*len(test_session_ids))})", test_session_ids)
c.execute(f"DELETE FROM group_sessions WHERE id IN ({','.join(['?']*len(test_session_ids))})", test_session_ids)

if test_exam_ids:
    exam_id_list = list(test_exam_ids)
    c.execute(f"DELETE FROM demo_exams WHERE id IN ({','.join(['?']*len(exam_id_list))})", exam_id_list)

conn.commit()
print("Test sessions and dependent records successfully deleted.")

# Inspect remaining group sessions and exams
c.execute("SELECT id, session_code, title, status FROM group_sessions")
remaining_sessions = c.fetchall()
print(f"\nRemaining group_sessions: {len(remaining_sessions)}")
for s in remaining_sessions:
    print(f"  {s}")

c.execute("SELECT id, title, course_code, status FROM demo_exams")
remaining_exams = c.fetchall()
print(f"\nRemaining demo_exams: {len(remaining_exams)}")
for e in remaining_exams:
    print(f"  {e}")
