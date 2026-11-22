import sqlite3

bak_conn = sqlite3.connect("artifacts/neuroproctor_persistent.db.bak")
bak_c = bak_conn.cursor()
bak_c.execute("SELECT * FROM demo_exams")
backup_exams = bak_c.fetchall()

conn = sqlite3.connect("artifacts/neuroproctor_persistent.db")
c = conn.cursor()

# Restore all backup exams first
for ex in backup_exams:
    c.execute("SELECT id FROM demo_exams WHERE id = ?", (ex[0],))
    if not c.fetchone():
        placeholders = ",".join(["?"] * len(ex))
        c.execute(f"INSERT INTO demo_exams VALUES ({placeholders})", ex)

conn.commit()

# Now selectively delete ONLY the exact dummy exams:
dummy_exact_titles = ["mid", "test2", "test3"]
c.execute("DELETE FROM demo_exams WHERE title IN (?, ?, ?)", dummy_exact_titles)
c.execute("DELETE FROM demo_exams WHERE title LIKE 'Final Exam Automation%'")
c.execute("DELETE FROM demo_exams WHERE title LIKE 'Security Scoped Exam%'")
c.execute("DELETE FROM demo_exams WHERE title LIKE 'Distributed Systems Midterm Automated Test%'")
c.execute("DELETE FROM demo_exams WHERE title LIKE 'Unified Exam & Session Test%'")

conn.commit()

c.execute("SELECT id, course_code, title, status FROM demo_exams ORDER BY course_code")
print("Genuine demo_exams restored:")
for r in c.fetchall():
    print(f"  {r[1]} | {r[2]} | {r[3]}")
