import sqlite3

conn = sqlite3.connect("artifacts/neuroproctor_persistent.db")
c = conn.cursor()

# Baseline 12 course codes
baseline_courses = ["CS101", "CS201", "CS301", "CS401", "CS402", "EE201", "MATH101", "MATH201", "PHYS101", "AI301", "AI401", "SE301"]

c.execute("SELECT id, title, course_code FROM demo_exams")
exams = c.fetchall()

to_delete = []
for eid, title, ccode in exams:
    t_low = title.lower()
    if any(k in t_low for k in ["automation", "scoped", "mid", "test2", "test3"]):
        # Double check if any group session is using this exam
        c.execute("SELECT count(*) FROM group_sessions WHERE exam_id = ?", (eid,))
        gs_count = c.fetchone()[0]
        if gs_count == 0:
            to_delete.append((eid, title))

print(f"Test exams to remove: {len(to_delete)}")
for eid, t in to_delete:
    print(f"  Removing: {t} ({eid})")
    c.execute("DELETE FROM demo_exams WHERE id = ?", (eid,))

conn.commit()

c.execute("SELECT id, title, course_code, status FROM demo_exams ORDER BY course_code")
print("\nFinal clean demo_exams:")
for r in c.fetchall():
    print(f"  {r[2]} | {r[1]} | Status: {r[3]}")
