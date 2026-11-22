import sqlite3

conn = sqlite3.connect('artifacts/neuroproctor_persistent.db.bak')
cur = conn.cursor()

cur.execute("PRAGMA table_info(demo_exams)")
cols = [c[1] for c in cur.fetchall()]
print("demo_exams cols in .bak:", cols)
cur.execute(f"SELECT {', '.join(cols[:8])} FROM demo_exams")
for r in cur.fetchall():
    print(r)

print("\n--- all group_sessions in .bak ---")
cur.execute("PRAGMA table_info(group_sessions)")
gcols = [c[1] for c in cur.fetchall()]
print("group_sessions cols in .bak:", gcols)
cur.execute("SELECT session_code, title, exam_title, course_code, scheduled_start, scheduled_end, primary_invigilator_name, status FROM group_sessions")
for r in cur.fetchall():
    print(r)

conn.close()
