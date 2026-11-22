import sqlite3
import json

conn = sqlite3.connect('artifacts/neuroproctor_persistent.db')
c = conn.cursor()

def print_columns(table_name):
    c.execute(f"PRAGMA table_info({table_name})")
    cols = [r[1] for r in c.fetchall()]
    print(f"Columns for {table_name}: {cols}")

print_columns('demo_exams')
print_columns('group_sessions')
print_columns('session_participants')
print_columns('group_session_assignment_history')
print_columns('demo_invigilators')
print_columns('invigilator_credentials')
print_columns('invigilator_invitations')

print("\n--- ALL SESSIONS IN DB ---")
c.execute("SELECT id, session_code, title, status, assignment_status, primary_invigilator_id, scheduled_start, scheduled_end, created_at FROM group_sessions ORDER BY created_at")
for s in c.fetchall():
    print(s)

print("\n--- ALL DEMO EXAMS ---")
c.execute("SELECT id, title, course_id, start_at, end_at, created_at FROM demo_exams ORDER BY created_at")
for e in c.fetchall():
    print(e)
