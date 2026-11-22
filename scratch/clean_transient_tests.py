import sqlite3

con = sqlite3.connect('artifacts/neuroproctor_persistent.db')
cur = con.cursor()

sess_ids = [r[0] for r in cur.execute("SELECT id FROM group_sessions WHERE session_code LIKE 'GS-ACC%'").fetchall()]
print('Cleaning test sessions:', sess_ids)
if sess_ids:
    placeholders = ','.join('?' for _ in sess_ids)
    cur.execute(f"DELETE FROM student_session_events WHERE group_session_id IN ({placeholders})", sess_ids)
    cur.execute(f"DELETE FROM session_participants WHERE group_session_id IN ({placeholders})", sess_ids)
    cur.execute(f"DELETE FROM group_sessions WHERE id IN ({placeholders})", sess_ids)

cur.execute("DELETE FROM demo_exams WHERE course_code IN ('ACC101', 'PHY201')")
con.commit()
print('Remaining group_sessions:', cur.execute('SELECT session_code FROM group_sessions').fetchall())
print('Remaining demo_exams count:', cur.execute('SELECT count(*) FROM demo_exams').fetchone()[0])
con.close()
