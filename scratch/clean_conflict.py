import sqlite3

conn = sqlite3.connect("artifacts/neuroproctor_persistent.db")
c = conn.cursor()
c.execute("DELETE FROM session_participants WHERE group_session_id IN (SELECT id FROM group_sessions WHERE session_code = 'GS-0AB601AF' OR title LIKE '%Section C Examination%')")
c.execute("DELETE FROM group_sessions WHERE session_code = 'GS-0AB601AF' OR title LIKE '%Section C Examination%'")
c.execute("DELETE FROM demo_exams WHERE title LIKE '%Section C Examination%'")
conn.commit()
print("Cleaned up conflicting test session successfully")
