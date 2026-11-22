import sqlite3

conn = sqlite3.connect('artifacts/neuroproctor_persistent.db')
c = conn.cursor()

print("\n--- ALL EXAMS AND THEIR SESSIONS ---")
c.execute("""
    SELECT e.id, e.title, e.course_code, e.status, count(s.id) 
    FROM demo_exams e 
    LEFT JOIN group_sessions s ON s.exam_id = e.id 
    GROUP BY e.id, e.title, e.course_code, e.status
""")
for r in c.fetchall():
    print(r)
