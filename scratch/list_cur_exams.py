import sqlite3

conn = sqlite3.connect('artifacts/neuroproctor_persistent.db')
cur = conn.cursor()
cur.execute("SELECT id, course_code, title, duration_minutes, scheduled_start, scheduled_end, invigilator_name, status FROM demo_exams ORDER BY course_code")
for r in cur.fetchall():
    print(r)
conn.close()
