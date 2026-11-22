import sqlite3

conn = sqlite3.connect('artifacts/neuroproctor_persistent.db')
c = conn.cursor()

c.execute("""
    SELECT s.id, s.session_code, s.title, s.exam_id, s.exam_title, s.status, s.assignment_status, s.created_at,
           (SELECT count(*) FROM session_participants p WHERE p.group_session_id = s.id) as part_count,
           (SELECT count(*) FROM group_session_assignment_history h WHERE h.group_session_id = s.id) as hist_count
    FROM group_sessions s
    ORDER BY s.created_at
""")
rows = c.fetchall()

test_patterns = [
    "NP-BUG-",
    "Isolated Acceptance Test Session",
    "Automated Verification Session",
    "Final Fall 2026 CS-401 Examination (179533",
    "Unified Exam & Session Test",
    "Distributed Systems Midterm Automated Test"
]

test_sessions = []
genuine_sessions = []

for r in rows:
    title = r[2]
    is_test = any(pat in title for pat in test_patterns)
    if is_test:
        test_sessions.append(r)
    else:
        genuine_sessions.append(r)

print(f"Total sessions: {len(rows)}")
print(f"Identified test sessions ({len(test_sessions)}):")
for s in test_sessions:
    print(f"  ID: {s[0]} | Code: {s[1]} | Title: {s[2]} | Status: {s[5]} | Duty: {s[6]} | Parts: {s[8]} | Hist: {s[9]}")

print(f"\nIdentified genuine sessions ({len(genuine_sessions)}):")
for s in genuine_sessions:
    print(f"  ID: {s[0]} | Code: {s[1]} | Title: {s[2]} | Status: {s[5]} | Duty: {s[6]} | Parts: {s[8]} | Hist: {s[9]}")
