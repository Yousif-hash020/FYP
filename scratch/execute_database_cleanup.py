import sqlite3
from uuid import UUID
import uuid

def run_cleanup():
    conn_bak = sqlite3.connect('artifacts/neuroproctor_persistent.db.bak')
    cur_bak = conn_bak.cursor()

    conn = sqlite3.connect('artifacts/neuroproctor_persistent.db')
    cur = conn.cursor()

    print("=== RECORD COUNTS BEFORE CLEANUP ===")
    tables = [
        'group_sessions',
        'session_participants',
        'group_session_assignment_history',
        'session_lifecycle_events',
        'student_session_events',
        'demo_exams',
        'invigilator_credentials',
        'demo_invigilators',
        'admin_credentials',
    ]
    before_counts = {}
    for t in tables:
        cur.execute(f"SELECT count(*) FROM {t}")
        before_counts[t] = cur.fetchone()[0]
        print(f"  {t}: {before_counts[t]}")

    # 1. Restore demo_exams CS101 from .bak
    cur_bak.execute(
        "SELECT title, duration_minutes, scheduled_start, scheduled_end, invigilator_id, invigilator_name, status "
        "FROM demo_exams WHERE id='132bff637e814469bdb53c417179e790'"
    )
    exam_row = cur_bak.fetchone()
    if exam_row:
        cur.execute(
            "UPDATE demo_exams SET title=?, duration_minutes=?, scheduled_start=?, scheduled_end=?, "
            "invigilator_id=?, invigilator_name=?, status=? WHERE id='132bff637e814469bdb53c417179e790'",
            exam_row
        )
        print("Restored demo_exams CS101 from backup:", exam_row)

    # 2. Restore GS-CS101-01 to pre-test state
    # Title: 'CS101 - Introduction to Computing Examination'
    # Start: '2026-11-23 09:00:00.000000', End: '2026-11-23 11:00:00.000000', Duration: 120
    # Invigilator: '150f80ad6c384bbea2520741d6e6772e', 'Dr. Mustafa Ahmed'
    # Assignment status: 'PENDING', Status: 'SCHEDULED'
    cur.execute(
        "UPDATE group_sessions SET "
        "title = 'CS101 - Introduction to Computing Examination', "
        "scheduled_start = '2026-11-23 09:00:00.000000', "
        "scheduled_end = '2026-11-23 11:00:00.000000', "
        "duration_minutes = 120, "
        "primary_invigilator_id = '150f80ad6c384bbea2520741d6e6772e', "
        "primary_invigilator_name = 'Dr. Mustafa Ahmed', "
        "assignment_status = 'PENDING', "
        "status = 'SCHEDULED' "
        "WHERE session_code = 'GS-CS101-01'"
    )
    print("Restored GS-CS101-01 scheduled details.")

    # Restore participants for GS-CS101-01 to 10 students
    cur.execute("SELECT id FROM group_sessions WHERE session_code='GS-CS101-01'")
    gs_cs101_row = cur.fetchone()
    if gs_cs101_row:
        gs_id = gs_cs101_row[0]
        cur.execute("DELETE FROM session_participants WHERE group_session_id=?", (gs_id,))
        cur.execute("SELECT id, full_name, student_number FROM demo_students LIMIT 10")
        students = cur.fetchall()
        for st in students:
            cur.execute(
                "INSERT INTO session_participants (id, institution_id, group_session_id, student_id, student_name, student_number, attendance_status, individual_monitoring_status, compliance_score, total_events, critical_events, is_demo) "
                "VALUES (?, '00000000000000000000000000000001', ?, ?, ?, ?, 'SCHEDULED', 'PENDING', 1.0, 0, 0, 1)",
                (uuid.uuid4().hex, gs_id, st[0], st[1], st[2])
            )
        print(f"Restored 10 participants for GS-CS101-01.")

    # 3. Positively identify synthetic disposable sessions to remove
    synthetic_session_codes = [
        "GS-CS401-01",
        "GS-MTH101-01",
        "GS-PHY101-01",
        "GS-EE201-01",
        "GS-CS301-01",
        "GS-CS101-02",
    ]
    cur.execute(
        f"SELECT id, session_code FROM group_sessions WHERE session_code IN ({','.join(['?']*len(synthetic_session_codes))})",
        synthetic_session_codes
    )
    synth_sessions = cur.fetchall()
    synth_ids = [s[0] for s in synth_sessions]
    print(f"Found {len(synth_sessions)} synthetic sessions to delete: {[s[1] for s in synth_sessions]}")

    if synth_ids:
        placeholders = ','.join(['?'] * len(synth_ids))
        cur.execute(f"DELETE FROM student_session_events WHERE group_session_id IN ({placeholders})", synth_ids)
        cur.execute(f"DELETE FROM session_lifecycle_events WHERE group_session_id IN ({placeholders})", synth_ids)
        cur.execute(f"DELETE FROM group_session_assignment_history WHERE group_session_id IN ({placeholders})", synth_ids)
        cur.execute(f"DELETE FROM session_participants WHERE group_session_id IN ({placeholders})", synth_ids)
        cur.execute(f"DELETE FROM group_sessions WHERE id IN ({placeholders})", synth_ids)
        print(f"Deleted synthetic sessions and cascading dependencies.")

    # Also clean any leftover synthetic events in student_session_events
    cur.execute("DELETE FROM student_session_events WHERE event_code LIKE 'EVT-LIVE-%' OR event_code LIKE 'EVT-MTH-%'")
    print("Deleted synthetic telemetry events (EVT-LIVE-*, EVT-MTH-*).")

    # 4. Clean disposable test invigilators
    cur.execute("DELETE FROM invigilator_credentials WHERE email LIKE 'direct.invig.%'")
    cur.execute("DELETE FROM demo_invigilators WHERE email LIKE 'direct.invig.%'")
    print("Cleaned disposable test invigilators.")

    conn.commit()

    print("\n=== RECORD COUNTS AFTER CLEANUP ===")
    after_counts = {}
    for t in tables:
        cur.execute(f"SELECT count(*) FROM {t}")
        after_counts[t] = cur.fetchone()[0]
        diff = after_counts[t] - before_counts[t]
        print(f"  {t}: {after_counts[t]} (change: {diff:+d})")

    # Verify remaining group_sessions
    cur.execute("SELECT session_code, title, status, scheduled_start, primary_invigilator_name FROM group_sessions")
    print("\nRemaining group_sessions:")
    for r in cur.fetchall():
        print("  ", r)

    # Verify remaining student_session_events
    cur.execute("SELECT id, event_code, category, severity FROM student_session_events")
    print("\nRemaining student_session_events:")
    for r in cur.fetchall():
        print("  ", r)

    conn_bak.close()
    conn.close()

if __name__ == '__main__':
    run_cleanup()
