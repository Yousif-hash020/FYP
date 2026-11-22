import sqlite3

conn = sqlite3.connect("artifacts/neuroproctor_persistent.db")
cur = conn.cursor()

print("=== FINAL PERSISTENT DATABASE AUDIT ===")
tables = [
    'group_sessions',
    'session_participants',
    'group_session_assignment_history',
    'session_lifecycle_events',
    'student_session_events',
    'demo_exams',
    'invigilator_credentials',
    'demo_invigilators',
    'admin_credentials',
    'demo_courses',
    'demo_students',
    'demo_sessions',
    'demo_reports',
    'demo_ai_events',
]

for t in tables:
    cur.execute(f"SELECT count(*) FROM {t}")
    cnt = cur.fetchone()[0]
    print(f"  {t:<35}: {cnt}")

print("\n--- group_sessions ---")
cur.execute("SELECT session_code, title, status, scheduled_start, primary_invigilator_name FROM group_sessions")
for r in cur.fetchall():
    print("  ", r)

print("\n--- demo_exams CS101 ---")
cur.execute("SELECT id, course_code, title, duration_minutes, scheduled_start, invigilator_name, status FROM demo_exams WHERE course_code='CS101'")
for r in cur.fetchall():
    print("  ", r)

print("\n--- student_session_events ---")
cur.execute("SELECT event_code, category, severity, description FROM student_session_events")
for r in cur.fetchall():
    print("  ", r)

conn.close()
