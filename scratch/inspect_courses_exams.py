import sqlite3

conn = sqlite3.connect('artifacts/neuroproctor_persistent.db')
c = conn.cursor()

print("--- DEMO COURSES ---")
c.execute("SELECT id, course_code, course_name FROM demo_courses")
for r in c.fetchall():
    print(r)

print("\n--- DEMO EXAMS ---")
c.execute("SELECT id, title, course_code, status FROM demo_exams")
for r in c.fetchall():
    print(r)

print("\n--- DEMO SESSIONS (single-student demo sessions table) ---")
c.execute("SELECT id, session_code, exam_title, course_code, status FROM demo_sessions")
for r in c.fetchall():
    print(r)
