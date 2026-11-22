import sqlite3

def check_db(name, path):
    conn = sqlite3.connect(path)
    cur = conn.cursor()
    print(f"=== {name} ===")
    cur.execute("SELECT id, course_code, title, duration_minutes, scheduled_start, scheduled_end, invigilator_id, invigilator_name, status FROM demo_exams WHERE id='132bff637e814469bdb53c417179e790' OR course_code='CS101'")
    for r in cur.fetchall():
        print("  demo_exam CS101:", r)
    
    cur.execute("SELECT session_code, title, status, scheduled_start, scheduled_end, primary_invigilator_name, duration_minutes FROM group_sessions WHERE session_code LIKE '%CS101%'")
    for r in cur.fetchall():
        print("  group_session CS101:", r)

    cur.execute("SELECT count(*) FROM session_participants WHERE group_session_id IN (SELECT id FROM group_sessions WHERE session_code='GS-CS101-01')")
    print("  participants for GS-CS101-01:", cur.fetchone()[0])
    conn.close()

check_db("BACKUP (.bak)", "artifacts/neuroproctor_persistent.db.bak")
check_db("LIVE (current)", "artifacts/neuroproctor_persistent.db")
