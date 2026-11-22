import sqlite3

conn = sqlite3.connect('artifacts/neuroproctor_persistent.db')
c = conn.cursor()

c.execute("""
    SELECT id, session_code, title, status, assignment_status, primary_invigilator_id, primary_invigilator_name, scheduled_start, scheduled_end, created_at 
    FROM group_sessions 
    ORDER BY created_at
""")
rows = c.fetchall()

print(f"Total group_sessions: {len(rows)}")
for r in rows:
    print(f"ID: {r[0]} | Code: {r[1]} | Title: {r[2]} | Status: {r[3]} | Duty: {r[4]} | Created: {r[9]}")
